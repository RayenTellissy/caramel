<h1 align="center"><img src="docs/brand/banner.png" alt="Caramel — Typed HTTP APIs for Blood" width="100%"></h1>

<p align="center">
  <a href="#start-a-project">Quickstart</a> ·
  <a href="#http-benchmarks">Benchmarks</a> ·
  <a href="docs/coverage.md">Features</a> ·
  <a href="docs/brand/README.md">Brand assets</a>
</p>

Caramel is an experimental HTTP API framework for [Blood 0.0.20](https://github.com/anomalyco/blood/tree/v0.0.20). Define a service once. Blood generates the router, URL builders and typed client. Caramel adds model schemas, a live OpenAPI 3.1 document, request validation, JSON problem responses and optional CORS.

## HTTP benchmarks

[All framework results](bench/results.md) · [Before and after](bench/scale/changes.md) · [Method and reproduction](bench/README.md) · [Interactive chart](bench/results.html)

**Caramel served 195,900 mixed requests per second at 32 clients** on a 10-core Apple M5. It led the mix at 1, 8, 32 and 128 clients. Rust with Axum led the 32-client test that returns 10,000 JSON rows per request.

[![Mixed traffic throughput and p99 latency for Caramel, NestJS with Express, Go net/http and Rust with Axum](bench/mixed.png)](bench/results.md#mixed-traffic)

### What changed in Caramel

Compared with the December 23 build, Caramel served **290× as many authenticated reads** with 50,000 static credentials and **104× as many filtered reads** when two of a million tasks matched. Ordinary item reads showed no clear change.

[![Caramel before and after indexing, by credential and task count](bench/scale/indexes.png)](bench/scale/changes.md)

<details>
<summary>Individual routes, tail latency, large JSON, uploads, deletes and activity delivery</summary>

[![Reads, quotes and carts at 32 clients](bench/results.png)](bench/results.md#individual-routes)

[![Mixed workload latency percentiles at 32 and 128 clients](bench/latency.png)](bench/results.md#tail-latency)

[![10,000-row catalogs at one and 32 clients](bench/catalog.png)](bench/results.md#10000-item-catalog)

[![Caramel changes to uploads, task deletes and note activity](bench/scale/operations.png)](bench/scale/changes.md#elapsed-time)

</details>

These are five-run medians from one server process at a time on HTTP/1.1 loopback. The framework comparison excludes databases, TLS, authentication and external networks. The paired Caramel tests separately exercise local credentials, task storage and the SQLite notes service.

Run `make bench-verify` to check the contracts or `make bench` to repeat the cross-framework comparison.

## Choose an API

Use `caramel.App` for the HTTP core or `caramel.Managed` to add guards, request hooks, operational endpoints, request IDs, security headers and a process-wide rate limiter. The [NestJS capability map](docs/coverage.md) distinguishes framework features, application examples and remaining work. [Blood's security policy](https://github.com/anomalyco/blood/blob/v0.0.20/.github/SECURITY.md) describes pre-alpha runtime risks and warns against using its cryptography and TLS in production. Keep these examples on loopback with disposable data and credentials.

## Start a project

Use [Blood 0.0.20](https://github.com/anomalyco/blood/tree/v0.0.20#get-started) on PATH. This workspace also detects the locally installed compiler. From the Caramel source directory, build the CLI and choose a new project location.

```sh
make cli
./bin/caramel new ../my-api
./bin/caramel new ../my-notes --persistent
```

The [Blood CLI](cli/main.blood) creates a standalone workspace from the corresponding example, its tests and the Caramel sources. It requires a new destination under an existing directory and refuses to overwrite a project. The copied library is a snapshot. Apply future Caramel updates to it explicitly.

## Run the task API

```sh
make run
```

The workspace pins the version and the lockfile pins the dependencies. You can also use `blood run example.main` directly.

The example binds to `127.0.0.1:8080`. Use `PORT=9000 make run` to change the port or `PORT=0 make run` to pick a free port. Ctrl-C drains the server. The task list lives in memory and resets on restart.

In another terminal, try a create, update and filtered read on a new server.

```sh
base=http://127.0.0.1:8080
curl -i "$base/v1/tasks" -H 'Content-Type: application/json' -d '{"title":"Buy coffee"}'
curl -i -X PATCH "$base/v1/tasks/1" -H 'Content-Type: application/json' -d '{"done":true}'
curl "$base/v1/tasks?done=true"
curl "$base/openapi.json"
```

The create response includes a `Location` header. Use that path to read or delete the task with `GET` or `DELETE`. A blank title or a title longer than 200 UTF-8 bytes after trimming returns 422.

Both filters preserve creation order. The store indexes open and completed IDs in groups of 64. When few tasks match, the handler reads just those tasks. For larger results it walks the ordered collection once. Listing every task still takes time and memory proportional to the size of the list.

## Run the persistent API

[The notes service](service/main.blood) uses SQLite, a local read cache, role-based access and structured logs. It creates a database on first use and applies migrations before listening. The following commands generate disposable local credentials and keep the data in a new directory.

```sh
export CARAMEL_ADMIN_TOKEN="$(openssl rand -hex 32)"
export CARAMEL_READER_TOKEN="$(openssl rand -hex 32)"
export CARAMEL_DB="$(mktemp -d)/notes.db"
make build
./bin/service &
pid=$!
```

Once the listening message appears, try these calls in the same shell.

```sh
base=http://127.0.0.1:8080
admin="Authorization: Bearer $CARAMEL_ADMIN_TOKEN"
reader="Authorization: Bearer $CARAMEL_READER_TOKEN"
curl "$base/readyz"
curl -i "$base/v1/notes" -H "$admin" -H 'Content-Type: application/json' \
  -d '{"reference":"meeting-1","title":"Plan the next release"}'
curl "$base/v1/notes?after=0&limit=20" -H "$reader"
curl "$base/v1/notes/1" -H "$reader"
curl "$base/v1/activity" -H "$admin"
curl "$base/v1/events" -H "$admin" -H 'Last-Event-ID: 0'
curl "$base/metrics" -H "$admin"
curl "$base/openapi.json" -H "$admin"
kill -TERM "$pid"
wait "$pid"
```

The admin token is required. The optional reader token must differ. Each token accepts 32–128 ASCII letters, digits or `-._~`. The service defaults to `caramel.db` and port 8080. Replace `StaticTokens` with an implementation of `caramel.Identity` when integrating an identity provider. The included credential provider is for local development.

- The reader can list and fetch notes. The admin can also create notes, inspect the activity feed, and access metrics and documentation. GET and HEAD share explicit `Rule.read` grants. A standalone `Rule` matches the exact method by default.
- Retry a create with the same reference and trimmed title to get the same note. Changing the title under an existing reference returns 409. References are unique across the sample's single shared collection. Notes are immutable, so the 512-entry, 30-second local cache only stores successful single-record lookups.
- Writes and pending events commit together. After a batch of HTTP requests creates notes, the server can publish their events before waiting for more I/O. A one-second timer also checks for pending work after a restart or failure. Deliveries share a 20 ms budget per second, checked between transactions of up to 1,024 entries. A busy server can defer work to the next tick.
- Both activity routes return up to 100 published entries. The SSE response ends after the current batch. Send the last received ID to resume. Heavy jobs would block the HTTP reactor and belong in a separate worker.
- `/livez` and `/readyz` are public and skip the limiter. Readiness checks database access. The default limiter allows 100 requests per second with a burst of 200 per process. Limiting applies to preflights too. Metrics count completed requests, including probes, through the previous request.
- Managed requests go through admission, optional CORS preflight, route checks, guard, before hook, validation/handler, success hook, problem formatting and observation. The notes service logs the route template, request ID, status, duration and principal metadata. Request bodies, raw URLs and headers are excluded. Request IDs are process-local.
- Custom routers must reserve `LIVE_ROUTE_ID`, `READY_ROUTE_ID` and `METRICS_ROUTE_ID` when using Managed. Setting `bearer_auth: true` only describes authentication in OpenAPI. The guard enforces it.

## Write a service

The [example package](example/package.blood) depends on the [Caramel library](caramel/) and Blood's HTTP package. To try a smaller API, use the following as the example program in a separate package with the same dependencies.

```blood
namespace example

@derive(std.Json)
pub struct Greeting { pub message: str }

@derive(http.Api, caramel.Models)
pub service Greetings {
    @http.get(path: "/hello/{name}", summary: "Greet someone")
    fn hello(name: str) -> Greeting fails { http.Answered }
}

pub layer Live: Greetings {
    fn hello(name: str) -> Greeting fails { http.Answered } {
        caramel.require(!name.trim().is_empty(), "name", "Enter a name.")?
        Greeting { message: "Hello, $name!" }
    }
}

pub fn main() fails { std.sys.IoError, http.RouteConflict } {
    let cfg = caramel.Config { api: Greetings.contract(), models: Greetings.models() }
    provide { std.sys.Host, Live, Greetings.App, caramel.App(move cfg) } {
        caramel.serve()?
    }
}
```

Keep the service's generated `.App` and `.contract()` together. The outer `caramel.App` reads that contract to enforce the correct media type for each method and path. The [full example](example/main.blood) shows JSON input, query parameters, typed failures, a shared store and response headers.

The [mounted controller test](example/modules_tests.blood) shows how to inject a provider for one request, delegate to a child API, parse cookies and forms, and accept a bounded binary upload. Supply mounted model descriptions explicitly.

## Behavior and limits

- JSON body parameters require `Content-Type: application/json`. Case and parameters such as `charset=utf-8` are accepted. Missing types, `text/plain` and custom `+json` types return 415. Forms and raw bodies bypass this JSON policy.
- Invalid JSON bodies and failed `caramel.require` checks return 422. Application errors use `application/problem+json`. Caramel preserves existing 4xx problem details and replaces 5xx bodies with a generic description. Response headers such as `Allow` and `Retry-After` survive.
- Blood handles malformed HTTP and request size limits before Caramel runs. Those responses can be plain text and skip CORS. The example caps JSON bodies at 4 KiB.
- CORS is off by default. To allow one browser origin, set `cors: .Some(http.CorsConfig { allow_origins: ["http://localhost:5173"], allow_headers: "Content-Type" })` in the config.
- The app generates `GET /openapi.json` once at startup. Set `docs: false` to disable it. Hand-written routers should leave `caramel.DOCS_ROUTE_ID` available when docs are enabled. Call `caramel.openapi(cfg)` to export the document without starting a server.
- `caramel.Models` follows structs, fieldless enums, vectors, options and string-keyed maps. It assumes default field and variant names. Custom JSON encodings, tagged variants and nested service mounts may need explicit `caramel.Model` entries. Review the document before publishing it.

## Verify

```sh
make verify
```

This checks and lints the workspace, runs Blood tests, builds both applications in release mode and runs a [real socket test](service/smoke.py) against a temporary database. The test checks startup refusal, concurrent retries, authentication, logs, restart, activity delivery and graceful shutdown. The [CLI checks](cli/smoke.py) generate and check both starter projects and export both schemas without starting a server. Use `make test` for in-process tests alone. The [CI workflow](.github/workflows/verify.yml) runs verification and benchmark contract checks on macOS and Linux.

To export a schema after building, run `./bin/tasks --openapi` or `./bin/service --openapi`. Neither command opens the database or requires credentials.
