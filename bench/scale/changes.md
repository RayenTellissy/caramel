# Caramel before and after the December optimizations

[Method and reproduction](../README.md#paired-builds) · [Raw pairs](changes.csv) · [Cross-framework results](../results.md)

**5 paired rounds** comparing `fdb9b77` with `be8d8d5` using identical fixtures. The throughput trials verified 24,247,004 responses with zero errors or measured reconnects. Delete batches and feed checks are counted separately.

Each result is a median with the minimum and maximum in parentheses. Factors above 1× favor the new build. The factor divides the two medians. The final column shows the range of ratios within individual pairs.

[Throughput](#throughput) · [Elapsed time](#elapsed-time) · [Feed observations](#feed-observations) · [Latency percentiles](#latency-percentiles)

## Throughput

Read item, credentials and tasks use 32 clients. The catalog and uploads use one client. Each task query returns two completed tasks regardless of store size.

![Authenticated reads and filtered tasks](indexes.png)

| Workload | Before req/s | After req/s | Before p99 ms | After p99 ms | Factor | Paired range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Read item | 207,227 (206,515–209,241) | 206,426 (206,052–209,327) | 0.327 | 0.329 | 1.00× | 0.99–1.01× |
| 10,000-item catalog | 4,256 (3,722–4,293) | 5,936 (5,844–6,071) | 0.276 | 0.193 | 1.39× | 1.39–1.61× |
| 2 credentials | 197,171 (194,052–200,101) | 196,786 (194,007–203,677) | 0.363 | 0.358 | 1.00× | 0.98–1.03× |
| 1,000 credentials | 28,436 (27,876–29,085) | 196,163 (194,426–198,161) | 2.232 | 0.363 | 6.90× | 6.68–7.07× |
| 10,000 credentials | 3,244 (3,165–3,262) | 197,756 (195,890–198,881) | 19.122 | 0.359 | 60.96× | 60.30–62.27× |
| 50,000 credentials | 670 (658–676) | 194,496 (191,207–196,386) | 92.520 | 0.363 | 290.09× | 289.82–292.16× |
| 1,000 tasks | 197,325 (194,468–201,422) | 203,087 (199,544–211,136) | 0.346 | 0.338 | 1.03× | 1.01–1.05× |
| 100,000 tasks | 25,821 (25,523–25,857) | 203,125 (199,783–204,657) | 2.405 | 0.336 | 7.87× | 7.75–7.91× |
| 1,000,000 tasks | 1,965 (1,955–2,048) | 204,382 (203,387–207,614) | 31.465 | 0.334 | 104.00× | 100.69–104.75× |
| 4 KiB upload | 53,156 (52,829–53,429) | 53,249 (53,157–53,346) | 0.027 | 0.026 | 1.00× | 1.00–1.01× |
| 64 KiB upload | 17,450 (17,426–17,462) | 20,700 (20,591–20,771) | 0.066 | 0.057 | 1.19× | 1.18–1.19× |
| 1 MiB upload | 1,428 (1,419–1,446) | 1,836 (1,832–1,837) | 0.738 | 0.573 | 1.29× | 1.27–1.29× |

## Elapsed time

![Upload, deletion and activity measurements](operations.png)

The delete metric is the mean time per operation in a batch of 128. Feed timing includes the write and the time until a poll sees the correct entry.

| Workload | Before ms | After ms | Factor | Paired range |
| --- | ---: | ---: | ---: | ---: |
| Delete from 1,000 tasks | 0.078 (0.044–0.083) | 0.061 (0.047–0.071) | 1.28× | 0.91–1.36× |
| Delete from 100,000 tasks | 0.289 (0.283–0.291) | 0.048 (0.047–0.048) | 6.09× | 5.87–6.16× |
| Create note (POST) | 1.518 (1.408–1.818) | 1.598 (1.166–1.758) | 0.95× | 0.82–1.42× |
| POST to first feed entry | 517.959 (124.300–938.303) | 2.093 (1.646–2.355) | 247.50× | 52.79–475.15× |

## Feed observations

The offset is the wait after reading an empty feed. Visibility starts at the beginning of the POST. The first poll starts immediately after the POST returns. Empty polls trigger a 50 ms wait.

| Offset | Before POST ms | After POST ms | Before polls | After polls | Before visible ms | After visible ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 ms | 1.518 | 1.598 | 17 | 1 | 938.303 | 1.975 |
| 300 ms | 1.460 | 1.465 | 14 | 1 | 750.612 | 2.093 |
| 500 ms | 1.408 | 1.709 | 10 | 1 | 517.959 | 2.271 |
| 700 ms | 1.657 | 1.166 | 7 | 1 | 350.568 | 1.646 |
| 900 ms | 1.818 | 1.758 | 3 | 1 | 124.300 | 2.355 |

## Latency percentiles

Milliseconds per verified request. Each entry gives the median of the per-run percentiles. A few slow requests can move p99.9 substantially when a trial has low throughput.

| Workload | Build | p50 | p95 | p99 | p99.9 |
| --- | --- | ---: | ---: | ---: | ---: |
| Read item | before | 0.144 | 0.256 | 0.327 | 0.505 |
| Read item | after | 0.145 | 0.257 | 0.329 | 0.513 |
| 10,000-item catalog | before | 0.241 | 0.264 | 0.276 | 0.303 |
| 10,000-item catalog | after | 0.168 | 0.178 | 0.193 | 0.229 |
| 2 credentials | before | 0.149 | 0.274 | 0.363 | 0.558 |
| 2 credentials | after | 0.149 | 0.275 | 0.358 | 0.557 |
| 1,000 credentials | before | 1.095 | 1.246 | 2.232 | 2.361 |
| 1,000 credentials | after | 0.149 | 0.274 | 0.363 | 0.551 |
| 10,000 credentials | before | 9.536 | 10.025 | 19.122 | 19.674 |
| 10,000 credentials | after | 0.148 | 0.271 | 0.359 | 0.560 |
| 50,000 credentials | before | 45.971 | 49.160 | 92.520 | 96.666 |
| 50,000 credentials | after | 0.150 | 0.279 | 0.363 | 0.580 |
| 1,000 tasks | before | 0.149 | 0.274 | 0.346 | 0.523 |
| 1,000 tasks | after | 0.147 | 0.265 | 0.338 | 0.532 |
| 100,000 tasks | before | 1.197 | 1.268 | 2.405 | 2.477 |
| 100,000 tasks | after | 0.146 | 0.263 | 0.336 | 0.522 |
| 1,000,000 tasks | before | 15.646 | 16.059 | 31.465 | 31.907 |
| 1,000,000 tasks | after | 0.146 | 0.261 | 0.334 | 0.512 |
| 4 KiB upload | before | 0.018 | 0.022 | 0.027 | 0.049 |
| 4 KiB upload | after | 0.018 | 0.022 | 0.026 | 0.049 |
| 64 KiB upload | before | 0.057 | 0.062 | 0.066 | 0.093 |
| 64 KiB upload | after | 0.048 | 0.054 | 0.057 | 0.083 |
| 1 MiB upload | before | 0.705 | 0.718 | 0.738 | 0.767 |
| 1 MiB upload | after | 0.550 | 0.562 | 0.573 | 0.604 |
