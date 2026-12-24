// Fixed-concurrency HTTP/1.1 driver. Each worker has at most one outstanding
// request. Keep the driver's parsing and checks identical for all servers.
package main

import (
	"bufio"
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"flag"
	"fmt"
	"hash/crc32"
	"io"
	"math"
	"net"
	"net/http"
	"os"
	"sort"
	"strings"
	"sync"
	"time"
)

type result struct {
	latencies   []int64
	failures    int
	connections int
	first       string
}

type exchange struct {
	request, expected []byte
}

type worker struct {
	address  string
	sequence []exchange
	index    int
	buffer   []byte
	conn     net.Conn
	reader   *bufio.Reader
}

func (w *worker) close() {
	if w.conn != nil {
		w.conn.Close()
		w.conn = nil
	}
}

func (w *worker) one() error {
	if w.conn == nil {
		c, err := net.DialTimeout("tcp4", w.address, 3*time.Second)
		if err != nil {
			return err
		}
		w.conn = c
		w.reader = bufio.NewReader(c)
	}
	if err := w.conn.SetDeadline(time.Now().Add(3 * time.Second)); err != nil {
		return err
	}
	x := &w.sequence[w.index]
	w.index++
	if w.index == len(w.sequence) {
		w.index = 0
	}
	if _, err := w.conn.Write(x.request); err != nil {
		return err
	}
	resp, err := http.ReadResponse(w.reader, nil)
	if err != nil {
		return err
	}
	buf := w.buffer[:len(x.expected)+1]
	n, err := io.ReadFull(resp.Body, buf)
	resp.Body.Close()
	media, _, _ := strings.Cut(resp.Header.Get("Content-Type"), ";")
	if err != io.ErrUnexpectedEOF || resp.StatusCode != 200 || !bytes.Equal(buf[:n], x.expected) || media != "application/json" {
		return fmt.Errorf("unexpected response %s %q (%v)", resp.Status, buf[:min(n, 128)], err)
	}
	if resp.Close {
		w.close()
	}
	return nil
}

// Assemble inputs and independently compute expected bytes before timing.
func prepare(address, workload string, size, credential int) exchange {
	head, expected := "GET /v1/items/42?active=true HTTP/1.1\r\n", `{"id":42,"active":true}`
	body := ""
	contentType := "application/json"
	switch workload {
	case "get":
	case "catalog":
		head = "GET /v1/catalog/10000 HTTP/1.1\r\n"
		var items strings.Builder
		items.WriteByte('[')
		for id := 10000; id < 20000; id++ {
			if id > 10000 {
				items.WriteByte(',')
			}
			fmt.Fprintf(&items, `{"id":%d,"active":%t}`, id, id%2 == 0)
		}
		items.WriteByte(']')
		expected = items.String()
	case "auth":
		if size < 1 {
			panic("auth needs at least one credential")
		}
		token := sha256.Sum256([]byte(fmt.Sprint(credential)))
		head += fmt.Sprintf("Authorization: Bearer %x\r\n", token)
	case "tasks":
		if size < 2 {
			panic("the task fixture needs at least two records")
		}
		head = "GET /v1/tasks?done=true HTTP/1.1\r\n"
		expected = fmt.Sprintf(`[{"id":1,"title":"task","done":true},{"id":%d,"title":"task","done":true}]`, size)
	case "upload":
		if size < 1 || size > 1<<20 {
			panic("upload size must be between 1 byte and 1 MiB")
		}
		data := make([]byte, size)
		for i := range data {
			data[i] = byte(i)
		}
		body = string(data)
		head = "POST /upload HTTP/1.1\r\n"
		contentType = "application/octet-stream"
		expected = fmt.Sprintf(`{"size":%d,"crc":%d}`, len(data), crc32.ChecksumIEEE(data))
	case "post":
		body = `{"quantity":3,"unit_price":125}`
		expected = `{"total":375}`
		head = "POST /v1/quotes HTTP/1.1\r\n"
	case "cart":
		items := make([]string, 64)
		for i := range items {
			items[i] = fmt.Sprintf(`{"quantity":%d,"unit_price":%d}`, i%5+1, 100+i*7)
		}
		body = `{"items":[` + strings.Join(items, ",") + `]}`
		expected = `{"total":61350}`
		head = "POST /v1/carts HTTP/1.1\r\n"
	default:
		panic("unknown workload")
	}
	if body != "" {
		head += fmt.Sprintf("Content-Type: %s\r\nContent-Length: %d\r\n", contentType, len(body))
	}
	tail := "Host: " + address + "\r\nConnection: keep-alive\r\n\r\n" + body
	return exchange{[]byte(head + tail), []byte(expected)}
}

