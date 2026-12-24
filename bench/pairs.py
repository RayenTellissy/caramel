"""Validate the interleaved release comparison and prepare the paired tables."""
import csv
import math
from collections import defaultdict
from statistics import median

from scale import CHANGES


def stats(values):
    return {"low": min(values), "mid": median(values), "high": max(values)}


def checked_rows(path, validate):
    with path.open(newline="") as stream:
        raw = list(csv.DictReader(stream))
    groups = defaultdict(list)
    cases = CHANGES + [("activity", 0, 1)]
    rounds, remainder = divmod(len(raw), 2 * len(cases))
    if rounds < 1 or remainder:
        raise ValueError("Incomplete paired trials")
    for record in raw:
        values = {k: float(v) for k, v in record.items() if k not in ("case", "build") and v}
        case, build = record["case"], record["build"]
        size = values.get("size", 0)
        if (case, size, values["clients"]) not in cases or values["errors"]:
            raise ValueError(f"Unexpected or failed case: {record}")
        if case == "activity":
            if not (values["success"] == 1 and values["polls"] >= 1
                    and 0 < values["post_ms"] <= values["visible_ms"]
                    and 0 <= values["last_empty_ms"] <= values["visible_ms"]
                    and math.isclose(values["offset_ms"], 1000 * (values["round"] - .5) / rounds)):
                raise ValueError(f"Invalid activity timing: {record}")
        elif case == "delete":
            if values["success"] != 128 or values["seconds"] <= 0 or not math.isclose(
                    values["mean_ms"], 1000 * values["seconds"] / values["success"]):
                raise ValueError(f"Incorrect delete count or duration: {record}")
        else:
            validate(values, 2)
        groups[case, size].append((values["round"], build, values))
    order = [(i, b) for i in range(1, rounds + 1)
             for b in (("before", "after") if i % 2 else ("after", "before"))]
    for case, size, _ in cases:
        if [(i, b) for i, b, _ in groups[case, size]] != order:
            raise ValueError(f"Invalid pairing for {case} {size}")
    return rounds, groups


def compare(path, validate):
    rounds, groups = checked_rows(path, validate)
    rows = []
    total = 0

    def add(case, size, title, metric="rps"):
        nonlocal total
        group = groups[case, size]
        row = dict(case=case, size=size, title=title, metric=metric)
        by_build = {}
        for build in ("before", "after"):
            trials = [values for _, name, values in group if name == build]
            by_build[build] = [r[metric] for r in trials]
            row[build] = stats(by_build[build])
            if metric == "rps":
                total += sum(int(r["success"]) for r in trials)
                for key in ("p50", "p95", "p99", "p999"):
                    row[build][key] = median(r[key + "_ms"] for r in trials)
        first, second = ("after", "before") if metric == "rps" else ("before", "after")
        row["factor"] = row[first]["mid"] / row[second]["mid"]
        row["pairs"] = stats([x / y for x, y in zip(by_build[first], by_build[second])])
        rows.append(row)

    for case, size, clients in CHANGES:
        if case == "auth":
            add(case, size, f"{size:,} credentials")
        elif case == "tasks":
            add(case, size, f"{size:,} tasks")
        elif case == "upload":
            add(case, size, "1 MiB upload" if size == 1048576 else f"{size // 1024} KiB upload")
        elif case == "delete":
            add(case, size, f"Delete from {size:,} tasks", "mean_ms")
        else:
            add(case, size, "Read item" if case == "get" else "10,000-item catalog")
    add("activity", 0, "Create note (POST)", "post_ms")
    add("activity", 0, "POST to first feed entry", "visible_ms")
    activity = [{} for _ in range(rounds)]
    for trial, build, values in groups["activity", 0]:
        activity[int(trial) - 1][build] = values
    data = dict(rows=rows, rounds=rounds, count=total, activity=activity)
    return data, markdown(data)


def markdown(data):
    lines = [
        "# Caramel before and after the December optimizations", "",
        "[Method and reproduction](../README.md#paired-builds) · [Raw pairs](changes.csv) · "
        "[Cross-framework results](../results.md)", "",
        f"**{data['rounds']} paired rounds** comparing `fdb9b77` with `be8d8d5` using identical fixtures. "
        f"The throughput trials verified {data['count']:,} responses with zero errors or measured reconnects. "
        "Delete batches and feed checks are counted separately.", "",
        "Each result is a median with the minimum and maximum in parentheses. Factors above 1× favor the new build. "
        "The factor divides the two medians. The final column shows the range of ratios within individual pairs.", "",
        "[Throughput](#throughput) · [Elapsed time](#elapsed-time) · "
        "[Feed observations](#feed-observations) · [Latency percentiles](#latency-percentiles)", "",
        "## Throughput", "",
        "Read item, credentials and tasks use 32 clients. The catalog and uploads use one client. "
        "Each task query returns two completed tasks regardless of store size.", "",
        "![Authenticated reads and filtered tasks](indexes.png)", "",
        "| Workload | Before req/s | After req/s | Before p99 ms | After p99 ms | Factor | Paired range |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for timed in (False, True):
        if timed:
            lines += ["", "## Elapsed time", "", "![Upload, deletion and activity measurements](operations.png)", "",
                      "The delete metric is the mean time per operation in a batch of 128. "
                      "Feed timing includes the write and the time until a poll sees the correct entry.", "",
                      "| Workload | Before ms | After ms | Factor | Paired range |",
                      "| --- | ---: | ---: | ---: | ---: |"]
        for row in data["rows"]:
            if (row["metric"] != "rps") != timed:
                continue
            fmt = "{mid:.3f} ({low:.3f}–{high:.3f})" if timed else "{mid:,.0f} ({low:,.0f}–{high:,.0f})"
            values = [row["title"], *(fmt.format(**row[k]) for k in ("before", "after"))]
            if not timed:
                values += [f"{row[k]['p99']:.3f}" for k in ("before", "after")]
            values += [f"{row['factor']:.2f}×", "{low:.2f}–{high:.2f}×".format(**row["pairs"])]
            lines.append("| " + " | ".join(values) + " |")
    lines += ["", "## Feed observations", "",
              "The offset is the wait after reading an empty feed. Visibility starts at the beginning of the POST. "
              "The first poll starts immediately after the POST returns. Empty polls trigger a 50 ms wait.", "",
              "| Offset | Before POST ms | After POST ms | Before polls | After polls | Before visible ms | After visible ms |",
              "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for pair in data["activity"]:
        before, after = pair["before"], pair["after"]
        lines.append(f"| {before['offset_ms']:g} ms | {before['post_ms']:.3f} | {after['post_ms']:.3f} | "
                     f"{before['polls']:.0f} | {after['polls']:.0f} | "
                     f"{before['visible_ms']:.3f} | {after['visible_ms']:.3f} |")
    lines += ["", "## Latency percentiles", "",
              "Milliseconds per verified request. Each entry gives the median of the per-run percentiles. "
              "A few slow requests can move p99.9 substantially when a trial has low throughput.", "",
              "| Workload | Build | p50 | p95 | p99 | p99.9 |",
              "| --- | --- | ---: | ---: | ---: | ---: |"]
    for row in data["rows"]:
        if row["metric"] == "rps":
            for build in ("before", "after"):
                lines.append(f"| {row['title']} | {build} | " +
                             "{p50:.3f} | {p95:.3f} | {p99:.3f} | {p999:.3f} |".format(**row[build]))
    return "\n".join(lines) + "\n"
