# MKU Support Hub: Intelligent Student Support Platform

## Executive Summary

MKU Support Hub is an AI-assisted support platform for Mount Kenya University students and staff. It combines conversational support, document retrieval, upload verification, and an admin review workflow so that people can get timely answers without relying on informal workarounds, repeated emails, or unnecessary trips to campus.

The project exists because university processes change frequently. When registration rules, exam workflows, or support procedures shift, students often end up following old advice that is no longer correct. That problem is worse for online and distance learners who may not have immediate peer support or easy access to campus offices. This platform is meant to be the first reliable layer of support: it should answer routine questions quickly, make current guidance easier to find, and escalate sensitive or complex cases to human review.

## Problem Statement

### Why the project exists

1. MKU procedures change over time, and students frequently follow outdated instructions that no longer apply.
2. Support requests are repetitive, time-sensitive, and spread across many channels.
3. Online and distance learners may not have immediate help nearby, so delays in response have a larger impact.
4. High-stakes tasks such as registration, uploads, and exam-related workflows become stressful when the correct process is unclear.
5. Staff need a controlled way to publish, review, and roll back knowledge rather than relying on ad hoc manual updates.

### What the platform is trying to fix

The goal is not just to answer questions. It is to reduce confusion, lower support friction, and keep the knowledge base aligned with approved institutional guidance. The system should support students quickly while giving staff a clear operational path for managing knowledge updates safely.

## Project Goal

Build a dependable student support layer that:

- gives students accurate, current answers faster
- supports chat, uploads, and retrieval in one place
- preserves a clear boundary between student uploads and the global knowledge base
- gives admins review, approval, rollback, and audit controls
- provides a staged path toward a more automated knowledge pipeline after project greenlight

## Current Scope

- Student chat support with guardrails and escalation
- Session-scoped PDF uploads for chat retrieval
- Admin uploads that can refresh the active global `mku_knowledge` base
- Upload verification, rollback, audit logging, and metrics tracking
- A web admin console for reviewing uploads and operational status
- Containerized staging support for local and review environments

## Solution Overview

### Architecture

```text
Student Browser / Admin Browser
        |
        v
Next.js Web App
  - student chat UI
  - file upload and preview UX
  - admin dashboard
        |
        v
FastAPI Backend
  - /api/chat
  - /pdf/upload
  - /pdf/verify
  - /admin/*
        |
        +--> PostgreSQL + pgvector
        +--> OpenAI embeddings and responses
        +--> Knowledge upload / audit / metrics tables
```

### Student Flow

- Students ask questions through the web chat interface.
- They can attach images or PDFs when that helps explain the issue.
- Uploaded PDFs are stored and chunked for session-scoped retrieval.
- The assistant applies guardrails and retrieval before responding.
- The UI supports streaming responses, quick prompts, session sharing, and export.
- If needed, a case can be escalated to human support.

### Admin Flow

- Admins upload knowledge PDFs in the dashboard.
- Approved uploads refresh the active global knowledge base from completed admin uploads.
- Rollbacks refresh the KB again so reverted content no longer contributes.
- Metrics and alerts provide visibility into refresh health and model fallback events.
- The admin interface supports pagination, filtering, job polling, and verification actions.

## Implemented Features

### Backend

- Chat and support routing endpoints with streaming support
- PDF upload validation, hashing, and upload tracking
- Session-scoped PDF chunk storage for chat retrieval
- Upload verification endpoint
- Admin approval, rejection, rollback, listing, and job-status endpoints
- Audit logging for admin actions
- Embedding batch metrics and alert event tracking
- Embedding fallback handling for model failures

### Frontend

- Student chat experience with streaming output
- Drag-and-drop and paste-to-attach file handling
- PDF upload preview with token/snippet display
- Session sharing and export controls
- Quick prompts for common support questions
- Admin dashboard with filtering, pagination, and upload actions
- Admin metrics, audit logs, and alert visibility

### Data Flow Notes

- Student uploads are not automatically copied into the global knowledge base.
- Only admin uploads contribute to the active `mku_knowledge` base.
- Legacy scraped MKU pages are not the production source of truth.
- Rollback is supported for previously approved content.
- The scraping pipeline remains gated and is intended for later staging-only use, not as the current production KB source.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Backend | FastAPI, Python 3.12 |
| AI | OpenAI models and Agents SDK |
| Database | PostgreSQL with pgvector |
| Testing | pytest, frontend build checks |

## Configuration & Deployment

### Key Environment Variables

- `SECRET_API_KEY`
- `DATABASE_URL`
- `DATABASE_HOST`, `DATABASE_USER`, `DATABASE_PASSWORD`, `DATABASE_NAME` (optional alternative to `DATABASE_URL`)
- `BACKEND_API_URL`
- `BACKEND_API_KEY`
- `RAG_DISTANCE_THRESHOLD`
- `MAX_PDF_SIZE_MB`
- `ADMIN_USER_ID` (optional fallback admin identity)
- `EMBEDDING_MODEL_PRIMARY`
- `EMBEDDING_MODEL_FALLBACK`
- `USE_ADMIN_KB` (kept `false` until the admin KB is greenlit for rollout)

### Run Locally

```bash
# Backend
source env/bin/activate
uvicorn api.main:app --reload

# Frontend
cd web
npm install
npm run dev
```

## Containerized Staging

This repository includes Dockerfiles and a `docker-compose.yml` for a staging environment with Postgres, the FastAPI backend, and the Next.js frontend. The setup is intended for local and review usage, not production hardening. It keeps `USE_ADMIN_KB=false` so the current KB remains intact while you validate the platform.

Quick start:

```bash
docker compose up --build
```

Suggested staging follow-up commands:

```bash
docker compose exec backend python scripts/create_admin_user.py --display-name "staging-admin"
```

Environment notes:

- `DATABASE_URL` should use the container DB host, for example `postgres://mku:changeme@db:5432/mku_support`
- `SECRET_API_KEY` is a development fallback only
- `USE_ADMIN_KB` should remain `false` until you explicitly decide to switch

Files added for containerized staging:

- `Dockerfile` for the FastAPI backend
- `web/Dockerfile` for the Next.js frontend
- `docker-compose.yml` for local staging
- `.dockerignore` and `web/.dockerignore` to keep images lean

## Verification

Current validation in this workspace:

- Backend test suite: `33 passed`
- Frontend build: successful

Recommended verification commands:

```bash
./env/bin/pytest -q

pushd web
npm run build
popd
```

## Remaining Work

The core upload, approval, rollback, metrics, and admin review flow is implemented. The main hardening items still planned are:

- Replace the shared-key fallback with full OIDC/IAM-based admin auth
- Move ingestion work to a durable worker model for asynchronous processing
- Connect alerts to an external system such as Slack, email, Prometheus, or Grafana
- Add richer charts and analytics for operational trends
- Add a staging-only public-page scraping pipeline after project greenlight

## PDF Conversion

The script that converts this overview to PDF is [convert_readme_to_pdf.py](/home/relego/Documents/PROJECTS/AI%20AGENTS/MKU%20Support%20Hub/convert_readme_to_pdf.py).
