"""Generate standalone HTML and Markdown from completed raw trials."""
import argparse
import base64
import collections
import hashlib
import itertools
import json
import math
import pathlib
import statistics

HERE = pathlib.Path(__file__).resolve().parent
SERVERS = ("Caramel", "NestJS", "Go", "Rust", "Managed", "Go (1 P)", "Rust (1T)")
WORKLOADS = {"get": "Read an item", "post": "Quote one item", "cart": "Total a 64-item cart"}
CLIENTS = (32, 1)


def check_sources(metadata):
    for name, digest in metadata["sha256"].items():
        path = (HERE.parent / name).resolve()
        if not path.is_relative_to(HERE.parent) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Source has changed since the benchmark ran: {name}")


def summarize(raw):
    meta = raw["metadata"]
    groups = collections.defaultdict(list)
    for row in raw["trials"]:
        if row["success"] < 1 or row["seconds"] < meta["seconds"]:
            raise ValueError("Empty or short trial")
        if row["errors"] or row["warmup_errors"]:
            raise ValueError("Trial includes failed requests")
        if not math.isclose(row["rps"], row["success"] / row["seconds"]):
            raise ValueError("Throughput disagrees with count and duration")
        if not 0 <= row["p50_ms"] <= row["p95_ms"] <= row["p99_ms"] or not math.isfinite(row["p99_ms"]):
            raise ValueError("Invalid latency percentiles")
        # No worker has two requests in flight. All intervals fit inside the measured duration.
        if not 0 < row["rps"] * row["mean_ms"] / 1000 <= row["clients"] + 1e-6:
            raise ValueError("Mean latency and throughput exceed the concurrency limit")
        groups[(row["server"], row["case"], row["clients"])].append(row)
    if set(groups) != set(itertools.product(SERVERS, WORKLOADS, CLIENTS)):
        raise ValueError("Missing or unexpected server, workload or concurrency level")
    summary = []
    for clients, case, name in itertools.product(CLIENTS, WORKLOADS, SERVERS):
        rows = groups[(name, case, clients)]
        if sorted(r["round"] for r in rows) != list(range(1, meta["rounds"] + 1)):
            raise ValueError(f"Incomplete trials for {name} {case} {clients}")
        medians = {k: statistics.median(r[k] for r in rows) for k in ["rps", "p50_ms", "p95_ms", "p99_ms"]}
        rates = [r["rps"] for r in rows]
        summary.append(dict(name=name, case=case, clients=clients, **medians, low=min(rates), high=max(rates)))
    return dict(rows=summary, cpu=meta["cpu"], rounds=meta["rounds"], duration=meta["seconds"],
                date=meta["started"][:10], trials=len(raw["trials"]), warmup=meta["warmup"],
                count=sum(r["success"] for r in raw["trials"]),
                connections=sum(r["new_connections"] for r in raw["trials"]),
                errors=sum(r["errors"] + r["warmup_errors"] for r in raw["trials"]))


def markdown(data):
    lines = [
        "# HTTP benchmark results", "",
        f"{data['date']} · {data['cpu']} · HTTP/1.1 keep-alive on loopback", "",
        f"**{data['count']:,} verified responses** across {data['trials']} timed trials. "
        f"{data['errors']} errors including warmup and {data['connections']:,} new connections during timing.", "",
        f"Each cell shows the median of {data['rounds']} trials with {data['warmup']} s of warmup and "
        f"{data['duration']} s of measurement per trial. The range spans the slowest and fastest trials. "
        "Latency columns show the median of each trial’s percentile in milliseconds.", "",
        "[Method and configurations](README.md) · [Raw trials](results.json) · [Standalone chart](results.html)", "",
    ]
    for clients in CLIENTS:
        lines += [f"## {clients} client{'s' if clients > 1 else ''}", ""]
        for case, title in WORKLOADS.items():
            lines += [f"### {title}", "",
                      "| Server | Req/s | Req/s range | p50 ms | p95 ms | p99 ms |",
                      "| --- | ---: | ---: | ---: | ---: | ---: |"]
            for row in data["rows"]:
                if (row["clients"], row["case"]) == (clients, case):
                    lines.append("| {name} | {rps:,.0f} | {low:,.0f}–{high:,.0f} | "
                                 "{p50_ms:.3f} | {p95_ms:.3f} | {p99_ms:.3f} |".format(**row))
            lines.append("")
    return "\n".join(lines)


def chart(data):
    template = (HERE / "chart.html").read_text()
    payload = json.dumps(data, ensure_ascii=True).replace("<", "\\u003c")
    icon = (HERE.parent / "docs/brand/mark.png").read_bytes()
    template = template.replace("/*MARK*/", base64.b64encode(icon).decode("ascii"))
    return template.replace("/*FIGURE*/", (HERE / "figure.js").read_text()).replace("/*DATA*/null", payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="check the recorded sources and reports without writing")
    args = parser.parse_args()
    raw = json.loads((HERE / "results.json").read_text())
    data = summarize(raw)
    if args.check:
        check_sources(raw["metadata"])
    for filename, content in [("results.html", chart(data)), ("results.md", markdown(data))]:
        path = HERE / filename
        if args.check:
            if content != path.read_text():
                raise ValueError(f"{filename} is stale. Run make report.")
        else:
            path.write_text(content)
    for row in data["rows"]:
        print("{clients:2}  {case:4}  {name:10}  {rps:8,.0f} req/s  {p50_ms:.3f} / {p95_ms:.3f} / {p99_ms:.3f} ms".format(**row))
    print(f"{data['count']:,} successful responses, {data['errors']} errors")
