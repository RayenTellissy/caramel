"""Paired release trials for authenticated reads, selective lists, uploads and activity."""
import argparse
import contextlib
import csv
import hashlib
import http.client
import json
from pathlib import Path
import secrets
import socket
import sys
import tempfile
import time
import zlib

from run import output, serve, servers, verify

STANDARD = ("get", "post", "cart")
SIZES = [
    ("auth", 2, 32), ("auth", 1_000, 32), ("auth", 10_000, 32), ("auth", 50_000, 32),
    ("tasks", 1_000, 32), ("tasks", 100_000, 32), ("tasks", 1_000_000, 32),
    ("upload", 4_096, 1), ("upload", 65_536, 1), ("upload", 1_048_576, 1),
]
CASES = [(prefix + name, 0, clients) for prefix in ("", "managed-")
         for clients in (1, 32) for name in STANDARD] + SIZES
CHANGES = [("get", 0, 32), ("catalog", 0, 1)] + SIZES + [("delete", 1_000, 1), ("delete", 100_000, 1)]
COLUMNS = ("round", "build", "case", "size", "clients", "success", "errors", "warmup_errors",
           "new_connections", "seconds", "rps", "mean_ms", "p50_ms", "p95_ms", "p99_ms", "p999_ms",
           "offset_ms", "post_ms", "last_empty_ms", "visible_ms", "polls")


def connection(port):
    return contextlib.closing(http.client.HTTPConnection("127.0.0.1", port, timeout=5))


def request(client, method, path, status, body=None, token=None, media="application/json"):
    headers = {"Content-Type": media}
    if token:
        headers["Authorization"] = "Bearer " + token
    client.request(method, path, body, headers)
    response = client.getresponse()
    data = response.read()
    if response.status != status:
        raise RuntimeError((method, path, response.status, data[:256]))
    if response.headers.get_content_type() == "application/json":
        return json.loads(data)
    return data


def verify_auth(port, count):
    with connection(port) as c:
        path = "/v1/items/17?active=false"
        for i in (0, count // 2, count - 1):
            token = hashlib.sha256(str(i).encode()).hexdigest()
            if request(c, "GET", path, 200, token=token) != {"id": 17, "active": False}:
                raise RuntimeError("Incorrect authenticated item")
        unknown = hashlib.sha256(str(count).encode()).hexdigest()
        request(c, "GET", path, 401, token=unknown)
        request(c, "GET", path, 401)
        request(c, "POST", "/upload", 403, b"secret", token)


def verify_upload(port):
    data = bytes(range(256)) * 4096
    with connection(port) as c:
        # An iterable with no declared length uses chunked transfer encoding.
        for body in (data, iter([data[:11], data[11:9000], data[9000:]])):
            result = request(c, "POST", "/upload", 200, body, media="application/octet-stream")
            if result != {"size": len(data), "crc": zlib.crc32(data)}:
                raise RuntimeError("Corrupt upload")
        c.request("POST", "/upload", headers={"Content-Length": "1048577"})
        with c.getresponse() as r:
            if r.status != 413 or not r.will_close:
                raise RuntimeError("Oversized upload accepted")


def check_wire(stream, status, expected, head=False):
    line = stream.readline()
    if line != b"HTTP/1.1 " + status + b"\r\n":
        raise RuntimeError(("Unexpected status", line[:128]))
    size = None
    while (line := stream.readline()) != b"\r\n":
        if not line:
            raise EOFError("Incomplete task response")
        if line.lower().startswith(b"content-length:"):
            size = int(line.split(b":")[1])
    if size != len(expected) or (not head and stream.read(size) != expected):
        raise RuntimeError(("Incorrect response", size, expected[:128]))


def seed_tasks(port, count):
    # Pipeline only setup. Check every ID and representation before timing reads.
    wire = (b'POST /v1/tasks HTTP/1.1\r\nHost: local\r\nContent-Type: application/json\r\n'
            b'Content-Length: 16\r\n\r\n{"title":"task"}')
    with socket.create_connection(("127.0.0.1", port), timeout=10) as sock, sock.makefile("rb") as stream:
        for start in range(0, count, 128):
            batch = min(128, count - start)
            sock.sendall(wire * batch)
            for i in range(start + 1, start + batch + 1):
                expected = b'{"id":%d,"title":"task","done":false}' % i
                check_wire(stream, b"201 Created", expected)
    with connection(port) as c:
        for i in (count, 1):
            updated = request(c, "PATCH", f"/v1/tasks/{i}", 200, '{"done":true}')
            if updated != dict(id=i, title="task", done=True):
                raise RuntimeError(f"Incorrect update for task {i}")


def verify_pipeline(port, count):
    # Leave little room for a multi-megabyte response. Check queued bytes and
    # both neighbors in the pipeline, including the bodyless HEAD response.
    items = [b'{"id":%d,"title":"task","done":%s}' % (i, b"true" if i in (1, count) else b"false")
             for i in range(1, count + 1)]
    full = b"[" + b",".join(items) + b"]"
    get = b"GET /v1/tasks/1 HTTP/1.1\r\nHost: local\r\n\r\n"
    path = b" /v1/tasks HTTP/1.1\r\nHost: local\r\n\r\n"
    with socket.create_connection(("127.0.0.1", port), timeout=10) as sock, sock.makefile("rb") as stream:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 32768)
        sock.sendall(get + b"HEAD" + path + b"GET" + path + get)
        check_wire(stream, b"200 OK", items[0])
        check_wire(stream, b"200 OK", full, head=True)
        check_wire(stream, b"200 OK", full)
        check_wire(stream, b"200 OK", items[0])


