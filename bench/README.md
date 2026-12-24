# HTTP benchmarks

[Framework tables](results.md) · [Paired builds](scale/changes.md) · [Interactive chart](results.html) · [Reproduce](#reproduce)

## Findings

**Caramel led the mixed workload at all four client counts.** The driver verified 59,714,226 responses in 330 timed trials with zero errors or measured reconnects. At 32 clients, Caramel’s median throughput was 2.54× NestJS, 1.36× Go and 1.12× Rust. Even the slowest Caramel run exceeded the fastest competing run for that mix.

| Server | 32 clients (req/s) | 32 clients p99 | 128 clients (req/s) | 128 clients p99 |
| --- | ---: | ---: | ---: | ---: |
| Caramel | 195,900 | 0.366 ms | 194,461 | 1.183 ms |
| NestJS / Express | 77,010 | 0.813 ms | 74,895 | 2.144 ms |
| Go / net/http | 144,345 | 0.908 ms | 140,377 | 4.740 ms |
| Rust / Axum | 175,020 | 0.381 ms | 181,584 | 1.573 ms |

[![Mixed throughput and p99 by concurrent client count](mixed.png)](results.md#mixed-traffic)

- **More concurrency mostly increased waiting.** Caramel’s ranges at 32 and 128 clients overlapped, while p99 rose 3.2×. At 32 clients the p99 ranges for Caramel and Rust also overlapped. At 128 clients they separated, with Caramel at 1.154–1.269 ms and Rust at 1.520–1.840 ms.
- **Large responses changed the ranking.** With one client, Caramel served 5,834 catalogs/s against 3,833 for Rust. At 32 clients Rust reached 22,040 catalogs/s against 6,944 for Caramel, 6,085 for Go and 2,372 for NestJS. Rust’s rate corresponds to 5.64 GiB/s of verified JSON bodies on loopback. The Caramel and Go throughput ranges overlapped on that test.
- **Small individual routes favored Caramel.** It led all six primary route and concurrency combinations. Managed’s medians were within 4% of the core on all six, with overlapping ranges. See the [complete tables](results.md) for all variants.

[![Response throughput and tail latency for 10,000 rows](catalog.png)](results.md#10000-item-catalog)

### What changed since December 23

The [five paired rounds](scale/changes.md) verified another 24,247,004 responses with zero errors or measured reconnects. The largest gains came from avoiding work that grew with the number of credentials or tasks.

- **Static credentials.** With 50,000 credentials, median throughput rose from 670 to 194,496 reads/s. The ratio ranged from 289.82× to 292.16× across pairs. Median p99 fell from 92.520 to 0.363 ms. With only two credentials the old and new ranges overlapped.
- **Task filters.** Returning two completed tasks out of a million went from 1,965 to 204,382 reads/s. The five ratios ranged from 100.69× to 104.75×. Median p99 fell from 31.465 to 0.334 ms. This query exercises a sparse index. Returning the full list would require reading and serializing every task.
- **Large transfers.** With one client, the new build served 39% more 10,000-row catalogs and accepted 29% more 1 MiB uploads per second. The plain item read and 4 KiB upload ranges overlapped.
- **Task deletes.** Starting with 100,000 tasks, mean time per deletion in a fixed batch fell from a median of 0.289 to 0.048 ms. At 1,000 tasks the ranges overlapped.
- **Activity delivery.** A new note appeared in the first poll in all five new-build trials. Median time from starting the POST to seeing the event dropped from 518 ms to 2.09 ms. POST durations overlapped. The old service waited for a one-second timer, so the [individual observations](scale/changes.md#feed-observations) depend on the offset within that interval.

[![Static credentials and two matching tasks at 32 clients](scale/indexes.png)](scale/changes.md)

## Reading the comparison

The framework tests compare one server process at a time. A process can use multiple CPU cores. The matched builds isolate changes in Caramel and its example applications. All measurements use verified requests on the same machine.

| Chart | What it shows |
| --- | --- |
| [Mixed traffic](mixed.png) | Throughput and p99 latency at 1, 8, 32 and 128 clients |
| [Tail latency](latency.png) | Mixed p50, p95, p99 and p99.9 at 32 and 128 clients |
| [Large JSON](catalog.png) | Requests per second, response MiB/s and p99 at 1 and 32 clients |
| [Individual routes](results.png) | Reads, single quotes and 64-item carts at 32 clients |
| [Indexed reads](scale/indexes.png) | How reads change with the number of credentials and tasks |
| [Service changes](scale/operations.png) | Uploads, deletes, activity delivery and two HTTP controls |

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

**Mixed traffic.** Each client repeats read, quote, read, read, cart, read, quote, read, read, quote. Clients start at successive offsets. This yields a 60/30/10 mix over full cycles. Partial cycles at the end of the warmup and measurement windows can shift the proportions slightly. There is no think time. The latency percentiles describe individual requests across the mix.

**Large JSON.** `GET /v1/catalog/10000` constructs IDs 10,000 through 19,999 with even IDs active. Each implementation builds and serializes the array for every request. Its 275,001 bytes exceed the 256 KiB threshold at which the [Caramel reactor](../caramel/server.blood) can send the header and body together without copying the body into the header buffer. The client generates the expected bytes independently before timing. The contract check also requests a different start ID and tests the upper bound. Payload MiB/s omits HTTP headers and uses 1,048,576 bytes per MiB.

**Individual routes.** Each read converts the ID and the Boolean query parameter. POST handlers parse JSON with a 4,096-byte body limit, check that each quantity and unit price is an integer from 1 through 1,000,000, then multiply and sum. In the cart, item `i` from 0 to 63 has quantity `1 + i % 5` and unit price `100 + 7 * i`. The driver prepares the request before timing. Each server parses and computes the result on every request.

The [runner](run.py) checks alternate successful inputs, invalid path and query values, zero quantity, malformed JSON, an empty cart and an out-of-range final item. Caramel returns 422 for malformed JSON while the other servers return 400. Error bodies, numeric limits and response headers can differ. The timed requests all use the valid inputs above.

### Measurement

- The [runner](run.py) starts one server at a time on an ephemeral loopback port. Each of five rounds starts fresh processes and rotates the server order by three positions. Within a process it reverses workload order every other round.
- All seven configurations run the three individual routes at 1 and 32 clients. The four primary configurations also run mixed traffic at four client counts and the catalog at two. This yields 66 combinations and 330 timed trials. The [raw JSON](results.json) records the source revision, file hashes, runtime versions and each trial in execution order.
- A separate [Go driver](driver/main.go) uses HTTP/1.1 keep-alive. Each client waits for the full response before sending another request. There is no pipelining or automatic retry in the timed requests.
- Each trial warms up for one second. The same clients keep their connections open for two seconds of measurements plus the time to finish outstanding requests. Each response must have HTTP 200, a JSON content type and the exact expected bytes. A failed warmup, failed measured request or reconnect during timing aborts the comparison.
- Throughput divides verified requests by actual elapsed time. The driver measures from before the write or reconnect through response validation, sorts all durations and selects nearest-rank percentiles. The [tables](results.md) take each metric’s median across five runs. The ranges give observed extremes. The p99.9 can depend on only a handful of responses in slower trials.
- The driver shares CPU time with the server. A closed loop can understate queueing under overload. Short runs with repeated data say little about sustained capacity, memory growth or bursts. The cross-framework tests exclude TLS, databases, logging, identity providers, downstream calls and external network hops.

### Paired builds

The [before-and-after tables](scale/changes.md) compare the December 23 benchmark baseline [`fdb9b77`](https://github.com/RayenTellissy/caramel/tree/fdb9b77) with the implementation at [`be8d8d5`](https://github.com/RayenTellissy/caramel/tree/be8d8d5). The two builds share the new benchmark fixtures and driver from [`10b42af`](https://github.com/RayenTellissy/caramel/tree/10b42af). The library, task API and SQLite service come from each respective revision. The compiler and pinned dependencies are identical. These tests are separate from the four-framework comparison.

[Raw pairs](scale/changes.csv) follow execution order. The [runner](scale.py) alternates which build runs first and reverses the order of the workloads every round. It starts a fresh process for every measurement. Startup and fixture preparation are outside the timed interval. Throughput trials use the same warmup, duration and response checks as above.

- **Authenticated reads.** 32 clients use valid disposable tokens spaced across the table. The [fixture](scale/main.blood) exercises Managed, StaticTokens and a reader role. It checks three valid keys, missing and unknown credentials, and a forbidden write before timing. The new implementation indexes candidates above four credentials and still checks the full token. The result is specific to the local provider.
- **Sparse task filters.** Setup creates every task over HTTP and checks every reply. It marks the last task complete, then the first. 32 clients request `GET /v1/tasks?done=true`. The response must contain exactly those two tasks in creation order. The [index](../example/main.blood) skips nonmatching groups when at most 1/64 of tasks match. A dense result still requires a scan.
- **Uploads.** One client sends 4 KiB, 64 KiB or 1 MiB. The server reports length and CRC32. The client verifies both. An additional untimed check covers chunked transfer and rejection above the limit.
- **Deletes.** A Python HTTP client deletes the oldest tasks sequentially, with eight warmup deletes and 128 timed deletes. The fixed batch keeps both builds at the same store sizes. Each reply must be an empty 204 on the same connection. The runner then checks every deleted ID, the next surviving task and the completed-task filter. Elapsed time includes the Python client.
- **Activity.** A single client opens a fresh SQLite database through the [notes service](../service/main.blood) and posts a note 100, 300, 500, 700 or 900 ms after an empty feed read. It checks for the event immediately and every 50 ms while absent, then verifies replay. Time to visibility includes POST and polling. The new service can publish after the current I/O batch. Its 20 ms delivery budget per second still permits delays under load.

The [earlier study](scale/README.md) starts at `a742dc6`, after the task storage change. That baseline used a different task collection, so its factors are reported separately.

## Resource checks

The [resource samples](resources.csv) come from separate runs at 32 clients. Each CPU value is the change in process CPU time divided by wall time over about two seconds. A value of 1.00 means one core on average. RSS is resident memory at the second snapshot. Each cell comes from one run and can vary with scheduling, memory allocation and garbage collection.

| Workload | Server | Server cores | Driver cores | Server RSS (MiB) |
| --- | --- | ---: | ---: | ---: |
| Mixed | Caramel | 0.94 | 4.19 | 2.4 |
| Mixed | NestJS | 1.00 | 0.67 | 136.7 |
| Mixed | Go | 4.27 | 3.32 | 23.1 |
| Mixed | Rust | 3.72 | 3.96 | 4.5 |
| Catalog | Caramel | 1.00 | 0.19 | 3.2 |
| Catalog | NestJS | 1.01 | 0.13 | 149.3 |
| Catalog | Go | 7.78 | 0.43 | 47.4 |
| Catalog | Rust | 8.52 | 0.84 | 16.8 |

Caramel’s [reactor](../caramel/server.blood) handled the mixed traffic on about one core. In a separate one-second stack sample at 32 clients, 365 of 446 main-thread samples were in socket reads or sends and another 30 in the event poller. These samples include time waiting in the kernel. Once mix throughput leveled off, adding clients mostly raised latency.

The catalog workload kept Caramel’s one reactor busy. A separate sample found 35 of 401 observations in `writev`, consistent with the large-body send path. Rust’s multithreaded runtime used 8.52 cores on the same workload, with JSON serialization prominent in worker stacks. The server processes had the same machine available and used different amounts of parallelism.

In all 20 mixed trials at 32 clients, throughput multiplied by mean request time in seconds was between 31.980 and 31.993. This matches the 32-request limit of the closed loop. Both processes run on the same host, so the results include kernel, scheduling and client validation costs.

### Cost of the indexed reads

Separate runs of the two largest indexed cases used the same 32 clients and two-second CPU sampling window. The [credential lookup](../caramel/access.blood) and [task filter](../example/main.blood) used to scan the entire collection for these requests. With the new indexes, the client had many more responses to validate. In one-second stack samples of the new build, socket reads and sends accounted for 369 of 440 main-thread samples on authenticated reads and 370 of 443 on filtered reads.

| Workload | Server cores before → after | Driver cores before → after | Server RSS before → after |
| --- | ---: | ---: | ---: |
| 50,000 credentials | 1.00 → 0.94 | 0.01 → 4.05 | 9.7 → 11.3 MiB |
| Two matches in a million tasks | 1.00 → 0.90 | 0.07 → 3.89 | 100.0 → 62.1 MiB |

These are whole-process snapshots. The task storage layout also changed between builds, so the memory figures cannot isolate the cost of the index.

## Reproduce

Install Blood 0.0.20, Go, Rust with Cargo, Node.js with npm and Python 3.9 or later. Run from the repository root with the toolchains on PATH.

```sh
blood pkg fetch
make bench-verify
make bench
python3 bench/report.py --check
```

`make bench-verify` checks all seven configurations and exercises authenticated requests, binary uploads, pipelined task responses and deletes. `make bench` runs the framework comparison and generates the HTML and Markdown tables. Allow about 17 minutes after compilation. The runner replaces the raw results only after every trial succeeds. An interrupted run leaves a partial file.

To run the paired comparison, use a checkout with the baseline commit available. Copy the fixtures into a fresh snapshot of the old source, keeping its library and examples intact.

```sh
make examples bench-caramel-build
original=$(mktemp -d)
git archive fdb9b77 | tar -x -C "$original"
cp Makefile workspace.blood "$original/"
mkdir -p "$original/bench/scale"
cp bench/scale/*.blood "$original/bench/scale/"
cp bench/caramel/*.blood "$original/bench/caramel/"
(cd "$original" && blood pkg fetch && make examples bench-caramel-build)
python3 bench/scale.py --changes --baseline "$original/bin" > bench/scale/changes.partial &&
  mv bench/scale/changes.partial bench/scale/changes.csv
```

To regenerate all six PNGs and the paired tables after both runs, install the optional renderer dependencies. The regular report check needs only Python.

```sh
npm --prefix bench/figures ci --ignore-scripts --no-audit --no-fund
python3 bench/report.py --images
python3 bench/report.py --images --check
```

The check validates source hashes, coverage, rates, latency order and the concurrency limit. With `--images`, it also validates pair order and compares the six PNGs against a fresh local render. Fonts and rasterization can vary by platform. The CPU and memory samples are collected separately with `python3 bench/resources.py` on macOS.
