# Additional standard analysis modules

Read only selected headings. Supporting evidence can inform another section without creating its report.

## Overview

Identify purpose, users, problem, scope, capabilities and system characteristics. Use project docs for intent and runtime implementation for capabilities.

## Features

Identify user and admin features via reachable entry points, role gates, flags and handlers. Explain purpose, components, dependencies and evidence. Use implemented, partial, planned, disabled or unknown only when supported. Planned requires an explicit roadmap or equivalent evidence.

## Structure

Explain first-party directory and package responsibilities, important config, entry points and cross-module relationships. Skip generated products and large irrelevant trees.

## Security

Inspect static auth, authorization, sessions, access controls, validation, encryption, secret handling, data handling and trust boundaries. Explicitly state uncertainty about execution, environment controls and exploitability. Report defensive findings and mitigation without exploit instructions or reproduction. See safety rules.

## Testing

Describe frameworks, configuration, test locations, cases, behavior exercised and observable gaps. Distinguish tests defined, tests run with independently available results, and tests whose execution is unknown. Use coverage figures only from measured coverage. Keep static inspection read-only.

## Requirements

Assign stable FR-001 and NFR-001 style IDs to observable needs. Identify documented or implementation-inferred requirements, evidence and status. Avoid treating unstated performance, legal or service goals as requirements.

## Limitations

Distinguish confirmed constraints, unsupported cases and incomplete functionality from potential concerns requiring more evidence. Note boundary and operational impact.

## Risks

Connect evidence to possible impact, severity rationale, uncertainty and mitigation. Consider operations, security, reliability, scaling, maintainability and dependencies where relevant.

## Improve

Prioritize recommendations with expected benefit, complexity, prerequisites, ownership and trade-offs. Derive each from an observed finding and avoid implementing changes.

## Audit

Produce one architectural and technical review with synthesized findings across architecture, dependencies, security, testing, limitations and risks. Include impact and evidence and report gaps in inspection. Do not emit supporting reports unless independently selected.

## Setup

Document actual prerequisites and versions, environment variable names, install/build/run commands found in trusted sources, and environment-specific requirements. Distinguish documented commands from commands previously proven by available records. Do not run them.

## Onboarding

Cover purpose, architecture, stack, setup, important modules, development and test workflows, and a sensible source reading order. Prioritize orientation and paths developers can follow.

## Handover

Cover responsibilities, configuration, deployment, operating tasks, dependencies, maintenance, limitations and questions for owners. Mark operational facts requiring confirmation.

## Glossary

Define project-specific terms, acronyms, technologies and domain concepts from how the project uses them.

## FAQ

Ask and answer meaningful questions about architecture, features, technologies, implementation, data flow and constraints from current evidence.

## Defense

Give academic and technical questions with answers grounded in architecture, documented decisions, methodologies, algorithms, choices, implementation, testing, limitations and improvements. If rationale is undocumented, distinguish an evidence-based trade-off from actual author intent. Do not invent research methods, evaluations or experimental findings.
