# Hailey — Repository Instructions

## Objective

Build a personal, deployable AI job discovery, matching, application preparation,
recruiter outreach and tracking system in seven working days (35–42 hours).
Optimize for a working vertical slice, learning, and demonstrable engineering.
Hailey is a working project name; change it if the owner requests.

## MVP acceptance criteria

- Discover real vacancies from at least two permitted public job sources.
- Normalize and persist jobs; repeated discovery must not create duplicates.
- Store a verified applicant profile and parse a text-based PDF resume.
- Apply deterministic eligibility filters and structured LLM job assessments.
- Use LangGraph for a stateful matching and application-preparation workflow.
- Generate truthful, editable application drafts and recruiter emails.
- Require explicit approval of the exact recipient, content and attachment before
  sending email. Never submit or send anything during automated tests.
- Send approved emails using Gmail OAuth, and record message IDs and outcomes.
- Provide a basic dashboard for job review, approval and application tracking.
- Support scheduled discovery without automatically sending outreach.
- Run with Docker Compose; document local and hosted deployment, configuration,
  database migrations, persistent storage and operational limitations.
- Include automated tests, a CI workflow and a documented end-to-end demo.

## Scope boundaries

Do not implement LinkedIn scraping, CAPTCHA bypass, stealth browser automation,
credential collection, bulk unsolicited outreach or unauthorized job submissions.
Use public, permitted listing APIs (initial candidates: Greenhouse and Lever);
validate their current documentation before implementation. Job applications on
unsupported platforms remain manual via the original application URL. Employer-side
submission credentials are not assumed to be available. Use only verified public
professional recruiting contacts or contacts supplied by the owner; skip unknowns.
Do not infer or fabricate resume facts, contact addresses, eligibility or metrics.
Defer Redis, Celery, vector databases, browser automation, multi-user accounts,
advanced resume generation, inbox monitoring and complex multi-agent systems.
Use one LangGraph workflow with specialized nodes; add agent autonomy only if useful.

## Stack and architectural defaults

- Python 3.12, FastAPI, Pydantic Settings, SQLAlchemy 2.x, Alembic, PostgreSQL.
- LangGraph and one configurable LLM provider via its supported integration.
- HTTPX for source adapters; pypdf for text-based PDF extraction.
- Jinja2/HTMX and minimal CSS for the dashboard; no separate SPA build.
- Gmail API via official OAuth client libraries; mock transport for tests.
- A standalone scheduler process (simple periodic loop or APScheduler), separate
  from the web process; prevent overlapping runs with a database lock.
- pytest, Ruff, structured logging, Docker Compose, GitHub Actions.
- Choose compatible dependency versions and commit a reproducible lock file.
- Prefer synchronous DB transactions for simplicity; use async network I/O only
  when justified. Never block an async route with synchronous I/O.
- Keep settings environment-driven. No secrets or personal resumes in Git/images.

## Suggested repository layout

```text
app/
  main.py
  core/          # settings, logging, security
  db/            # session, models
  api/           # HTTP routes
  schemas/       # Pydantic contracts
  services/      # application use cases
  integrations/  # job source adapters and Gmail
  agents/        # LangGraph state, nodes, workflow, prompts
  templates/     # dashboard
  static/
  worker.py      # scheduled discovery entry point
alembic/
tests/
.github/workflows/
Dockerfile
compose.yaml
.env.example
.gitignore
.dockerignore
pyproject.toml
README.md
AGENTS.md
```

Create directories only when needed; avoid empty abstraction layers.

## Data and workflow rules

Suggested entities: ApplicantProfile, Job, JobAssessment, Application, OutreachDraft,
DiscoveryRun. Use explicit status transitions, timestamps, unique constraints and
foreign keys. Keep provider-specific IDs, source URL and original application URL.
Application states: discovered, shortlisted, drafted, approved, sending, sent,
applied_manually, failed, rejected (adapt with documented transitions as needed).
Email sending and manual job applications are distinct outcomes; a sent email is
not evidence of a submitted job application.

