# HTTP benchmarks

[Framework tables](results.md) · [Interactive chart](results.html) · [Reproduce](#reproduce)

## Findings

**Caramel led the mixed workload at all four client counts.** The driver verified 41,509,486 responses in 240 timed trials with zero errors or measured reconnects. At 32 clients, Caramel’s median throughput was 1.12× Rust, 1.36× Go and 2.54× NestJS. Even the slowest Caramel run exceeded the fastest competing run for that mix.

| Server | 32 clients (req/s) | 32 clients p99 | 128 clients (req/s) | 128 clients p99 |
| --- | ---: | ---: | ---: | ---: |
| Caramel | 195,900 | 0.366 ms | 194,461 | 1.183 ms |
| Rust / Axum | 175,020 | 0.381 ms | 181,584 | 1.573 ms |
| Go / net/http | 144,345 | 0.908 ms | 140,377 | 4.740 ms |
| NestJS / Express | 77,010 | 0.813 ms | 74,895 | 2.144 ms |

[![Mixed throughput and p99 by concurrent client count](mixed.png)](results.md#mixed-traffic)

- **More concurrency mostly increased waiting.** Caramel’s ranges at 32 and 128 clients overlapped, while p99 rose 3.2×. At 32 clients the p99 ranges for Caramel and Rust also overlapped. At 128 clients they separated, with Caramel at 1.154–1.269 ms and Rust at 1.520–1.840 ms.
- **Large responses changed the ranking.** With one client, Caramel served 5,834 catalogs/s against 3,833 for Rust. At 32 clients Rust reached 22,040 catalogs/s against 6,944 for Caramel, 6,085 for Go and 2,372 for NestJS. Rust’s rate corresponds to 5.64 GiB/s of verified JSON bodies on loopback. The Caramel and Go throughput ranges overlapped on that test.
- **Small individual routes favored Caramel.** It had the highest median throughput for [reads, quotes and carts](results.md#individual-routes) at both 1 and 32 clients.

[![Response throughput and tail latency for 10,000 rows](catalog.png)](results.md#10000-item-catalog)

## Reading the comparison

The tests compare Caramel on Blood, Rust with Axum, Go with net/http and NestJS with Express. Each server runs as a single process that can use multiple CPU cores. The driver verifies every response on the same machine.

| Chart | What it shows |
| --- | --- |
| [Four servers at 32 clients](comparison.png) | Mixed requests per second and p99 latency |
| [Mixed traffic](mixed.png) | Throughput and p99 latency at 1, 8, 32 and 128 clients |
| [Tail latency](latency.png) | Mixed p50, p95, p99 and p99.9 at 32 and 128 clients |
| [Large JSON](catalog.png) | Requests per second, response MiB/s and p99 at 1 and 32 clients |
| [Individual routes](results.png) | Reads, single quotes and 64-item carts at 32 clients |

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
| [Rust](rust/src/main.rs) | Release build of Axum with typed path, query and JSON extractors, Serde and Tokio’s default multithreaded runtime. |
| [Go](go/main.go) | Standard library net/http ServeMux and encoding/json with default Go parallelism. |
| [NestJS](nest/main.ts) | TypeScript compiled ahead of time, Node.js in production mode, Express with controller decorators and integer and Boolean pipes. Logging and ETags disabled. |

### Requests

| Workload | Request | Checked response |
| --- | --- | --- |
| Read an item | `GET /v1/items/42?active=true` | `{"id":42,"active":true}` |
| Quote one item | `POST /v1/quotes` with `{"quantity":3,"unit_price":125}` | `{"total":375}` |
| Total a cart | `POST /v1/carts` with 64 line items in a 2,059-byte JSON body | `{"total":61350}` |

**Mixed traffic.** Each client repeats read, quote, read, read, cart, read, quote, read, read, quote. Clients start at successive offsets. This yields a 60/30/10 mix over full cycles. Partial cycles at the end of the warmup and measurement windows can shift the proportions slightly. There is no think time. The latency percentiles describe individual requests across the mix.

**Large JSON.** `GET /v1/catalog/10000` constructs IDs 10,000 through 19,999 with even IDs active. Each implementation builds and serializes the array for every request. Its 275,001 bytes exceed the 256 KiB threshold at which the [Caramel reactor](../caramel/server.blood) can send the header and body together without copying the body into the header buffer. The client generates the expected bytes independently before timing. The contract check also requests a different start ID and tests the upper bound. Payload MiB/s omits HTTP headers and uses 1,048,576 bytes per MiB.

**Individual routes.** Each read converts the ID and the Boolean query parameter. POST handlers parse JSON with a 4,096-byte body limit, check that each quantity and unit price is an integer from 1 through 1,000,000, then multiply and sum. In the cart, item `i` from 0 to 63 has quantity `1 + i % 5` and unit price `100 + 7 * i`. The driver prepares the request before timing. Each server parses and computes the result on every request.

The [runner](run.py) checks alternate successful inputs, invalid path and query values, zero quantity, malformed JSON, an empty cart and an out-of-range final item. Caramel returns 422 for malformed JSON while the other servers return 400. Error bodies, numeric limits and response headers can differ. The timed requests all use the valid inputs above.

### Measurement

- The [runner](run.py) starts one server at a time on an ephemeral loopback port. Each of five rounds starts fresh processes and rotates the server order by three positions. Within a process it reverses workload order every other round.
- Each of the four servers runs the three individual routes at 1 and 32 clients, mixed traffic at four client counts and the catalog at two. That gives 48 combinations and 240 timed trials. The [raw JSON](results.json) preserves the full execution order, source revision, file hashes and runtime versions. The report excludes 90 additional control trials from the tables, charts and totals.
- A separate [Go driver](driver/main.go) uses HTTP/1.1 keep-alive. Each client waits for the full response before sending another request. There is no pipelining or automatic retry in the timed requests.
- Each trial warms up for one second. The same clients keep their connections open for two seconds of measurements plus the time to finish outstanding requests. Each response must have HTTP 200, a JSON content type and the exact expected bytes. A failed warmup, failed measured request or reconnect during timing aborts the comparison.
- Throughput divides verified requests by actual elapsed time. The driver measures from before the write or reconnect through response validation, sorts all durations and selects nearest-rank percentiles. The [tables](results.md) take each metric’s median across five runs. The ranges give observed extremes. The p99.9 can depend on only a handful of responses in slower trials.
- The driver shares CPU time with the server. A closed loop can understate queueing under overload. Short runs with repeated data say little about sustained capacity, memory growth or bursts. The cross-framework tests exclude TLS, databases, logging, identity providers, downstream calls and external network hops.

## Resource checks

The [resource samples](resources.csv) come from separate runs at 32 clients. Each CPU value is the change in process CPU time divided by wall time over about two seconds. A value of 1.00 means one core on average. RSS is resident memory at the second snapshot. Each cell comes from one run and can vary with scheduling, memory allocation and garbage collection.

| Workload | Server | Server cores | Driver cores | Server RSS (MiB) |
| --- | --- | ---: | ---: | ---: |
| Mixed | Caramel | 0.94 | 4.19 | 2.4 |
| Mixed | Rust | 3.72 | 3.96 | 4.5 |
| Mixed | Go | 4.27 | 3.32 | 23.1 |
| Mixed | NestJS | 1.00 | 0.67 | 136.7 |
| Catalog | Caramel | 1.00 | 0.19 | 3.2 |
| Catalog | Rust | 8.52 | 0.84 | 16.8 |
| Catalog | Go | 7.78 | 0.43 | 47.4 |
| Catalog | NestJS | 1.01 | 0.13 | 149.3 |

Caramel’s [reactor](../caramel/server.blood) handled the mixed traffic on about one core. In a separate one-second stack sample at 32 clients, 365 of 446 main-thread samples were in socket reads or sends and another 30 in the event poller. These samples include time waiting in the kernel. Once mix throughput leveled off, adding clients mostly raised latency.

The catalog workload kept Caramel’s one reactor busy. A separate sample found 35 of 401 observations in `writev`, consistent with the large-body send path. Rust’s multithreaded runtime used 8.52 cores on the same workload, with JSON serialization prominent in worker stacks. The server processes had the same machine available and used different amounts of parallelism.

In all 20 mixed trials at 32 clients, throughput multiplied by mean request time in seconds was between 31.980 and 31.993. This matches the 32-request limit of the closed loop. Both processes run on the same host, so the results include kernel, scheduling and client validation costs.

## Reproduce

Install Blood 0.0.20, Go, Rust with Cargo, Node.js with npm and Python 3.9 or later. Run from the repository root with the toolchains on PATH.

```sh
blood pkg fetch
make bench-verify
make bench
python3 bench/report.py --check
```

`make bench-verify` checks the response contracts. `make bench` runs the measurements and generates the HTML and Markdown tables. Allow about 17 minutes after compilation. The runner replaces the raw results only after every trial succeeds. An interrupted run leaves a partial file.

To regenerate all five PNGs, install the optional renderer dependencies. The regular report check needs only Python.

```sh
npm --prefix bench/figures ci --ignore-scripts --no-audit --no-fund
python3 bench/report.py --images
python3 bench/report.py --images --check
```

The check validates source hashes, coverage, rates, latency order and the concurrency limit. With `--images`, it also compares the five PNGs against a fresh local render. Fonts and rasterization can vary by platform. The CPU and memory samples are collected separately with `python3 bench/resources.py` on macOS.
