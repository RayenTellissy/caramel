# NestJS capability map

Caramel targets the programming model of a typed HTTP service in Blood. This map uses the [NestJS documentation](https://docs.nestjs.com/) and its [source contents](https://github.com/nestjs/docs.nestjs.com/tree/master/content) as the comparison. An example in the notes application represents a pattern you can copy. It does not imply a general adapter or compatibility with a Node package.

## Request lifecycle and application structure

| NestJS area | Caramel implementation | Limit |
| --- | --- | --- |
| Controllers, routes, parameter decorators, DTOs | Blood `@derive(http.Api)` and HTTP method attributes describe the endpoints. [Tasks](../example/main.blood) and [Notes](../service/notes.blood) show path, query, header and body binding. | Blood contracts and generated code. No TypeScript metadata compatibility. |
| Modules, providers, dependency injection, test overrides | Packages organize modules. Services specify dependencies and layers supply implementations. [The service entry point](../service/main.blood) wires storage, cache, controllers, identity, authorization and telemetry. | Compile-time composition. No dynamic module container, lazy module graph or automatic provider discovery. |
| Scopes and execution context | `provide` controls provider lifetime. Every managed request has an explicit context with ID, method, route and authenticated principal at the hooks. | [Nested services](../example/modules_tests.blood) can bind per-request providers explicitly. There is no automatic request graph or asynchronous context inside controllers. |
| Middleware, guards, pipes, interceptors, exception filters | [Managed](../caramel/runtime.blood), [Roles](../caramel/access.blood), typed decoding, `require`, before/after/observe hooks and [problem normalization](../caramel/lib.blood). | One composed guard and hooks service per managed application. No per-method decorator stack or arbitrary filter registry. |
| Startup and shutdown | Layer initialization and deferred cleanup, migrations before listening, callbacks after I/O batches and on periodic ticks, and signal-driven drain. | No distributed coordination or orchestration controller. |
| Testing | Generated typed client, in-process HTTP requests, replaceable services, real SQLite and [release socket tests](../service/smoke.py). | No Jest integration, schematics, testing module builder or automatic mocks. |

## Application features

| Area | Available here | Remaining work |
| --- | --- | --- |
| Configuration, serialization, validation | Startup checks for environment values. Derived JSON models, strict create DTO, size limits, bounded numeric values and field errors. | Generic environment schemas, secret refresh, class transformation groups, localization. |
| Database and caching | [Repository](../service/storage.blood) with bound SQL, migrations and transactions. [Local cache](../service/cache.blood) for immutable notes with TTL and capacity. | ORM adapters, tested PostgreSQL deployment, distributed cache coherence and tenant-aware keys. |
| Events, queues, scheduling, CQRS | Notes enqueue creation events transactionally. The server publishes batches after commits and checks for pending work every second. Both paths share a time budget. A failed batch rolls back and can be retried. | General job processing, cron and time zones, event buses, distributed leases, backoff, dead letters, sagas and command buses. |
| Streaming and files | Bounded SSE replay with Last-Event-ID. Mounted controllers exercise binary uploads, forms and cookies. | Long-lived streaming, file storage adapters, upload policies, WebSocket gateways and subscriptions. |
| Auth and access control | Replaceable identity verifier, local bearer credentials, explicit method/path/role grants and default denial. | Production identity integration, OIDC, JWT validation and rotation, sessions, revocation, per-resource and tenant policies. |
| HTTP security | Opt-in CORS, credential and media-type ambiguity checks, generic 5xx bodies, managed security headers and a per-process token bucket. | Trusted proxy policy, per-client or distributed quotas, CSRF protection for cookie auth, security review of application and runtime. |
| Health, telemetry, resilience | Liveness, storage readiness, protected Prometheus counters, example structured request events, bounded listener and graceful shutdown. | Distributed tracing, latency histograms, alerting, admission control per dependency, demonstrated recovery and sustained overload tests. |
| Documentation, versioning, API clients | [OpenAPI 3.1](../caramel/openapi.blood), bearer scheme, URI prefixes and generated Blood clients. | Swagger UI, complete custom schema and error details, header or media-type versioning, contract compatibility checks. |

## Development tools

The [Blood CLI](../cli/main.blood) generates two starter workspaces. Both example executables can export OpenAPI without starting a server. The [CI workflow](../.github/workflows/verify.yml) checks release builds, local integration behavior and benchmark contracts on macOS and Linux. It does not publish artifacts or use timing thresholds.

## Other NestJS ecosystems

There is no Caramel implementation yet for [GraphQL](https://docs.nestjs.com/graphql/quick-start), [WebSocket gateways](https://docs.nestjs.com/websockets/gateways), [message transports](https://docs.nestjs.com/microservices/basics) such as Kafka, NATS, RabbitMQ, MQTT, Redis and gRPC, or hybrid application lifecycle. Other gaps include server-rendered MVC, static assets, mail, outbound HTTP integrations, platform adapters, per-resource generators, plugins, devtools and deployment tooling. Availability of a lower-level Blood package does not establish a Caramel integration.

## Before deployment

Treat this release as an experimental local framework. [Blood's security policy](https://github.com/anomalyco/blood/blob/v0.0.20/.github/SECURITY.md) documents ownership-checker gaps and warns against production use of its cryptography and TLS. A faster response time does not address these risks.

1. Establish a supported runtime and dependency update policy, and review memory safety and untrusted input handling. Have the identity and transport design independently reviewed. A reverse proxy alone cannot address runtime safety.
2. Integrate the target identity provider. Define and test revocation, tenant boundaries, object-level access, audit retention and log redaction. Restrict probes and operational endpoints at the network boundary.
3. Exercise upgrades, migration failure, backup and restore, restart during writes, and recovery from disk exhaustion using representative data. Pick a storage topology that matches the required availability and consistency.
4. Set service objectives for the actual workload. Test tail latency, memory, slow consumers, dependency outages and rolling deployments. Monitor error budget, throttling and the oldest pending event. Define alert ownership and rollback procedures.