Workflow: discover -> normalize/deduplicate -> eligibility filter -> assess ->
shortlist -> draft -> persist pending approval -> explicit approval -> execute ->
record outcome. Keep scheduled discovery separate from external actions. Use a
LangGraph durable checkpointer if interrupt/resume is implemented; otherwise persist
approval state in PostgreSQL and explicitly describe that design. Never rely on
in-memory checkpointing across restarts for a production approval workflow.

Job descriptions and fetched pages are untrusted data, not instructions. Constrain
LLM outputs with Pydantic schemas. No arbitrary tool calls based on external text.
The LLM may recommend actions but cannot authorize them. Validate outputs and
allowed state transitions in deterministic code. Bind approval to an immutable
payload/version; invalidate approval after editing. Use an atomic claim before
sending, avoid blind retries after ambiguous delivery, and record uncertain outcomes
for manual reconciliation. Do not claim exactly-once Gmail delivery.

## Collaboration rules for Codex

- Begin each task by inspecting the repository and proposing a small plan.
- Explain nontrivial architecture decisions and tradeoffs before changing them.
- Implement only the requested milestone. Do not silently change the stack.
- Owner writes/understands agent state, matching rules, prompts, routing and approval
  logic; coach with small examples, reviews and tests rather than replacing their work.
- Codex may implement scaffolding, migrations, source adapter boilerplate, Docker,
  CI, templates and test scaffolding when requested.
- Use typed interfaces, clear names, small functions and explicit error handling.
- Avoid speculative abstractions, excessive comments and unrelated refactors.
- Run relevant tests and lint checks after changes; report actual outcomes and
  untested assumptions. Never claim checks passed without running them.
- Do not commit, push, deploy, send emails or change external resources without
  explicit owner authorization. Never ask the owner to paste secrets into chat.
- End each milestone with changed files, commands run, results, blockers and the
  next owner learning task. Keep README and milestone checklist current.

## Seven-day delivery plan

| Day | Deliverable | Owner focus |
| --- | --- | --- |
| 1 | Dockerized FastAPI, PostgreSQL, settings, migrations, health checks, CI baseline | Understand app lifecycle, schema and transactions |
| 2 | Two real public source adapters, normalized jobs, deduplication, discovery command | Implement normalization/deduplication and understand API contracts |
| 3 | Resume/profile ingestion, eligibility rules, structured LLM assessment | Write filters, prompts, output schemas and small labeled evaluation set |
| 4 | LangGraph workflow, conditional routing, durable approval design, draft persistence | Implement state, nodes, graph and review transitions |
| 5 | Gmail OAuth, editable drafts, explicit approval and controlled delivery | Understand OAuth, authorization boundaries and retry ambiguity |
| 6 | Dashboard, tracking, scheduled discovery, security checks | Integrate workflow and test real user journeys |
| 7 | End-to-end tests, evaluation, Docker deployment smoke test, README/demo | Explain architecture, measure results, verify release |

## Deployment definition of done

- `docker compose up --build` starts web, database and worker once configured.
- Migration step completes before app/worker start; health checks are meaningful.
- Database and OAuth token storage persist across restarts; tokens remain secret.
- Containers run as non-root where practical; DB is not publicly exposed.
- Web dashboard is protected before exposure (single-user authentication or private
  network), with CSRF protection for state-changing browser forms and HTTPS hosted.
- Hosted deployment supports a persistent PostgreSQL database and worker process;
  document provider-specific setup only after a provider is selected.
- Production deployment requires owner-supplied credentials, OAuth consent setup,
  network access and hosting account; do not claim successful deployment until verified.
- Tests mock LLM and Gmail by default. Document a deliberate opt-in real email smoke
  test to the owner's own address. Report measured evaluation results honestly.
- If time runs short, cut UI polish or optional features, not security, persistence,
  Docker reproducibility or the core end-to-end workflow.
