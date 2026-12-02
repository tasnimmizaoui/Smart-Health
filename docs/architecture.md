# Architecture decisions - SmartHealth 2026

## ADR-001 - Start with a modular monolith

**Decision:** one deployable application, separated into Consultation, Patient Record, IoT Ingestion, AI Assistance, Notification and Audit modules. Enforce dependencies through module interfaces; do not share internal tables directly.

**Reason:** the product scope and traffic profile are not yet measured. A modular monolith is easier to develop and operate initially while preserving extraction seams.

**Evolution:** extract medical-image analysis first because it has a distinct, bursty and potentially GPU-heavy workload.

## ADR-002 - Separate write and read models (production target)

**Target decision:** PostgreSQL is the transactional source of truth. Commands write normalized aggregates; queries read denormalized projections. A durable event broker is used for cross-module asynchronous work.

**Target reliability:** the production application uses a transactional outbox so a committed database change and its event cannot diverge. Consumers are idempotent and failed messages are retried before dead-lettering.

## ADR-003 - Region-aware Zero-Trust controls

**Decision:** identity, consent, clinical relationship, purpose and tenant/region are checked for every sensitive access. Data is encrypted in transit and at rest, and stored in an approved region.

**Caveat:** legal obligations (including GDPR, NIS2 and HDS) depend on the actual entity, location, hosting role and processing; this design is not a compliance certification.

## Prototype boundary and implemented flow

The Python project is an executable example of the consultation domain/application boundary, not the production target in the diagrams. It implements an in-memory repository, an in-memory publisher with a synchronous consumer, and a distinct history projection updated from consultation events. The projection deduplicates event identifiers for the lifetime of the process.

There is no PostgreSQL adapter, durable broker, retry policy, dead-letter queue, or Transactional Outbox in the demonstrator. The in-memory publisher records an event after the write-side operation and immediately passes it to subscribers; this does not provide atomic persistence or crash recovery. A persistent implementation should store the aggregate change and an Outbox record in the same database transaction, then publish records asynchronously. Consumers should persist deduplication state with their projection updates.

The PNG diagrams in this folder are architecture-target diagrams. Their REST/API gateway, PostgreSQL, Outbox, event bus, identity platform, IoT ingestion, notification, RAG/MCP, image-analysis, and observability blocks are not claims about code present in this repository.

## Other target decisions not implemented in the demo

- Start with a modular monolith; extract medical-image analysis as an independent component when its bursty, GPU-heavy workload warrants separate scaling.
- Use REST for broad client interoperability and gRPC where internal typed contracts and low-latency service calls justify it. Use asynchronous messaging for decoupled, deferred work; neither protocol replaces the other in every flow.
- Apply Zero-Trust checks to identity, consent, care relationship, purpose, tenant and region. This repository has no authentication or authorization adapter.
- Add observability with correlated traces, metrics and logs. Track FinOps costs and Green IT resource use as production concerns; neither is instrumented here.
- Treat RAG/MCP as a constrained target design over approved sources and allowlisted tools, with practitioner validation. No AI, RAG or MCP runtime is included.

These are architectural directions for the academic report, not implemented features of the consultation demonstrator.
