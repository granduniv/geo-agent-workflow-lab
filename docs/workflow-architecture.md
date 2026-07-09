# Workflow Architecture

## Problem

GEO work requires repeated research loops: ask AI answer engines real user questions, capture answer text and cited sources, compare visibility gaps, then decide what content or media placement to run next. Manual execution is slow, hard to audit, and difficult to repeat across batches.

## Components

| Component | Role |
|---|---|
| `geo-web-collector` | Runs AI-answer collection jobs, stores artifacts, extracts links, retries failed runs, and syncs structured records. |
| `soft-publish-price-assistant` | Parses a content distribution plan, maps target media types, compares channel pricing, and prepares editor workflows. |
| `media-release-preflight-assistant` | Encapsulates API and browser-assisted preflight checks with approval gates before any release action. |

## Reliability Controls

- Persistent job store for resumability.
- Per-job artifacts for audit and manual inspection.
- Invalid-answer guardrails before sync.
- Reference repair from local artifacts without asking the model again.
- Explicit approval gate before any paid or final release action.
- Secrets loaded from environment variables only.

## FDE Relevance

This repo is designed as a small Forward Deployed Engineering case study: start from a messy business process, identify repeatable workflow steps, define safe system boundaries, wire external tools together, and leave enough artifacts for operators and engineers to debug the run.