def delete_batch(port, count):
    # A time-based run would change the store size differently for each build.
    warm, batch = 8, 128
    with connection(port) as c:
        for i in range(1, warm + batch + 1):
            if i == warm + 1:
                begin = time.perf_counter()
            c.request("DELETE", f"/v1/tasks/{i}")
            with c.getresponse() as r:
                if r.status != 204 or r.read() or r.will_close:
                    raise RuntimeError(f"Incorrect delete for task {i}")
        seconds = time.perf_counter() - begin
        for i in range(warm + 1, warm + batch + 1):
            request(c, "GET", f"/v1/tasks/{i}", 404)
        first = warm + batch + 1
        if request(c, "GET", f"/v1/tasks/{first}", 200) != dict(id=first, title="task", done=False):
            raise RuntimeError("Incorrect task after deletions")
        if request(c, "GET", "/v1/tasks?done=true", 200) != [dict(id=count, title="task", done=True)]:
            raise RuntimeError("Incorrect filter after deletions")
    return dict(case="delete", size=count, clients=1, success=batch, seconds=seconds, errors=0,
                mean_ms=1000 * seconds / batch)


def measure(directory, case, size, clients, args):
    workload = case.removeprefix("managed-")
    if workload in STANDARD or workload == "catalog":
        managed = case != workload
        servers[case] = ([directory / "bench-caramel"], {"CARAMEL_MANAGED": "1" if managed else "0"})
    elif case in ("tasks", "delete"):
        servers[case] = ([directory / "tasks"], {})
    else:
        servers[case] = ([directory / "bench-scale"], {"CARAMEL_CREDENTIALS": str(size if case == "auth" else 0)})
    with serve(case) as (port, _):
        if workload in STANDARD or workload == "catalog":
            verify("Managed" if managed else "Caramel", port)
        elif case == "auth":
            verify_auth(port, size)
        elif case in ("tasks", "delete"):
            seed_tasks(port, size)
            if case == "delete":
                return delete_batch(port, size)
            if args.verify:
                verify_pipeline(port, size)
        else:
            verify_upload(port)
        if args.verify:
            return
        stats = json.loads(output("bin/bench-load", "-port", str(port), "-case", workload, "-size", str(size),
                                  "-clients", str(clients), "-warmup", f"{args.warmup}s",
                                  "-duration", f"{args.seconds}s"))
        if stats["errors"] or stats["warmup_errors"] or stats["success"] < 1 or stats["new_connections"]:
            raise RuntimeError(stats)
        return dict(case=case, size=size, clients=clients, **stats)


