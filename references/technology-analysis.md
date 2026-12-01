# Technology, dependencies and integrations

## Technologies

Read language files and toolchain declarations, manifests, lockfiles, CI, config and execution paths. Inventory languages, frameworks, libraries, SDKs, runtimes, databases, build and package tools, development and testing tools, AI/ML components, hosting, cloud services and external APIs. Include name, category, verifiable version or constraint, purpose, usage status and implementation location. Distinguish locked, ranged, runtime-required and unknown versions. Mark active use from imports or runtime/build wiring, development-only from lifecycle and use, declared from manifests, and potentially unused only with a stated search boundary. An IDE or external service requires evidence.

## Dependencies

Separate direct, lockfile-resolved transitive and internal dependencies. Check dependency direction, graph edges, concrete coupling and cycles; a package co-occurrence alone is not a cycle. Record coverage boundaries if lockfiles, solver output or internal relationships are unavailable. Avoid claiming a complete inventory from one application in a monorepo.

## Integrations

Track external APIs and services including payment, mapping, authentication, notifications and cloud services. Identify purpose, client or webhook entry point, outbound or inbound direction, configuration keys, payload contract, timeout, retry, fallback and failure handling where visible. A dependency declaration by itself establishes no live integration. Avoid unnecessary private hostnames or values.
