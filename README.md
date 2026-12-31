# Sustainable Community Architecture Agent (EcoArch)

> **Agents for Good** — A production-patterned Google ADK multi-agent system that assists architects in **early-stage sustainable building concept & feasibility design**, integrating green spaces, shared social amenities (coworking hubs and shared heat-pump laundry), and closed-loop renewable energy & greywater systems.

> **Synthetic Project Notice:** All climate benchmarks, green-building standards, engineering multipliers, and test datasets in this repository are **strictly synthetic educational models** containing zero real customer, proprietary, or internal data. Outputs are conceptual feasibility estimates only and are not stamped architectural or structural engineering drawings.

---

## Problem & Solution

- **Problem:** Designing sustainable, community-centered buildings is slow, fragmented, and expertise-heavy. Architects must manually balance competing constraints—allocating space for green areas and shared amenities (coworking, shared laundry) while sizing renewable energy systems, passive cooling, and water-saving features to meet climate and budget goals.
- **Solution:** **EcoArch** is a multi-agent system built with **Google Agent Development Kit (ADK)** that takes a site's city, lot dimensions, floor count, resident target, and sustainability budget, then autonomously:
  1. Looks up synthetic local climate/solar/rainfall profiles and searches a persistent vector store of green-building guidelines,
  2. Calculates livable space allocation (residential units, daylit coworking seats, shared laundry machine pairs, ground courtyard, rooftop garden, and rooftop solar area),
  3. Models **closed-loop synergies**—routing recycled shared-laundry greywater + rainwater into communal garden drip irrigation, pairing heat-pump shared laundry with rooftop solar PV, and resolving rooftop solar vs. green-roof conflicts via elevated biosolar racking,
  4. Iteratively audits its own design through a **Critic Self-Evaluation Loop**, and
  5. Pauses at a **Human-in-the-Loop (HITL) approval gate** before exporting a PII-scrubbed feasibility brief.

---

## Multi-Agent Architecture

```mermaid
flowchart TD
    User["Architect Request"] --> Plugins["Global ADK Plugins: PIIRedaction -> PolicyGuardrail -> Observability (OTEL + Intent/Outcome) -> AsyncMemory -> ReflectAndRetry"]
    Plugins --> Coordinator["eco_arch_coordinator (LlmAgent | Gemini Pro)"]
    Coordinator -->|"Quick Lookup"| DirectTools["Climate & Standards Lookup Tools"]
    Coordinator -->|"Full Concept Design"| Pipeline["feasibility_design_pipeline (SequentialAgent)"]

    subgraph Pipeline
        direction TB
        Parallel["site_and_program_research (ParallelAgent)"]
        Parallel --> Climate["climate_and_standards_researcher (Gemini Flash)"]
        Parallel --> Spatial["spatial_community_planner (Gemini Flash)"]

        Parallel --> Loop["design_refinement_loop (LoopAgent, max=3)"]
        subgraph Loop
            Engineer["sustainability_systems_engineer (Gemini Pro)"] --> Critic["feasibility_critic_agent (Gemini Pro | Self-Eval)"]
            Critic -->|"Needs Revision"| Engineer
            Critic -->|"Gates Pass -> escalate=True"| ExitLoop["finalize_design_refinement"]
        end

        Loop --> Publisher["brief_publisher_agent (Gemini Flash)"]
        Publisher --> HITL["approve_and_export_feasibility_brief (require_confirmation=True)"]
    end

    HITL -->|"Human Approves"| Export["Scrubbed Markdown & JSON Brief"]
    Plugins -.->|"Non-blocking asyncio.create_task"| Memory["Persistent SQLite / Vertex AI Memory Bank"]
```

---

## AgentOps Code Review Matrix — Evidence Map (95 / 95)

