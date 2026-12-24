# Caramel before and after

This earlier study compares `a742dc6` and `33e62ca`. See the [new comparison from the December 23 baseline](changes.md) for task deletes, large JSON responses and the effects of the earlier storage change.

[Main trials](results.csv) · [Clean-build trials](replication.csv) · [Run the comparison](#reproduce) · [HTTP benchmarks across frameworks](../README.md)

**With 50,000 static credentials, Caramel served 299.8× as many authenticated reads per second.** The task API served 105.0× as many filtered reads per second when two of a million tasks matched. Both cases exceeded 100× in each of the five initial pairs. In [clean builds](#clean-build-checks), some task trials fell below 100×. The standard routes showed no clear improvement.

The driver verified **50,108,469 timed responses** in 220 throughput trials, with zero measured or warmup errors and zero reconnects during measurement. The main tables give the median of five trials and the full range. Factors use unrounded medians.

## Throughput as the workload grows

| Workload | Before (req/s) | After (req/s) | After / before |
| --- | ---: | ---: | ---: |
| 2 static credentials | 194,791 (183,204–201,365) | 192,709 (191,289–196,471) | 0.99× |
| 1,000 static credentials | 28,348 (27,894–29,155) | 193,009 (186,934–194,862) | 6.81× |
| 10,000 static credentials | 3,181 (3,082–3,239) | 192,476 (185,470–200,352) | 60.50× |
| 50,000 static credentials | 659 (632–669) | 197,487 (190,804–199,294) | 299.78× |
| 2 matches in 1,000 tasks | 195,483 (189,874–199,586) | 201,406 (197,726–207,422) | 1.03× |
| 2 matches in 100,000 tasks | 21,324 (20,067–21,641) | 204,612 (187,140–205,803) | 9.60× |
| 2 matches in 1,000,000 tasks | 1,917 (1,787–1,919) | 201,279 (185,633–206,129) | 105.00× |
| 4 KiB upload | 52,069 (50,597–52,828) | 52,199 (50,936–52,537) | 1.00× |
| 64 KiB upload | 17,086 (16,842–17,130) | 20,317 (19,991–20,419) | 1.19× |
| 1 MiB upload | 1,513 (1,443–1,612) | 1,944 (1,909–2,086) | 1.28× |

At 50,000 credentials, median p99 latency went from 94.83 to 0.36 ms. For the million-task filter it went from 32.48 to 0.34 ms. Returning a full list still requires reading and encoding every task.

## Time until a new note appears in the feed

| Activity timing | Before (ms) | After (ms) | Before / after |
| --- | ---: | ---: | ---: |
| POST through first visible entry | 545.94 (112.41–926.20) | 1.93 (1.11–2.27) | 283.07× |
| POST only | 1.49 (0.66–1.64) | 1.36 (0.85–1.79) | 1.10× |

The [notes service](../../service/main.blood) can now publish committed activity after the current I/O batch. The original service waited for a one-second timer. With the change, the first read after the POST returned the event in all five trials. In the original runs the last empty read began a median of 490.1 ms after the POST started. The improvement comes from removing the wait for publication. POST times overlapped, and both builds commit the note and queue entry together.

## Standard HTTP cases

The [standard cases](../README.md#requests) read an item, quote a price or total a 64-item cart. All before-and-after ranges overlapped. Changes in median throughput ranged from −2.3% to +0.3%.

| Workload and clients | Before (req/s) | After (req/s) | After / before |
| --- | ---: | ---: | ---: |
| Core GET, 1 | 62,664 (61,895–62,852) | 62,589 (61,993–62,807) | 1.00× |
| Core POST, 1 | 63,227 (61,816–63,548) | 62,929 (62,827–63,065) | 1.00× |
| Core CART, 1 | 56,467 (55,572–56,661) | 55,982 (55,615–56,202) | 0.99× |
| Core GET, 32 | 203,159 (192,268–205,360) | 202,362 (191,105–205,109) | 1.00× |
| Core POST, 32 | 204,767 (202,186–207,666) | 203,946 (194,278–208,014) | 1.00× |
| Core CART, 32 | 188,763 (187,770–190,203) | 186,471 (182,801–188,838) | 0.99× |
| Managed GET, 1 | 61,594 (61,250–61,656) | 61,387 (61,080–61,439) | 1.00× |
| Managed POST, 1 | 61,643 (58,911–62,035) | 61,800 (60,799–62,863) | 1.00× |
| Managed CART, 1 | 55,694 (55,246–56,301) | 55,253 (55,116–56,187) | 0.99× |
| Managed GET, 32 | 197,661 (191,488–201,894) | 198,066 (189,319–204,219) | 1.00× |
| Managed POST, 32 | 196,987 (185,634–204,215) | 195,107 (187,710–202,641) | 0.99× |
| Managed CART, 32 | 181,722 (172,656–184,535) | 177,594 (167,831–182,931) | 0.98× |

## Clean-build checks

Both revisions were rebuilt in fresh directories and measured on AC power. Across ten pairs with alternating build order, the 50,000-credential case reached **284.2×** and the million-task case reached **104.4×**. All ten credential pairs and seven of the ten task pairs exceeded 100×. Individual task pairs across both clean-build runs ranged from 92.2× to 110.9×.

The two-credential case was 4.8% slower in the first repeat. The difference narrowed to 0.7% when the run order alternated. The ranges overlapped in both runs. The single-note activity entry was visible on the first read in all five new-build checks.

<details>
<summary>Clean-build medians, ranges and run order</summary>

The [additional trials](replication.csv) include 29,960,233 more timed responses with zero errors or measured reconnects. Values are requests per second except for activity, where smaller times are better. The factor measures the improvement in each case.

| Pairs | Workload | Before | After | Factor |
| ---: | --- | ---: | ---: | ---: |
| 5 | 2 credentials | 186,227 (178,511–190,955) | 177,236 (172,750–182,591) | 0.95× |
| 5 | 50,000 credentials | 649 (644–673) | 183,544 (180,817–190,393) | 282.91× |
| 5 | 2 matches in 1,000,000 tasks | 1,871 (1,844–2,041) | 188,233 (180,912–198,998) | 100.62× |
| 5 | 1 MiB upload | 1,437 (1,432–1,439) | 1,879 (1,854–1,886) | 1.31× |
| 5 | Activity visibility (ms) | 524.01 (108.70–934.63) | 0.62 (0.56–2.31) | 842.46× |
| 10 | 2 credentials | 180,837 (178,033–186,815) | 179,534 (172,988–187,824) | 0.99× |
| 10 | Core GET | 193,467 (186,822–202,356) | 190,001 (184,886–198,113) | 0.98× |
| 10 | 50,000 credentials | 654 (633–673) | 185,784 (175,834–199,934) | 284.18× |
| 10 | 2 matches in 1,000,000 tasks | 1,825 (1,788–1,973) | 190,555 (181,362–201,120) | 104.42× |

The five-pair series (`rebuild`) ran the original build first, as in the main comparison. The two ten-pair series used the same `measure` function and 32 clients. The `small` series measured two credentials and a core GET. The `large` series measured 50,000 credentials and a million tasks. Both ten-pair series started with the new build, swapped build order every round and swapped workload order every two rounds. The CSV preserves execution order.

</details>

## How to read the results

The [runner](../scale.py) alternated release builds of `a742dc6` and `33e62ca` for every case, starting a fresh server each time and reversing workload order every other round. Both used Blood 0.0.20, the same pinned packages and the same Go 1.27.5 [driver](../driver/main.go). The tests ran on 24 December 2026 on a 10-core Apple M5 with 24 GiB RAM and macOS 26.6. The machine started on battery and finished with AC power connected. Other desktop applications were running.

Each client kept one HTTP/1.1 request in flight on loopback. After one second of warmup, each throughput trial ran for two seconds plus the time to finish outstanding requests. Every response had to match the status, JSON media type and expected bytes. Startup, fixture setup, TLS, external networks and external identity providers are outside these measurements.

- **Authenticated GET.** 32 clients use valid credentials spaced across the table. The [fixture](main.blood) uses 64-character test tokens, a role check, Managed request processing and a limiter set to one million requests per second with the same burst. The runner also tests missing and unknown credentials and a forbidden route. `StaticTokens` is for local development.
- **Filtered list.** The runner creates every task over HTTP, checks each response and completes the last task before the first. 32 clients call `GET /v1/tasks?done=true`. The two matches must come back in creation order. Only setup uses pipelining.
- **Upload.** One client sends binary data. The driver checks the length and computes the expected CRC32 independently. The 1 MiB body limit stays in force.
- **Activity.** One client creates a note in a fresh SQLite database 100, 300, 500, 700 or 900 ms after an initial empty feed read. It checks `/v1/activity` immediately after the POST and every 50 ms while empty. The timer includes polling delay and ends with the first correct feed response. The runner then checks event replay. The CSV records the last empty poll’s start as a lower bound. Under sustained load, deliveries share a 20 ms budget per second and can wait for the recovery tick.

## Where the time went

Separate one-second stack profiles of release builds with symbols explain the size of the gains. Each fraction is the number of main-thread samples in the named code divided by all main-thread samples for that run.

| Workload | Sampled code | Before | After |
| --- | --- | ---: | ---: |
| 50,000 credentials | Full-token comparison | 830/848 | 16/875 |
| Two matches in a million tasks | Socket read and send | 14/810 | 758/876 |
| 1 MiB upload | Read and poll | 470/861 | 319/870 |
| Standard GET, 32 clients | Socket read and send | 762/875 | 756/880 |

The [credential index](../../caramel/access.blood) uses a digest prefix to select a candidate. It still compares the full token and scans ambiguous buckets. The [task store](../../example/main.blood) previously spent 795 of 810 samples in the list scan. It now sorts only matching groups of 64 IDs when at most 1/64 of the tasks match. Denser filters still scan in creation order. Writes maintain both indexes under the existing lock.

The [reactor](../../caramel/server.blood) starts with 4 KiB reads and can request up to 64 KiB after checking the head. It sends large standard JSON replies with one vectored write and queues only unsent bytes on backpressure.

The samples include kernel wait time. The server used about one core and the busiest driver about four. They shared the machine, so these results include scheduling and load-generator costs. The short, repeated requests do not predict production capacity.

## Reproduce

From the repository root with Blood 0.0.20, Go and Python 3.9 or later on PATH, build both revisions. The current runner checks the new catalog route as well, so copy both benchmark fixtures. The Caramel library, task API and notes service stay at the original revision. The runner uses one copy of the current driver for both builds.

```sh
blood pkg fetch
make examples bench-caramel-build
python3 bench/scale.py --verify

original=$(mktemp -d)
git archive a742dc6 | tar -x -C "$original"
cp Makefile workspace.blood "$original/"
mkdir -p "$original/bench/scale"
cp bench/scale/*.blood "$original/bench/scale/"
cp bench/caramel/*.blood "$original/bench/caramel/"
(cd "$original" && blood pkg fetch && make examples bench-caramel-build)

python3 bench/scale.py --baseline "$original/bin" > comparison.csv
```

Omit `--baseline` to measure the current build alone. The defaults are `--rounds 5 --warmup 1 --seconds 2`. The [cross-framework comparison](../README.md) runs separately.
