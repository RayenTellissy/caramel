"""Release-only tests over real sockets and a private, temporary file database."""
import concurrent.futures
import contextlib
import http.client
import json
import os
import pathlib
import re
import secrets
import selectors
import sqlite3
import subprocess
import tempfile
import time

BINARY = pathlib.Path(__file__).resolve().parents[1] / "bin/service"
ADMIN, READER = secrets.token_hex(32), secrets.token_hex(32)
TITLE = "private entry " + secrets.token_hex(12)
PAYLOAD = {"title": TITLE, "reference": "first-1"}


@contextlib.contextmanager
def start(path):
    env = dict(os.environ, PORT="0", CARAMEL_DB=str(path), CARAMEL_ADMIN_TOKEN=ADMIN, CARAMEL_READER_TOKEN=READER)
    with subprocess.Popen([BINARY], stderr=subprocess.PIPE, text=True, env=env) as server:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(server.stderr, selectors.EVENT_READ)
                if not selector.select(10):
                    raise TimeoutError("service startup")
            message = server.stderr.readline()
            match = re.fullmatch(r"Listening on http://127\.0\.0\.1:(\d+)\s*", message)
            if not match:
                raise RuntimeError(message + (server.stderr.read() if server.poll() is not None else ""))
            yield int(match[1])
        finally:
            server.terminate()
            try:
                _, logs = server.communicate(timeout=8)
            except subprocess.TimeoutExpired:
                server.kill()
                raise
        assert server.returncode == 0, (server.returncode, logs)
        assert ADMIN not in logs and READER not in logs and TITLE not in logs and "privateQuery" not in logs
        records = [json.loads(s) for s in logs.splitlines()]
        assert records and all("duration_ns" in row and "request_id" in row["context"] for row in records)
        assert len({r["context"]["request_id"] for r in records}) == len(records)


def request(port, path, status=200, token=ADMIN, payload=None, method=None, extra=None):
    with contextlib.closing(http.client.HTTPConnection("127.0.0.1", port, timeout=4)) as c:
        headers = {"Content-Type": "application/json", **(extra or {})}
        if token:
            headers["Authorization"] = "Bearer " + token
        body = json.dumps(payload) if payload else None
        c.request(method or ("POST" if body else "GET"), path, body, headers)
        r = c.getresponse()
        data = r.read()
        assert r.status == status, (path, status, r.status, data[:256])
        assert r.getheader("X-Request-ID")
        assert r.getheader("Cache-Control") == "no-store"
        if path.startswith("/v1/") and status < 400:
            assert r.getheader("X-API-Version") == "1"
        return json.loads(data) if data and r.headers.get_content_type() == "application/json" else data


def main():
    with tempfile.TemporaryDirectory() as temp:
        path = pathlib.Path(temp) / "notes.db"
        env = dict(os.environ, PORT="0", CARAMEL_DB=str(path), CARAMEL_ADMIN_TOKEN="")
        refused = subprocess.run([BINARY], env=env, capture_output=True, timeout=5)
        assert refused.returncode != 0 and not path.exists()
        with start(path) as port:
            assert request(port, "/readyz", token=None)["ready"]
            request(port, "/v1/notes", 401, token=None)
            request(port, "/v1/notes", 403, token=READER, payload=PAYLOAD)
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda _: request(port, "/v1/notes", 201, payload=PAYLOAD), range(12)))
            assert all(row == dict(PAYLOAD, id=1) for row in results)
            assert request(port, "/v1/activity") == [{"note_id": 1, "action": "created"}]
            request(port, "/v1/notes", 409, payload=dict(PAYLOAD, title="changed"))
            request(port, "/metrics", 403, token=READER)
            assert b"caramel_requests_total " in request(port, "/metrics")
            assert request(port, "/openapi.json")["security"] == [{"bearerAuth": []}]
        # Reproduce a shutdown between the note commit and the delivery turn.
        with contextlib.closing(sqlite3.connect(path)) as db, db:
            db.execute("DELETE FROM activity WHERE note_id = 1")
            db.execute("INSERT INTO pending(note_id) VALUES(1)")
        with start(path) as port:
            assert request(port, "/v1/notes/1", token=READER)["title"] == TITLE
            assert not request(port, "/v1/notes/1", token=READER, method="HEAD")
            assert len(request(port, "/v1/notes?privateQuery=secret", token=READER)) == 1
            deadline = time.monotonic() + 5
            while not (events := request(port, "/v1/activity")):
                if time.monotonic() > deadline:
                    raise TimeoutError("activity delivery")
                time.sleep(0.15)
            assert events == [{"note_id": 1, "action": "created"}]
            assert b"created" in request(port, "/v1/events")
            assert request(port, "/v1/events", extra={"Last-Event-ID": "1"}) == b""
    print("Release smoke passed with concurrent retries, restart, activity delivery and log checks")


if __name__ == "__main__":
    main()
