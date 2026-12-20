# Prosaic — Stage 1 implementation reconciliation

**Source snapshot inspected:** `content-2026-12-20T14:10:58.797370.json`, published 2026-12-20 14:10:58.797370. This is a read-only archive snapshot. No local test suite was executed as part of this reconciliation.

## Important interpretation

The archive's `IMPLEMENTATION_STATUS.md` and `project-status.json` contain source-reported claims. They are not fresh verification. This document does not mark any task complete. Re-run tests and inspect the current checkout before changing task states.

## Existing implementation reported by the snapshot

The archive reports implementation of:
- Project creation/discovery, settings and prompt loading.
- CLI including `prosaic run`.
- Per-role model/context/temperature settings.
- Per-run private Docker network and adapter container.
- Rootless DIND with TLS and OpenCode container lifecycle.
- Runtime readiness checks and cleanup.
- Persistent orchestration state and role sequencing.
- Coder iteration state/limits and reviewer verdict parsing/revision handling.
- Analyst recovery mechanism.
- Per-role stdout/stderr log persistence (but not incremental streaming).
- Automated tests for prompt files, OpenCode permissions, role settings, coder iteration state/parser/limits, runtime iteration logs, CLI iteration settings, analyst recovery, and project-status tooling.

The archive also records prior successful component-level tests for adapter/Ollama access, rootless DIND, OpenCode/DIND integration, local model discovery/inference, and managed runtime execution. These do not prove full product acceptance.

## Existing tracker tasks to retain and reassess

The source snapshot's `project-status.json` contains seven active/pending tasks in the continuity-kit baseline described in the conversation:
- `SEC-001` — reviewer artifact permissions.
- `RT-001` — incremental OpenCode output logging.
- `MODEL-001` — role-specific local model defaults.
- `INT-001` — real-model analyst validation.
- `INT-002` — complete analyst/coder/reviewer workflow validation.
- `REL-001` — repeated, interrupted, concurrent runs.
- `DOC-001` — reconcile specification and user documentation.

The archive's rendered implementation status additionally mentions `DIND-001`, `OWN-001`, `SEC-002`, and `PORT-001`. The source archive's file inventory and JSON task list must be checked before assuming those are present in the current local status file. In the current continuity baseline, only the seven IDs above are confirmed. Do not invent or reuse task IDs.

## Reconciliation against Stage 1 requirements

### Already reported implemented; verify against current source and tests
- Per-project prompt copies and YAML role settings.
- Project creation and discovery.
- `prosaic run` execution path and role orchestration.
- Persistent run-state records and atomic state-file replacement.
- Coder inner-loop state and reviewer outer-loop verdict/revision mechanics.
- Per-run adapter, private network, OpenCode, rootless DIND/TLS, readiness, and cleanup.
- Local-only Ollama model routing and model availability checks.
- Per-run logs (but not yet the complete persistent event history/dashboard design).

### Known gap or likely mismatch requiring fresh source inspection
- Incremental stdout/stderr and progress logging: archive describes buffered `subprocess.run(capture_output=True)` and logs written after process completion. This conflicts with the agreed live view and durable event record.
- Reviewer permission to write its designated review artifact: `SEC-001` remains pending; inspect current OpenCode permission configuration rather than relying on prior reports.
- Analyst/coder/reviewer permission boundaries must be checked against the new immutable-existing-source rule. Existing coder permission to edit `/src` broadly is too permissive unless replaced by a technical append-only boundary.
- Real-model full workflow has not been established by the archive.
- Full dashboard integration and persistent event record remain unverified.
- Resume CLI, most-recent resumable selection, explicit run ID, interrupted-iteration restart, stale resource reconciliation, cancellation and signal handling need end-to-end verification.
- Transient retry classification and retry budgets separate from agent iteration budgets need verification.
- One-active-run-per-project lock and concurrent-resume exclusion need verification.
- Source Git cleanliness preflight, source fingerprint, baseline inventory, immutable-file enforcement and post-run comparison need verification.
- Final human-readable report and incomplete-run report need verification.
- Headless/no-dashboard mode needs verification.
- Existing-test assessment and complementary test planning should be checked in prompts and real analyst runs.
- External application service isolation is a prompt/design requirement only; network access is not technically blocked by design.
- Model defaults need fresh evidence-based selection. Prior candidate names mentioned in conversation were not accepted and must not be treated as selected.
- README and AI_WORKFLOW must be reconciled after the normative specification and tracker are agreed.

### Conflicting or obsolete claims to remove from normative spec/docs
- “General-purpose” as the product's primary purpose.
- Arbitrary user-defined prompts/workflows as a supported default architecture.
- Agents may freely modify existing source files.
- Coder may edit all of `/src` without append-only enforcement.
- Concurrent runs in the same Prosaic project are supported (new requirement is one active run per project).
- Old addenda suggesting bundled models should be selected by inspecting the user's installed inventory.
- Any claim that a component-level test establishes complete end-to-end workflow success.
- Dashboard described without clarifying it is terminal-only and a view over persistent records.

## Proposed tracker migration work

Do not overwrite the current JSON tracker manually with guessed schema. First inspect `tools/project_status.py`, `project-status.json`, and current local tests. Then:
1. Preserve stable existing task IDs and completed history.
2. Update task acceptance criteria to match Stage 1 requirements.
3. Add distinct tasks for source immutability/provenance/Git preflight; resume and interrupted iteration recovery; cancellation/resource reconciliation; retry classification; project/run locking; persistent event logs/dashboard/headless mode; final reports; existing-suite analysis; and external-service test strategy.
4. Add dependency relationships only after ordering is agreed.
5. Keep model research as its own task and do not select model IDs without current evidence.
6. Render `IMPLEMENTATION_STATUS.md` using `python tools/project_status.py render`; never edit generated Markdown by hand.
7. Run `python tools/project_status.py check` and the project-status tests.
8. Keep all new tasks pending until their criteria are verified and signed off.

## Immediate safe next step

Copy the Stage 1 `prosaic-spec.md` into the checkout for review. Keep this reconciliation as a migration note. Before changing `project-status.json`, inspect the actual local tracker schema and the current source tree. The archive is not writable and the assistant has not modified the local checkout.
