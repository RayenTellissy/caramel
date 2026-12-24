# HTTP benchmarks

[All results and latency percentiles](results.md) · [Raw trials and source hashes](results.json) · [Interactive chart](results.html) · [Resource samples](resources.csv)

For the effects of Caramel changes on authenticated reads, task lists, uploads and activity delivery, see the [paired release measurements](scale/README.md).

[![Throughput and p99 latency at 32 concurrent clients for Caramel, NestJS, Go and Rust](results.png)](results.md)

## What the runs showed

**Caramel had the highest median throughput of the four primary configurations in all six tests.** On this Apple M5, the five-run throughput ranges for Caramel and each of the other three primary configurations stayed separate. The driver verified 40,686,816 timed responses with zero errors and no reconnects during measurement.

| At 32 clients | Caramel req/s | Relative to NestJS | Relative to Go | Relative to Rust |
| --- | ---: | ---: | ---: | ---: |
| Read an item | 204,616 | 2.46× | 1.29× | 1.17× |
| Quote one item | 206,056 | 2.60× | 1.30× | 1.18× |
| Total a cart | 185,785 | 3.13× | 1.75× | 1.16× |

These ratios divide the median Caramel rate by the median for the same workload and client count. The [full tables](results.md) include all seven configurations and the spread across runs.

- **Larger requests changed the gap.** Switching from one quote to a cart reduced throughput by 10% for Caramel, 8% for Rust, 25% for NestJS and 33% for Go at 32 clients. With one client, the cart rates were 60,479, 34,193, 29,583 and 29,843 req/s respectively.
- **Caramel had the lowest median p99 latency at 32 clients.** It measured 0.338 ms for reads, 0.335 ms for quotes and 0.374 ms for carts. Runtime settings also affected throughput. On carts, multithreaded Rust handled 160,436 req/s compared with 86,269 on one thread.
- **Managed throughput varied.** At 32 clients its median was 3.6% below Caramel’s core on reads, 9.2% below on quotes and 6.9% below on carts. The five-run ranges overlapped on all three workloads.

## Reading the comparison

Each row represents one server process. The chart shows the four primary configurations at 32 simultaneous clients. Every bar starts at zero and uses the same scale. The smaller number beside each rate is p99 latency, the time within which 99% of the requests in a trial finished. Lower latency is better.

The [tables](results.md) also show one client, the managed Caramel API and two restricted runtime configurations. A single process can use multiple cores. The Go and Rust variants show what changes when their runtimes execute application code on one thread at a time.

### Test environment

Measured on 24 December 2026 on an Apple M5 with 10 cores, 24 GiB RAM and macOS 26.6 on AC power. The machine also ran desktop applications. The server and workload order varied between rounds to spread the effect of background work. The rates describe these builds and this machine. They do not predict production capacity or the speed of a language in general.

| Component | Version |
| --- | --- |
| Blood | 0.0.20 |
| Node.js / NestJS / Express | 24.21.0 / 12.7.6 / 5.3.0 |
| Go server and load driver | 1.27.5 |
| Rust / Axum / Tokio | 1.98.1 / 0.8.9 / 1.55.0 |

## What runs

| Server | Configuration |
| --- | --- |
| [Caramel](caramel/main.blood) | Release build of Blood with the generated router, Caramel HTTP reactor, JSON media policy, input validation and problem responses. Documentation disabled. |
| [NestJS](nest/main.ts) | TypeScript compiled ahead of time, Node.js in production mode, Express with controller decorators and integer and Boolean pipes. Logging and ETags disabled. |
| [Go](go/main.go) | Standard library net/http ServeMux and encoding/json with default Go parallelism. |
| [Rust](rust/src/main.rs) | Release build of Axum with typed path, query and JSON extractors, Serde and Tokio’s default multithreaded runtime. |
| Managed | Caramel with public routes, no-op hooks, counters, request IDs, response headers and a token bucket set to one million requests per second with a burst of one million. |
| Go (1 P) | Same Go executable with `GOMAXPROCS=1`. The process can still have multiple OS threads. |
| Rust (1T) | Same Rust executable on Tokio’s current-thread runtime. |

### Requests

| Workload | Request | Checked response |
| --- | --- | --- |
| Read an item | `GET /v1/items/42?active=true` | `{"id":42,"active":true}` |
| Quote one item | `POST /v1/quotes` with `{"quantity":3,"unit_price":125}` | `{"total":375}` |
| Total a cart | `POST /v1/carts` with 64 line items in a 2,059-byte JSON body | `{"total":61350}` |