def activity(directory, offset):
    token = secrets.token_hex(32)
    with tempfile.TemporaryDirectory() as tmp:
        servers["activity"] = ([directory / "service"], dict(CARAMEL_DB=tmp + "/notes.db",
                               CARAMEL_ADMIN_TOKEN=token, CARAMEL_READER_TOKEN=secrets.token_hex(32)))
        with serve("activity") as (port, _), connection(port) as c:
            if request(c, "GET", "/v1/activity", 200, token=token) != []:
                raise RuntimeError("Expected an empty feed")
            time.sleep(offset)
            start = time.perf_counter()
            note = request(c, "POST", "/v1/notes", 201, '{"reference":"first","title":"ok"}', token)
            posted = time.perf_counter()
            if note != dict(id=1, reference="first", title="ok"):
                raise RuntimeError("Incorrect note")
            polls, empty = 0, start
            while True:
                polls += 1
                before = time.perf_counter()
                feed = request(c, "GET", "/v1/activity", 200, token=token)
                visible = time.perf_counter()
                if feed:
                    break
                empty = before
                if visible - start > 2:
                    raise TimeoutError("Activity did not arrive")
                time.sleep(0.05)
            event = request(c, "GET", "/v1/events", 200, token=token)
            if feed != [dict(note_id=1, action="created")] or b"id: 1" not in event or b"created" not in event:
                raise RuntimeError("Incorrect activity or replay")
            return dict(case="activity", clients=1, success=1, errors=0, polls=polls, offset_ms=offset * 1000,
                        post_ms=(posted - start) * 1000, last_empty_ms=(empty - start) * 1000,
                        visible_ms=(visible - start) * 1000)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, help="directory with the original release binaries")
    parser.add_argument("--changes", action="store_true", help="pair targeted workloads, including catalog and deletes")
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--seconds", type=float, default=2)
    parser.add_argument("--warmup", type=float, default=1)
    parser.add_argument("--verify", action="store_true", help="check the new benchmark server without timing")
    args = parser.parse_args()
    if min(args.rounds, args.seconds, args.warmup) <= 0:
        parser.error("timing settings must be positive")
    if args.verify:
        measure(Path("bin"), "auth", 1000, 1, args)
        measure(Path("bin"), "upload", 65536, 1, args)
        measure(Path("bin"), "tasks", 50000, 1, args)
        measure(Path("bin"), "delete", 1000, 1, args)
        print("Authenticated reads, uploads, pipelined task responses and deletes passed contract checks")
        return
    builds = [("after", Path("bin"))]
    if args.baseline:
        builds.insert(0, ("before", args.baseline))
    writer = csv.DictWriter(sys.stdout, COLUMNS, lineterminator="\n")
    writer.writeheader()
    cases = CHANGES if args.changes else CASES
    for trial in range(args.rounds):
        order = builds[::-1] if args.changes and trial % 2 else builds
        for case, size, clients in (reversed(cases) if trial % 2 else cases):
            for name, directory in order:
                row = measure(directory, case, size, clients, args)
                writer.writerow(dict(round=trial + 1, build=name, **row))
                sys.stdout.flush()
        # Spread independent writes across the original one-second delivery interval.
        for name, directory in order:
            row = activity(directory, (trial + 0.5) / args.rounds)
            writer.writerow(dict(round=trial + 1, build=name, **row))
            sys.stdout.flush()


if __name__ == "__main__":
    main()