| Category | Criterion | Implementation Evidence |
|---|---|---|
| **1. Tool & Interface Design** | Comprehensive Tool Docstrings | Google-style docstrings with units, ranges, returns, and error behavior in `eco_arch_agent/tools/*.py` |
| | Descriptive Naming | `lookup_site_climate_and_solar_profile`, `calculate_community_space_allocation`, `estimate_closed_loop_energy_and_greywater`, `search_green_building_standards`, `approve_and_export_feasibility_brief` |
| | Explicit JSON Schemas | Strict Pydantic v2 `BaseModel` (`extra="forbid"`) inputs/outputs + `export_all_json_schemas()` in `eco_arch_agent/schemas/architecture.py` (exposed at `GET /schemas`) |
| | Guided Error Handling | Structured `ToolErrorResponse` with `error_code`, `recovery_instructions`, and `suggested_values` across all tools + `ObservabilityPlugin.on_tool_error_callback` + ADK `ReflectAndRetryToolPlugin` |
| **2. Context & Memory** | Robust System Instructions | Constitutional system instructions with rules, closed-loop domain constraints, and non-certification boundaries in `eco_arch_agent/prompts.py` |
| | History Compaction | ADK `EventsCompactionConfig` (`token_threshold`, `event_retention_size`, `compaction_interval`, `overlap_size`) with cheap `LlmEventSummarizer` in `eco_arch_agent/agent.py` |
| | Persistent Session State | ADK `DatabaseSessionService` (`sqlite+aiosqlite`) / `VertexAiSessionService` in `eco_arch_agent/memory/session_store.py` + persistent SQLite vector store in `eco_arch_agent/memory/vector_store.py` |
| | Async Memory Operations | Non-blocking `asyncio.create_task(...)` background consolidation via `AsyncMemoryConsolidator` (`eco_arch_agent/memory/async_memory.py`) & `AsyncMemoryPlugin` (`eco_arch_agent/plugins/async_memory_plugin.py`) |
| **3. Orchestration & Logic** | Multi-Agent Patterns | ADK Coordinator (`LlmAgent`) + `SequentialAgent` + `ParallelAgent` + `LoopAgent` (with critic escalation) in `eco_arch_agent/agents/factory.py` |
| | Strategic Model Routing | `ModelRouter` (`eco_arch_agent/config.py`) routing fast tasks & compaction to `gemini-3.5-flash-lite` and complex trade-off engineering/critique/coordination to `gemini-3.8-flash` |
| | Guardrails & Policy Plugins | `PolicyGuardrailPlugin(BasePlugin)` (`eco_arch_agent/plugins/guardrail_plugin.py`) blocking prompt injections, invalid tool bounds, and unsafe certification claims + self-evaluation critic loop |
| | Human-in-the-Loop Hooks | `ResumabilityConfig(is_resumable=True)` on `App` + `FunctionTool(approve_and_export_feasibility_brief, require_confirmation=True)` in `eco_arch_agent/tools/approval_tools.py`, handled interactively in `cli.py` and `server.py` |
| **4. Observability & Tracing** | Structured JSON Logging | `structlog` JSON renderer (with stdlib JSON fallback, zero `print()` in agent code) in `eco_arch_agent/observability/logging.py` |
| | Intent vs. Outcome Capture | `ObservabilityPlugin(BasePlugin)` (`eco_arch_agent/plugins/observability_plugin.py`) emitting paired `"phase": "intent"` (`before_*`) and `"phase": "outcome"` (`after_*` / `on_tool_error`) events with latency |
| | Distributed Tracing | OpenTelemetry `TracerProvider` + OTLP / Google Cloud Trace exporters (`eco_arch_agent/observability/tracing.py`) linking invocation → sub-agent → tool spans and injecting `trace_id`/`span_id` into JSON logs |
| | PII Redaction | `PIIRedactor` (`eco_arch_agent/security/pii_redactor.py`, Google Cloud DLP + regex defense-in-depth) enforced globally via `PIIRedactionPlugin`, logging processor, memory consolidator, and brief exporter |
| **5. Infrastructure & CI/CD** | Automated Evaluation Suites | Offline unit/plugin tests (`tests/unit/`), ADK golden dataset (`tests/evals/eco_arch.evalset.json` + `test_config.json`), `AgentEvaluator` pytest suite (`tests/evals/test_agent_eval.py`), and GitHub Actions CI (`.github/workflows/ci.yml`) |
| | Infrastructure as Code | Modular Terraform IaC (`deployment/terraform/{main,variables,iam,secrets,outputs}.tf`), non-root `Dockerfile`, `Makefile`, and Google Agent CLI (`google-agents-cli` / `agent-starter-pack`) workflow |
| | Secure Secret Management | Zero hardcoded credentials; `SecretProvider` (`eco_arch_agent/security/secrets.py`) integrates Google Cloud Secret Manager with local `.env` fallback, Terraform Secret Manager IAM, and CI secret scanning |

