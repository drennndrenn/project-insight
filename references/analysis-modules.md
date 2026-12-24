# Additional standard analysis modules

Read only selected headings. Supporting evidence can inform another section without creating its report.

## Overview

Identify purpose, users, problem, scope, capabilities and system characteristics. Use project docs for intent and runtime implementation for capabilities.

## Features

Identify user and admin features via reachable entry points, role gates, flags and handlers. Explain the purpose, components, dependencies, and observable rules each feature enforces. Use implemented, partial, planned, disabled or unknown only when supported. Planned requires an explicit roadmap or equivalent evidence.

## Structure

Explain first-party directory and package responsibilities, important config, entry points and cross-module relationships. Skip generated products and large irrelevant trees.

## Testing

Describe frameworks, configuration, test locations, cases and behavior exercised. Distinguish tests defined, tests run with independently available results, and tests whose execution is unknown. Use coverage figures only from measured coverage. Keep static inspection read-only.

## Limitations

Describe evidenced constraints, unsupported cases and incomplete functionality. Explain where the constraint applies and how it affects current behavior. Label unresolved behavior as unknown.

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

Give academic and technical questions with answers grounded in architecture, documented decisions, methodologies, algorithms, implementation, testing and observed limitations. Attribute design rationale to its source and label evidence-based interpretations as inference. Do not invent research methods, evaluations or experimental findings.
