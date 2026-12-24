"""Generate standalone HTML and Markdown from completed raw trials."""
import argparse
import base64
import collections
import hashlib
import json
import math
import pathlib
import statistics
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
SERVERS = ("Caramel", "Rust", "Go", "NestJS")
CONTROLS = ("Managed", "Go (1 P)", "Rust (1T)")
ROUTES = {"get": "Read an item", "post": "Quote one item", "cart": "Total a 64-item cart"}
STANDARD = [(key, n) for n in (32, 1) for key in ROUTES]
MIXED = [("mixed", n) for n in (1, 8, 32, 128)]
CATALOG = [("catalog", n) for n in (1, 32)]
PERCENTILES = ("p50_ms", "p95_ms", "p99_ms", "p999_ms")


def check_sources(metadata):
    for name, digest in metadata["sha256"].items():
        path = (HERE.parent / name).resolve()
        if not path.is_relative_to(HERE.parent) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Source has changed since the benchmark ran: {name}")


def validate(row, duration):
    if row["success"] < 1 or row["seconds"] < duration:
        raise ValueError("Empty or short trial")
    if row["errors"] or row["warmup_errors"] or row["new_connections"]:
        raise ValueError("Trial includes errors or reconnects")
    if not math.isclose(row["rps"], row["success"] / row["seconds"]):
        raise ValueError("Throughput disagrees with count and duration")
    latencies = [row[k] for k in PERCENTILES]
    if latencies != sorted(latencies) or not all(math.isfinite(x) and x >= 0 for x in latencies):
        raise ValueError("Invalid latency percentiles")
    # No worker has two requests in flight. All intervals fit inside the measured duration.
    if not 0 < row["rps"] * row["mean_ms"] / 1000 <= row["clients"] + 1e-6:
        raise ValueError("Mean latency and throughput exceed the concurrency limit")


def summarize(raw):
    meta = raw["metadata"]
    groups = collections.defaultdict(list)
    for row in raw["trials"]:
        validate(row, meta["seconds"])
        groups[(row["server"], row["case"], row["clients"])].append(row)
    expected = [(s, k, n) for k, n in STANDARD + MIXED + CATALOG for s in SERVERS]
    expected += [(s, k, n) for k, n in STANDARD for s in CONTROLS]
    if set(groups) != set(expected):
        raise ValueError("Missing or unexpected server, workload or concurrency level")
    summary, trials = [], []
    for name, case, clients in expected:
        rows = groups[(name, case, clients)]
        if sorted(r["round"] for r in rows) != list(range(1, meta["rounds"] + 1)):
            raise ValueError(f"Incomplete trials for {name} {case} {clients}")
        # Validate the full capture, but count only the four servers in the comparison.
        if name in CONTROLS:
            continue
        trials.extend(rows)
        medians = {k: statistics.median(r[k] for r in rows) for k in ("rps", "mean_ms", *PERCENTILES)}
        rates = [r["rps"] for r in rows]
        tails = [r["p99_ms"] for r in rows]
        summary.append(dict(name=name, case=case, clients=clients, **medians,
                            low=min(rates), high=max(rates), p99_low=min(tails), p99_high=max(tails)))
    return dict(rows=summary, cpu=meta["cpu"], rounds=meta["rounds"], duration=meta["seconds"],
                date=meta["started"][:10], trials=len(trials), warmup=meta["warmup"],
                count=sum(r["success"] for r in trials),
                connections=sum(r["new_connections"] for r in trials),
                errors=sum(r["errors"] + r["warmup_errors"] for r in trials))


def markdown(data):
    lines = [
        "# HTTP benchmark results", "",
        f"{data['date']} · {data['cpu']} · HTTP/1.1 keep-alive on loopback", "",
        f"**{data['count']:,} verified responses** across {data['trials']} timed trials. "
        f"{data['errors']} errors including warmup and {data['connections']:,} new connections during timing.", "",
        f"Rates and latencies are medians of {data['rounds']} trials with {data['warmup']} s of warmup and "
        f"{data['duration']} s of measurement per trial. Ranges show the observed minimum and maximum. "
        "The mixed cycle has six reads, three quotes and one cart. Each catalog returns 275,001 JSON bytes.", "",
        "[Method](README.md) · [Raw trials](results.json) · [Interactive chart](results.html)", "",
        "![Caramel, Rust, Go and NestJS on mixed traffic at 32 concurrent clients](comparison.png)", "",
        "[Mixed traffic](#mixed-traffic) · [Tail latency](#tail-latency) · "
        "[Catalog](#10000-item-catalog) · [Individual routes](#individual-routes)", "",
    ]
    for title, cases, picture in [
        ("Mixed traffic", MIXED, "mixed.png"),
        ("10,000-item catalog", CATALOG, "catalog.png"),
        ("Individual routes", STANDARD, "results.png"),
    ]:
        lines += [f"## {title}", "", f"![{title} throughput and latency]({picture})", ""]
        for case, clients in cases:
            name = ROUTES[case] + " · " if case in ROUTES else ""
            lines += [f"### {name}{clients} client{'s' if clients > 1 else ''}", "",
                      "| Server | Req/s | Req/s range | Mean ms | p50 ms | p95 ms | p99 ms | p99 range (ms) | p99.9 ms |",
                      "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
            for row in data["rows"]:
                if (row["clients"], row["case"]) == (clients, case):
                    lines.append("| {name} | {rps:,.0f} | {low:,.0f}–{high:,.0f} | {mean_ms:.3f} | "
                                 "{p50_ms:.3f} | {p95_ms:.3f} | {p99_ms:.3f} | {p99_low:.3f}–{p99_high:.3f} | "
                                 "{p999_ms:.3f} |".format(**row))
            lines.append("")
        if cases == MIXED:
            lines += ["### Tail latency", "", "![Mixed traffic latency percentiles at 32 and 128 clients](latency.png)", ""]
    return "\n".join(lines)


def chart(data):
    template = (HERE / "chart.html").read_text()
    payload = json.dumps(data, ensure_ascii=True).replace("<", "\\u003c")
    icon = (HERE.parent / "docs/brand/mark.png").read_bytes()
    template = template.replace("/*MARK*/", base64.b64encode(icon).decode("ascii"))
    return template.replace("/*FIGURE*/", (HERE / "figure.js").read_text()).replace("/*DATA*/null", payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--images", action="store_true", help="render the five comparison charts")
    parser.add_argument("--check", action="store_true", help="check the recorded sources and reports without writing")
    args = parser.parse_args()
    raw = json.loads((HERE / "results.json").read_text())
    data = summarize(raw)
    if args.check or args.images:
        check_sources(raw["metadata"])
    reports = {"results.html": chart(data), "results.md": markdown(data)}
    if args.images:
        cmd = ["node", str(HERE / "figures/render.cjs")]
        if args.check:
            cmd.append("--check")
        subprocess.run(cmd, input=json.dumps(data), text=True, check=True)
    for filename, content in reports.items():
        path = HERE / filename
        if args.check:
            if content != path.read_text():
                raise ValueError(f"{filename} is stale. Run make report.")
        else:
            path.write_text(content)
    for row in data["rows"]:
        print("{clients:2}  {case:4}  {name:10}  {rps:8,.0f} req/s  {p50_ms:.3f} / {p95_ms:.3f} / {p99_ms:.3f} ms".format(**row))
    print(f"{data['count']:,} successful responses, {data['errors']} errors")