Each read converts the ID and the Boolean query parameter. POST handlers parse JSON with a 4,096-byte body limit, check that each quantity and unit price is an integer from 1 through 1,000,000, then multiply and sum. In the cart, item `i` from 0 to 63 has quantity `1 + i % 5` and unit price `100 + 7 * i`. The driver prepares the request before timing. Each server parses and computes the result on every request.

The [runner](run.py) checks alternate successful inputs, invalid path and query values, zero quantity, malformed JSON, an empty cart and an out-of-range final item. Caramel returns 422 for malformed JSON while the other servers return 400. Error bodies, numeric limits and response headers can differ. The timed requests all use the valid inputs above.

### Measurement

- Only one server runs at once. Each round starts fresh processes and rotates the server order by three positions. Within a process the six workload and concurrency combinations run in forward order on odd rounds and reverse order on even rounds.
- A separate [Go driver](driver/main.go) connects to an ephemeral loopback port using HTTP/1.1 keep-alive. Each of the 1 or 32 clients waits for the full response before sending another request. There is no pipelining or automatic retry.
- Each trial warms up for one second. The same clients keep their connections open for two seconds of measurements. Timing includes the completion of outstanding requests. Each response must have HTTP 200, a JSON content type and the exact expected bytes. A failed warmup or measured request aborts the run.
- Throughput divides verified requests by actual elapsed time. The driver times every request from before the write or reconnect through response validation, then sorts the samples and selects nearest-rank percentiles. The report takes the median of each metric across five runs. The range is the minimum and maximum throughput across those runs.
- The driver shares CPU time with the server. Loopback, connection handling and scheduling can dominate small requests. A closed loop can understate queueing under overload. Short trials with repeated inputs say little about sustained capacity, memory growth, bursts or a mix of routes.
- The experiment excludes TLS, database I/O, application logging, identity providers, downstream calls and external network hops. Use a representative application and deployment to size a service.

## Where the time went

At 32 clients, the product of request rate and mean latency in seconds ranged from 31.98 to 31.99, rounded to two decimal places. This agrees with 32 clients keeping one request in flight each. The median Caramel cart rate corresponds to about 383 MB/s of JSON request bodies on loopback.

Socket I/O dominated the Caramel samples. In separate one-second macOS stack profiles at 32 clients, `read` and `__sendto` accounted for 756 of 880 main-thread samples on reads and 650 of 884 on carts. The [reactor](../caramel/server.blood) reads each request, calls the handler and sends the response on the same thread. These counts include time waiting in system calls. They cannot isolate the cost of the router.

The [CPU and memory samples](resources.csv) were collected separately from the timed trials. On reads, Caramel used about 0.9 CPU cores, NestJS used 1.0, Go used 4.3 and Rust used 3.2. The Go driver itself used up to 4.1 cores. The server and client share the machine, so the results include scheduler and load-generator costs. The maximum rate of each server in isolation remains unknown.

The resource measurements are individual snapshots. Treat the CPU values as approximate and resident memory as a point-in-time reading. On macOS, run `python3 bench/resources.py` after building to sample each configuration at 32 clients. The script divides the change in process CPU time by elapsed time over a two-second interval, then records the server’s resident memory in MiB.

## Reproduce

Install Blood 0.0.20, Go, Rust with Cargo, Node.js with npm and Python 3.9 or later. Run from the repository root.

```sh
blood pkg fetch
make bench-verify
make bench
python3 bench/report.py --check
```

`make bench-verify` builds all four implementations, checks all seven configurations and exercises authenticated requests, binary uploads and pipelined task responses without timing. `make bench` runs the cross-framework measurements and writes the HTML and Markdown reports. Allow about eleven minutes after compilation. The runner replaces the raw results only after every trial succeeds. An interrupted run leaves a partial file.

The check verifies the recorded source hashes, trial coverage, rates, latency ordering and consistency with the concurrency limit. It also checks that the generated reports match the raw data. To update the README image, open the generated [HTML file](results.html) locally and select **Save 32-client comparison as PNG**. Save it as [results.png](results.png). The image and resource samples are separate from the report check.

For longer runs, build once with `make bench-build`, then use the following commands with the toolchains on PATH.

```sh
python3 bench/run.py --rounds 7 --warmup 5 --seconds 20
make report
```

Keep the machine as idle as possible, with power and thermal settings consistent. Record the machine and runtime versions with any numbers you share.
