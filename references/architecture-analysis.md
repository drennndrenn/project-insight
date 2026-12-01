# Architecture, deployment and users

## Architecture

Trace actual entry points, composition roots, routing or registration, module boundaries and runtime interactions. Identify major components, responsibilities, layers, services, protocols and external systems. Reconcile runtime deployment units with packages and repository layout. Claim MVC, microservices, MVVM, clean architecture or another pattern only when observable responsibilities and dependencies support it. A context diagram shows actors, the system boundary and external systems. An architecture diagram explains internal responsibilities and the links between runtime components.

For a component-level analysis, draw its boundary explicitly. Connected clients, services and dependencies can appear as contextual nodes. Check client calls against backend entry points when available. Cite protocol and interaction evidence instead of repeating both components' internals or adding a combined report.

## Deployment

Read build scripts, CI/CD triggers and stages, descriptors, IaC, containers, reverse proxy configuration, ports and runtime environment accessors. Trace the artifact from build to the declared runtime and note required infrastructure. Differentiate configured deployment targets, evidence of readiness and independently confirmed running systems. Static configuration alone establishes its declarations. A diagram should label build, delivery, runtime, ingress, network and persistence boundaries only where observed.

## Users

Trace role definitions and assignment, permission policy, server-side gates and data scoping, then UI visibility. An access-control matrix identifies role, resource, action, scope and evidence. Distinguish an authenticated actor without an explicit role from a supported role. Model observed user interactions in the diagram and identify directional or read/write access where justified.
