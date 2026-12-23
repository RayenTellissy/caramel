"""Generate a standalone chart from the completed raw trials, without dependencies."""
import argparse
import collections
import hashlib
import itertools
import json
import math
import pathlib
import statistics

HERE = pathlib.Path(__file__).resolve().parent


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
        if not math.isclose(row["rps"], row["success"] / row["seconds"]):
            raise ValueError("Throughput disagrees with count and duration")
        if not 0 <= row["p50_ms"] <= row["p95_ms"] <= row["p99_ms"] or not math.isfinite(row["p99_ms"]):
            raise ValueError("Invalid latency percentiles")
        groups[(row["server"], row["case"], row["clients"])].append(row)
    summary = []
    for (name, case, clients), rows in groups.items():
        if sorted(r["round"] for r in rows) != list(range(1, meta["rounds"] + 1)):
            raise ValueError(f"Incomplete trials for {name} {case} {clients}")
        medians = {k: statistics.median(r[k] for r in rows) for k in ["rps", "p50_ms", "p95_ms", "p99_ms"]}
        rates = [r["rps"] for r in rows]
        summary.append(dict(name=name, case=case, clients=clients, **medians, low=min(rates), high=max(rates)))
    servers = ("Caramel", "Managed", "NestJS", "Go", "Go (1 P)")
    if set(groups) != set(itertools.product(servers, ("get", "post"), (1, 32))):
        raise ValueError("Missing or unexpected server, workload or concurrency level")
    return dict(rows=summary, cpu=meta["cpu"], rounds=meta["rounds"], duration=meta["seconds"],
                count=sum(r["success"] for r in raw["trials"]),
                errors=sum(r["errors"] + r["warmup_errors"] for r in raw["trials"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="check the recorded sources and chart without writing")
    args = parser.parse_args()
    raw = json.loads((HERE / "results.json").read_text())
    data = summarize(raw)
    template = (HERE / "chart.html").read_text()
    payload = json.dumps(data, ensure_ascii=True).replace("<", "\\u003c")
    html = template.replace("/*DATA*/null", payload)
    if args.check:
        check_sources(raw["metadata"])
        if html != (HERE / "results.html").read_text():
            raise ValueError("Chart is stale. Run make report.")
    else:
        (HERE / "results.html").write_text(html)
    for row in data["rows"]:
        print("{clients:2}  {case:4}  {name:10}  {rps:8,.0f} req/s  {p50_ms:.3f} / {p95_ms:.3f} / {p99_ms:.3f} ms".format(**row))
    print(f"{data['count']:,} successful responses, {data['errors']} errors")
