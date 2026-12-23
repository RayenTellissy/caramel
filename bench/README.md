# HTTP benchmarks

[Interactive results](results.html) · [Raw trials and machine metadata](results.json) · [Runner](run.py) · [Driver](driver/main.go)

## Reproduce

From the workspace root with Blood 0.0.20, Go, Node.js, npm and Python 3.9+ installed, run the following.

```sh
make bench-verify
make bench
```

The first command builds all three implementations and checks the contracts without timing anything. The second runs the same checks, launches the load tests and writes the report. It takes about five minutes after compilation. To extend the trials after building, use the commands below with `blood` and `go` on PATH.

```sh
python3 bench/run.py --rounds 5 --warmup 5 --seconds 20
make report
```

To verify the recorded source hashes, trial counts, durations, rates, percentile ordering and generated chart, run `python3 bench/report.py --check`. The report records hashes of the benchmark sources, Caramel package and lockfiles. It cannot certify machine conditions or reconstruct every toolchain input.

The runner replaces the results file only after every trial succeeds. An interrupted run leaves a partial file. Keep the machine idle, plugged in and on a consistent power profile. Record the runtime versions and machine conditions with any numbers you share.

## What runs

| Server | Configuration |
| --- | --- |
| [Caramel](caramel/main.blood) | Release build, generated Blood HTTP router, Caramel JSON media policy, validation and problem responses. Documentation disabled. |
| [Managed](caramel/main.blood) | Same executable with Caramel's public guard, no-op hooks, counters, request IDs, response headers and a global token bucket set high enough to avoid throttling. |
| [NestJS](nest/main.ts) | Compiled TypeScript, Nest's Express adapter in production mode. Controller decorators and built-in integer and Boolean pipes. JSON parser limited to 4096 bytes. Logging and ETags disabled. |
| [Go](go/main.go) | Standard library net/http ServeMux and encoding/json, default Go runtime parallelism. |
| Go (1 P) | Same binary with GOMAXPROCS=1. This limits parallel execution of Go code, without pinning the process to a dedicated core. |

Every app listens on an ephemeral loopback port. The client sends two kinds of valid HTTP/1.1 request with keep-alive and no pipelining.

| Workload | Request | Checked response |
| --- | --- | --- |
| Read | `GET /v1/items/42?active=true` | `{"id":42,"active":true}` |
| Calculate | `POST /v1/quotes` with `{"quantity":3,"unit_price":125}` | `{"total":375}` |

The read handler converts path and query values. The calculation handler decodes JSON and checks both numbers are integers between 1 and 1,000,000. Both serialize the computed object. The driver validates every successful response's status, JSON content type and bytes. Before timing, the runner verifies alternate inputs, invalid path and query values, zero quantity and broken JSON. Caramel's JSON decoder returns 422 for malformed JSON. Express and Go return 400. The checks cover a common workload. The servers differ on error bodies, numeric limits, response headers and other edge cases.

## How to read the results

- The runner rotates which server starts first. Each server gets a new process per round. Each process runs four trials, alternating forward and reverse order across rounds. Only one server runs at once.
- A separate Go process runs a closed loop with one outstanding request per client. After a one-second warmup per trial, the same workers keep their connections open for two seconds of measurements. The measurement includes the time to finish outstanding requests. Reconnects are counted.
- Throughput equals verified responses divided by elapsed time. The driver records the elapsed time for every request through response validation, sorts those samples and uses nearest-rank percentiles. The report takes the median of each metric across five runs. Open the ranges table to inspect variability. The displayed p99 is the median of the five p99s.
- The driver and server share a machine and its CPU budget. Client work, runtime scheduling, loopback and connection handling can dominate these small requests. A closed loop can understate queueing delays under overload. Short trials do not measure sustained capacity, memory growth, resilience or the effect of traffic bursts.
- No TLS, database I/O, identity provider, application logging, external network or downstream calls are timed. The Managed variant isolates additional framework work. It does not exercise the persistent notes application. Measure the actual deployment and application mix before sizing hosts or setting latency objectives.
