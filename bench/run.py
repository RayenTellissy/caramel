"""Sequential, rotating loopback benchmarks. Run from the workspace root."""
import argparse
import contextlib
import datetime
import hashlib
import http.client
import json
import os
import pathlib
import platform
import re
import selectors
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
os.chdir(ROOT)
PRIMARY = ("Caramel", "NestJS", "Go", "Rust")
STANDARD = [(n, w) for n in (1, 32) for w in ("get", "post", "cart")]
EXTENDED = [(n, "mixed") for n in (1, 8, 32, 128)] + [(n, "catalog") for n in (1, 32)]
RUST = "bench/rust/target/release/bench-rust"
servers = {
    "Caramel": (["bin/bench-caramel"], {"CARAMEL_MANAGED": "0"}),
    "Managed": (["bin/bench-caramel"], {"CARAMEL_MANAGED": "1"}),
    "NestJS": (["node", "bench/nest/dist/main.js"], {"NODE_ENV": "production"}),
    "Go": (["bin/bench-go"], {}),
    "Rust": ([RUST], {}),
    "Rust (1T)": ([RUST, "--single-thread"], {}),
    "Go (1 P)": (["bin/bench-go"], {"GOMAXPROCS": "1"}),
}


@contextlib.contextmanager
def serve(name):
    command, extra = servers[name]
    env = {**os.environ, "PORT": "0"}
    env.pop("GOMAXPROCS", None)
    env.pop("TOKIO_WORKER_THREADS", None)
    with subprocess.Popen(command, env={**env, **extra}, stderr=subprocess.PIPE, text=True) as proc:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stderr, selectors.EVENT_READ)
                if not selector.select(15):
                    raise TimeoutError(f"{name} startup")
            message = proc.stderr.readline()
            match = re.fullmatch(r"Listening on http://127\.0\.0\.1:(\d+)\s*", message)
            if not match:
                raise RuntimeError(f"{name} startup failed {message}")
            yield int(match[1]), proc.pid
            if proc.poll() is not None:
                raise RuntimeError(f"{name} exited prematurely")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def verify(name, port):
    cart = {"items": [{"quantity": 2, "unit_price": 17}, {"quantity": 3, "unit_price": 4}]}
    invalid = {"items": [*cart["items"], {"quantity": 1, "unit_price": 1_000_001}]}
    for url, body, status, expected in [
        ("/v1/items/42?active=true", None, 200, {"id": 42, "active": True}),
        ("/v1/items/17?active=false", None, 200, {"id": 17, "active": False}),
        ("/v1/catalog/17", None, 200, [{"id": i, "active": i % 2 == 0} for i in range(17, 10017)]),
        ("/v1/catalog/1000001", None, 422, None),
        ("/v1/items/x?active=true", None, 404, None),
        ("/v1/items/42?active=nope", None, 400, None),
        ("/v1/quotes", '{"quantity":3,"unit_price":125}', 200, {"total": 375}),
        ("/v1/quotes", '{"quantity":4,"unit_price":50}', 200, {"total": 200}),
        ("/v1/quotes", '{"quantity":0,"unit_price":3}', 422, None),
        ("/v1/quotes", '{', 422 if name in ("Caramel", "Managed") else 400, None),
        ("/v1/carts", json.dumps(cart), 200, {"total": 46}),
        ("/v1/carts", '{"items":[]}', 422, None),
        ("/v1/carts", json.dumps(invalid), 422, None),
    ]:
        with contextlib.closing(http.client.HTTPConnection("127.0.0.1", port, timeout=3)) as c:
            c.request("POST" if body else "GET", url, body, {"Content-Type": "application/json"})
            r = c.getresponse()
            raw = r.read()
            if r.status != status or (expected and (json.loads(raw) != expected or r.headers.get_content_type() != "application/json")):
                raise RuntimeError((url, body, r.status, raw[:200]))


def output(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT).strip()


def metadata(args):
    mac = sys.platform == "darwin"
    files = [p for d in ("caramel", "bench/caramel", "bench/driver", "bench/go") for p in pathlib.Path(d).glob("*.*") if p.is_file()]
    files += list(map(pathlib.Path, [
        "Makefile", "workspace.blood", "package.lock", "bench/run.py", "bench/nest/main.ts",
        "bench/nest/package.json", "bench/nest/package-lock.json", "bench/nest/tsconfig.json",
        "bench/rust/src/main.rs", "bench/rust/Cargo.toml", "bench/rust/Cargo.lock",
    ]))
    deps = output("cargo", "tree", "--locked", "--offline", "--prefix", "none", "--depth", "1",
                  "--manifest-path", "bench/rust/Cargo.toml")
    versions = dict(re.findall(r"^(axum|tokio) v(\S+)", deps, re.MULTILINE))
    return dict(started=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                cpu=output("sysctl", "-n", "machdep.cpu.brand_string") if mac else platform.processor(),
                cores=os.cpu_count(), platform=platform.platform(),
                memory_bytes=int(output("sysctl", "-n", "hw.memsize")) if mac else None,
                blood=output(os.environ.get("BLOOD", "blood"), "--version"),
                rustc=output("rustc", "--version"), axum=versions["axum"], tokio=versions["tokio"],
                node=output("node", "--version"), go=output(os.environ.get("GO", "go"), "version"),
                nest=json.loads(pathlib.Path("bench/nest/node_modules/@nestjs/core/package.json").read_text())["version"],
                express=json.loads(pathlib.Path("bench/nest/node_modules/express/package.json").read_text())["version"],
                rounds=args.rounds, seconds=args.seconds, warmup=args.warmup, clients=[1, 8, 32, 128],
                revision=output("git", "rev-parse", "HEAD") if pathlib.Path(".git").exists() else None,
                sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)})


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--warmup", type=float, default=1)
    parser.add_argument("--seconds", type=float, default=2)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--output", type=pathlib.Path, default=pathlib.Path("bench/results.json"))
    args = parser.parse_args()
    if min(args.rounds, args.seconds, args.warmup) <= 0:
        parser.error("rounds, seconds and warmup must be positive")
    names = list(servers)
    for name in names:
        with serve(name) as (port, _):
            verify(name, port)
            print(name, "passed contract checks", flush=True)
    if args.verify:
        return
    report = {"metadata": metadata(args), "trials": []}
    tmp = args.output.with_suffix(".partial")
    for trial in range(args.rounds):
        order = (trial * 3) % len(names)
        for name in names[order:] + names[:order]:
            cases = STANDARD + EXTENDED if name in PRIMARY else STANDARD
            with serve(name) as (port, _):
                for clients, case in (reversed(cases) if trial % 2 else cases):
                    stats = json.loads(output("bin/bench-load", "-port", str(port),
                                              "-clients", str(clients), "-case", case,
                                              "-warmup", f"{args.warmup}s", "-duration", f"{args.seconds}s"))
                    if stats["new_connections"]:
                        raise RuntimeError(f"{name} reconnected during measurement")
                    report["trials"].append(dict(round=trial + 1, server=name, clients=clients, case=case, **stats))
                    print(f"{trial+1} {name:10} {clients:2} {case:4} {stats['rps']:8,.0f} req/s p99 {stats['p99_ms']:.3f} ms", flush=True)
                    tmp.write_text(json.dumps(report, indent=2) + "\n")
    tmp.replace(args.output)


if __name__ == "__main__":
    run()
