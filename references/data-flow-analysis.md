# Data flow, workflows and algorithms

## Data

Begin at real ingress, such as a route, file, task, user action or event. Follow concrete payloads and entities through validation, transformations, business logic, temporary and persistent storage, remote exchange, retries or synchronization, and observed outputs and failures. Label exchanges with data or events, and annotate durable, queued or in-memory handling when evidence supports it.

Record the payload crossing each component boundary and the source evidence at the sender and receiver. Trace data collection, requests, response handling and synchronization on the frontend. Trace validation, authorization, business logic, persistence and response generation on the backend. Connected components supply context for each report.

- Level 0 shows the system as one process with external entities and major exchanges.
- Level 1 opens that process into major internal processes, stores and exchanges. Preserve its boundary inputs and outputs.
- Level 2 opens one Level 1 process identified by focus. Name the parent process and match its inputs and outputs. If the focus is ambiguous or inaccessible, describe the available evidence and withhold the detailed diagram. Use a small parent-to-child mapping in the report or diagram legend if the parent is not emitted.

## Workflow

Trace the business or operating process from initiation to completion, with actors, decisions, state transitions, success, retry, rejection and failure. Keep control flow distinct from DFD data exchange. Identify the actual owners of state mutations and the conditions for completion.

## Algorithms

Trace concrete algorithms, mathematical operations, decision rules and processing steps through their call sites. For inference pipelines inspect model loaders and configuration, artifact formats, preprocessing, shapes or schemas, thresholds, inference and postprocessing. Distinguish locally run inference, a remote model API and declared but unused assets. Report training, metrics and performance only with accessible evidence.
