package main

import (
	"encoding/json"
	"fmt"
	"io"
	"mime"
	"net"
	"net/http"
	"os"
	"strconv"
	"time"
)

type Item struct {
	ID     int64 `json:"id"`
	Active bool  `json:"active"`
}

type Order struct {
	Quantity  int64 `json:"quantity"`
	UnitPrice int64 `json:"unit_price"`
}

type Quote struct {
	Total int64 `json:"total"`
}

func respond(w http.ResponseWriter, data any) {
	body, err := json.Marshal(data)
	if err != nil {
		w.WriteHeader(500)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	w.Write(body)
}

func item(w http.ResponseWriter, r *http.Request) {
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	active := r.URL.Query().Get("active")
	if err != nil {
		w.WriteHeader(404)
		return
	}
	if active != "true" && active != "false" {
		w.WriteHeader(400)
		return
	}
	respond(w, Item{id, active == "true"})
}

func catalog(w http.ResponseWriter, r *http.Request) {
	start, err := strconv.ParseInt(r.PathValue("start"), 10, 64)
	if err != nil || start < 0 || start > 1_000_000 {
		w.WriteHeader(422)
		return
	}
	items := make([]Item, 10_000)
	for i := range items {
		id := start + int64(i)
		items[i] = Item{id, id%2 == 0}
	}
	respond(w, items)
}

func decode(w http.ResponseWriter, r *http.Request, input any) bool {
	contentType, _, err := mime.ParseMediaType(r.Header.Get("Content-Type"))
	if err != nil || contentType != "application/json" {
		w.WriteHeader(415)
		return false
	}
	body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 4096))
	if err != nil {
		w.WriteHeader(413)
		return false
	}
	if json.Unmarshal(body, input) != nil {
		w.WriteHeader(400)
		return false
	}
	return true
}

func (item Order) valid() bool {
	return item.Quantity >= 1 && item.Quantity <= 1_000_000 && item.UnitPrice >= 1 && item.UnitPrice <= 1_000_000
}

func quote(w http.ResponseWriter, r *http.Request) {
	var input Order
	if !decode(w, r, &input) {
		return
	}
	if !input.valid() {
		w.WriteHeader(422)
		return
	}
	respond(w, Quote{input.Quantity * input.UnitPrice})
}

func cart(w http.ResponseWriter, r *http.Request) {
	var input struct {
		Items []Order `json:"items"`
	}
	if !decode(w, r, &input) {
		return
	}
	if len(input.Items) == 0 {
		w.WriteHeader(422)
		return
	}
	var total int64
	for _, item := range input.Items {
		if !item.valid() {
			w.WriteHeader(422)
			return
		}
		total += item.Quantity * item.UnitPrice
	}
	respond(w, Quote{total})
}

func main() {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /v1/items/{id}", item)
	mux.HandleFunc("GET /v1/catalog/{start}", catalog)
	mux.HandleFunc("POST /v1/quotes", quote)
	mux.HandleFunc("POST /v1/carts", cart)
	port := os.Getenv("PORT")
	if port == "" {
		port = "0"
	}
	ln, err := net.Listen("tcp4", net.JoinHostPort("127.0.0.1", port))
	if err != nil {
		panic(err)
	}
	fmt.Fprintln(os.Stderr, "Listening on http://"+ln.Addr().String())
	server := http.Server{Handler: mux, ReadHeaderTimeout: 5 * time.Second}
	if err = server.Serve(ln); err != nil {
		panic(err)
	}
}