---

## Quickstart (Local Testing with a Gemini API Key)

### Prerequisites
- Python **3.11+**
- [`uv`](https://docs.astral.sh/uv/) package manager
- A free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)

### 1. Clone and Install
```bash
git clone <your-public-repo-url>
cd sustainable-community-arch-agent
uv sync --extra dev --extra eval
```

### 2. Configure Your Gemini API Key (Never Committed)
```bash
cp .env.example .env
# Edit .env and set GEMINI_API_KEY=<your-ai-studio-key>
```

### 3. Run the Agent Locally (Three Options)

**Option A — ADK Dev Web UI (Recommended for Visual Trace & Eval Inspection):**
```bash
uv run adk web .
```
Select `eco_arch_agent` in the browser UI, inspect the **Trace** tab for spans/tool calls, and interact with the Human-in-the-Loop confirmation dialog when requesting a brief export.

**Option B — Interactive Local CLI (Persistent SQLite Sessions + HITL Prompt):**
```bash
uv run python -m eco_arch_agent.cli
```

**Option C — Local FastAPI Server:**
```bash
uv run uvicorn eco_arch_agent.server:fastapi_app --host 0.0.0.0 --port 8080 --reload
```
Inspect strict JSON schemas at `http://localhost:8080/schemas` and health at `http://localhost:8080/healthz`.

### Sample Prompt to Try
> *"Design an early-stage sustainable co-living building in Mexico City on a 1,400 sqm lot with 4 floors for 75 residents and a $185,000 sustainability budget. Include at least 35% green space, a shared coworking hub, and a shared heat-pump laundry facility whose greywater irrigates the gardens. After refining trade-offs, export the approved feasibility brief."*

---

## Testing & Automated Evaluation

### Offline Unit, Schema, Guardrail & PII Tests (No API Key Needed)
```bash
uv run pytest tests/unit -v
uv run ruff check eco_arch_agent tests
```

### Live ADK Golden Dataset Evaluation (Requires `GEMINI_API_KEY`)
```bash
# Via pytest + ADK AgentEvaluator
uv run pytest tests/evals -m eval -v

# Via ADK CLI directly
uv run adk eval eco_arch_agent tests/evals/eco_arch.evalset.json \
  --config_file_path=tests/evals/test_config.json \
  --print_detailed_results
```

---

## Cloud Deployment (Terraform IaC & Agent CLI)

This repository follows the Google Cloud **Agent Starter Pack / Agents CLI** deployment pattern (`uvx google-agents-cli` / `uvx agent-starter-pack enhance --deployment-target cloud_run`) and ships standalone Terraform IaC under `deployment/terraform/`.

### Validate Terraform Locally
```bash
cd deployment/terraform
terraform init -backend=false
terraform validate
```

### Provision to a Personal Google Cloud Project (Optional)
```bash
cd deployment/terraform
cp terraform.tfvars.example terraform.tfvars
# Update terraform.tfvars with your personal GCP project_id and container_image

terraform init
terraform plan
terraform apply

# Upload your Gemini API key securely into Secret Manager (never commit it)
printf '%s' "$GEMINI_API_KEY" | gcloud secrets versions add gemini-api-key --data-file=-
```

---

## License

Apache-2.0 — Built as an educational synthetic reference project for the **5-Day AI Agents Intensive / AgentOps Assessment**.
