# GEO Agent Workflow Lab

Portfolio-grade examples for turning GEO / AI-search operations into auditable agent workflows.

This repository is a sanitized public version of a local workflow system. It removes real client data, credentials, browser profiles, run logs, contracts, and private reports. The goal is to show how an operator-facing AI workflow can be decomposed into collection, evidence capture, review, pricing, and release-preflight steps.

## What This Shows

- Web AI answer collection with Playwright providers, artifacts, retry state, JSONL / SQLite persistence, and Feishu table sync.
- GEO baseline analysis flow: question batches, answer capture, citation extraction, source repair, and rerun support.
- Media placement preflight: price comparison, platform mapping, editor preparation, budget checks, and human approval gates.
- Production-safety thinking: environment-only credentials, local run artifacts ignored by git, no automatic payment or publishing, explicit final approval phrases.

## Repository Layout

```text
tools/
  geo-web-collector/                 Python CLI for AI answer and citation collection
  soft-publish-price-assistant/       Node.js price comparison and editor-prep workflow
  media-release-preflight-assistant/  Node.js API + browser release preflight assistant
docs/
  workflow-architecture.md            End-to-end workflow and reliability notes
```

## Workflow

```mermaid
flowchart LR
    A["Question Set / Content Plan"] --> B["AI Answer Collection"]
    B --> C["Answer + Citation Extraction"]
    C --> D["Local Artifacts<br/>SQLite / JSONL / HTML"]
    D --> E["Table Sync<br/>Analyst Review"]
    E --> F["Visibility Gap / Source Analysis"]
    F --> G["Media Price Comparison"]
    G --> H["Editor Preparation"]
    H --> I{"Human Approval"}
    I -- "Approved" --> J["Release Preflight"]
    I -- "Needs Revision" --> A
    J --> K["Manual Submit / Publish Boundary"]

    subgraph Collector["geo-web-collector"]
      B
      C
      D
      E
    end

    subgraph Pricing["soft-publish-price-assistant"]
      F
      G
      H
    end

    subgraph Preflight["media-release-preflight-assistant"]
      I
      J
      K
    end
```

## Safety Boundaries

- No real credentials are committed.
- `.env`, browser profiles, SQLite databases, JSONL run logs, reports, and task logs are ignored.
- Release tools default to read-only or preflight stages.
- Payment, final order submission, or publishing requires explicit human approval and is separated from analysis commands.

## Quick Start

Python collector:

```bash
cd tools/geo-web-collector
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m geo_collector.cli ask --provider stub --question "What is GEO?" --no-feishu
pytest
```

Node preflight tools:

```bash
cd tools/soft-publish-price-assistant
npm test

cd ../media-release-preflight-assistant
npm test
```

## Notes

This is not a SaaS product. It is a workflow lab that demonstrates how business operations can be translated into agent-executable steps with observable outputs, retries, audit artifacts, and human approval boundaries.