func main() {
	port := flag.Int("port", 0, "loopback server port")
	clients := flag.Int("clients", 32, "concurrent requests")
	workload := flag.String("case", "get", "get, post, cart, mixed, catalog, auth, tasks or upload")
	size := flag.Int("size", 0, "number of credentials, seeded tasks or upload bytes")
	warm := flag.Duration("warmup", time.Second, "untimed warmup")
	duration := flag.Duration("duration", 3*time.Second, "measurement time")
	flag.Parse()
	if *port < 1 || *port > 65535 || *clients < 1 || *duration <= 0 || *warm < 0 {
		panic("invalid settings")
	}
	address := fmt.Sprintf("127.0.0.1:%d", *port)
	names := []string{*workload}
	if *workload == "mixed" {
		names = []string{"get", "post", "get", "get", "cart", "get", "post", "get", "get", "post"}
	}
	sequence := make([]exchange, len(names))
	longest := 0
	for i, name := range names {
		sequence[i] = prepare(address, name, *size, 0)
		longest = max(longest, len(sequence[i].expected))
	}
	workers := make([]worker, *clients)
	for i := range workers {
		w := &workers[i]
		w.address = address
		w.index = i % len(sequence)
		w.sequence = sequence
		if *workload == "auth" {
			id := i * *size / *clients
			w.sequence = []exchange{prepare(address, "auth", *size, id)}
		}
		w.buffer = make([]byte, longest+1)
		defer w.close()
	}
	run := func(d time.Duration, timed bool) (result, float64) {
		parts := make([]result, len(workers))
		var ready, done sync.WaitGroup
		ready.Add(*clients)
		done.Add(*clients)
		start := make(chan struct{})
		var until time.Time
		for i := range workers {
			go func(w *worker, part *result) {
				defer done.Done()
				ready.Done()
				<-start
				for {
					begin := time.Now()
					if !begin.Before(until) {
						break
					}
					if w.conn == nil {
						part.connections++
					}
					err := w.one()
					elapsed := time.Since(begin).Nanoseconds()
					if err != nil {
						part.failures++
						if part.first == "" {
							part.first = err.Error()
						}
						w.close()
					} else if timed {
						part.latencies = append(part.latencies, elapsed)
					}
				}
			}(&workers[i], &parts[i])
		}
		ready.Wait()
		begin := time.Now()
		until = begin.Add(d)
		close(start)
		done.Wait()
		seconds := time.Since(begin).Seconds()
		var total result
		for _, part := range parts {
			total.latencies = append(total.latencies, part.latencies...)
			total.failures += part.failures
			total.connections += part.connections
			if total.first == "" {
				total.first = part.first
			}
		}
		return total, seconds
	}
	before, _ := run(*warm, false)
	r, seconds := run(*duration, true)
	n := len(r.latencies)
	if n == 0 {
		panic("no successful responses: " + r.first)
	}
	var totalNS int64
	for _, ns := range r.latencies {
		totalNS += ns
	}
	sort.Slice(r.latencies, func(i, j int) bool { return r.latencies[i] < r.latencies[j] })
	ms := func(q float64) float64 { return float64(r.latencies[int(math.Ceil(float64(n)*q))-1]) / 1e6 }
	json.NewEncoder(os.Stdout).Encode(map[string]any{
		"success": n, "errors": r.failures, "warmup_errors": before.failures, "new_connections": r.connections,
		"mean_ms": float64(totalNS) / float64(n) / 1e6,
		"seconds": seconds, "rps": float64(n) / seconds, "p50_ms": ms(.50), "p95_ms": ms(.95), "p99_ms": ms(.99), "p999_ms": ms(.999),
	})
	if before.failures+r.failures > 0 {
		fmt.Fprintln(os.Stderr, before.first, r.first)
		os.Exit(1)
	}
}
