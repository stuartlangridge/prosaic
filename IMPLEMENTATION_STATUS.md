# Prosaic Implementation Status

> GENERATED FILE — DO NOT EDIT BY HAND.
> Edit `project-status.json` and run `python tools/project_status.py render`.

Last updated: 2026-12-22

## Current position

The core architecture and orchestration components are substantially implemented. The next phase is to establish a reliable, repeatable record of project state and then close the remaining permission, observability, and real-model integration gaps.

## Current next task

**SEC-001 — Verify and correct reviewer artifact permissions** (pending)

Inspect the current OpenCode permission configuration. Ensure the reviewer can create/update /doc/review.md while remaining unable to edit any other file. Do not assume the earlier source inspection remains current.

## Baseline recorded from source inspection

- The source snapshot reports project creation/discovery, role-specific settings, the Docker runtime, persistent orchestration state, coder iteration handling, reviewer verdict handling, and the prosaic run workflow as implemented.
- The source snapshot contains automated tests for prompt files, OpenCode permissions, role settings, coder iteration state and limits, runtime logs, CLI iteration settings, and analyst recovery.
- These are source-reported implementation claims, not a fresh test run performed by this status tool. Re-run tests in the current checkout before relying on them.

## Outstanding and deferred work

### Dashboard

- [ ] **DASH-001 — Integrate dashboard with persistent run history** — `pending`
  Implement or complete the dashboard requirements after core workflow correctness and reliability are established.
  Dependencies: INT-002, REL-001
  - [ ] A: Dashboard exposes run status, selected model/context, current role and role history.
  - [ ] B: Dashboard exposes elapsed time, execution results, reviewer verdict, and useful diagnostics.
  - [ ] C: Dashboard reads persistent run history and does not weaken filesystem or Docker isolation.

### Documentation

- [ ] **DOC-001 — Reconcile specification and user documentation with verified implementation** — `pending`
  After integration findings are available, remove obsolete implementation claims while preserving normative requirements and historical decisions. Update README usage instructions and ensure status claims distinguish implementation from verification.
  Dependencies: INT-002
  - [ ] A: Specification requirements, later addenda, and implementation descriptions no longer contradict each other.
  - [ ] B: README commands, options, architecture, and limitations match the verified implementation.
  - [ ] C: Historical material is retained only where useful and clearly identified as historical.

### Integration

- [ ] **INT-001 — Validate analyst execution against a real project** — `pending`
  Run the analyst against a representative project using a real locally hosted Ollama model and verify the artifact and role restrictions.

Observed 2026-12-20: the first real-model trial against a small Python project failed because the analyst model exited successfully without creating /doc/analysis.md. It used read tools but did not invoke a file-writing tool. The automatic corrective invocation also failed to create the artifact. The cause and remedy remain to be established; investigate model behaviour, OpenCode tool execution, the Ollama adapter, and their interaction.
  Dependencies: RT-001
  - [x] A: A real Prosaic run starts and completes the analyst phase using local inference. — Evidence: Real local-model analyst run 20261221T203721Z-bcc4b4f6 completed successfully.
  - [x] B: A useful /doc/analysis.md is produced with project understanding and test strategy. — Evidence: Run 20261221T203721Z-bcc4b4f6 produced a detailed worklog/analysis.md; the analyst read the completed artifact back.
  - [ ] C: The analyst does not modify project source files.
  - [ ] D: Execution progress and diagnostics are observable in persistent logs.
  - [ ] E: The analyst reliably creates /doc/analysis.md using its permitted file-writing capability and reads the completed artifact back; failure to create it is diagnosed and reported clearly.

- [ ] **INT-002 — Validate the complete analyst/coder/reviewer workflow** — `pending`
  Demonstrate the complete two-loop workflow with real local models, including coder self-testing, independent review, revision handoff, and final outcome recording.
  Dependencies: SEC-001, INT-001, MODEL-001, RT-001
  - [ ] A: Analyst runs once and its original acceptance criteria remain authoritative.
  - [ ] B: Coder performs its inner implementation/self-test loop and records commands and results.
  - [ ] C: Reviewer independently assesses the work and emits a valid verdict.
  - [ ] D: A revisions-required verdict returns work to the coder and triggers another review.
  - [ ] E: Approval, iteration exhaustion, and execution failure remain distinct persisted outcomes.

### Models

- [ ] **MODEL-001 — Select and document role-specific local model defaults** — `pending`
  Inspect the target Ollama installation before choosing defaults. Select an analyst model prioritising reasoning/context, a coder model suited to repeated coding, and a meaningfully independent reviewer model where practical.
  - [ ] A: Available local Ollama models have been inventoried rather than assumed.
  - [ ] B: Bundled role defaults reflect the documented role-selection principles.
  - [ ] C: Configuration and documentation make clear that inference remains local with no cloud fallback.

### Portability

- [x] **PORT-001 — Evaluate architecture for future macOS portability** — `deferred`
  Deliberately deferred until core Linux/Docker workflow correctness and reliability are established. Revisit portability constraints and required architectural changes when prioritised.
  - [ ] A: Document host-platform assumptions and Docker/runtime dependencies.
  - [ ] B: Identify changes required for a supported macOS host without weakening isolation.
  - [ ] C: Produce an explicit decision and implementation plan or record that no change is currently justified.
  Blocked because: Deferred by project priority; not required for the next core workflow milestone.

### Reliability

- [ ] **REL-001 — Validate repeated, interrupted, and concurrent runs** — `pending`
  Establish that independent runs remain isolated and that interruption, recovery, cleanup, and repeated execution do not corrupt project or run state.
  Dependencies: INT-002
  - [ ] A: Repeated fresh runs complete without stale-resource interference.
  - [ ] B: Concurrent runs do not collide in networks, volumes, adapters, logs, or cleanup.
  - [ ] C: Interrupted runs leave diagnosable state and can be safely recovered or marked failed.
  - [ ] D: Project data and unrelated Docker resources are preserved.

### Runtime

- [ ] **RT-001 — Implement incremental OpenCode output logging** — `pending`
  Replace buffered subprocess output collection with safe incremental stdout/stderr draining and persistent progress logging, while preserving timeout, exit-status, and cleanup behaviour.
  - [ ] A: stdout and stderr are drained without deadlock.
  - [ ] B: Output is appended and flushed incrementally to the appropriate logs.
  - [ ] C: Timeout, process termination, non-zero exit, and cleanup behaviour are preserved and tested.
  - [ ] D: Existing callers and log naming/return contracts remain compatible, or any intentional contract change is documented and tested.

- [ ] **DIND-001 — Validate Docker Compose compatibility through rootless DIND** — `pending`
  Exercise representative Docker Compose build/up/test workflows using the agent-owned inner Docker daemon.
  Dependencies: INT-002
  - [ ] A: A representative Compose project can build images using the inner daemon.
  - [ ] B: Compose can start dependent services and run project tests successfully.
  - [ ] C: The workflow does not require or use the host Docker socket.
  - [ ] D: Resources are cleaned up without affecting host or unrelated Docker resources.

- [ ] **OWN-001 — Evaluate OpenCode non-root execution and file ownership** — `pending`
  Verify the runtime user, mounted directory ownership, and resulting host file permissions for normal and failure paths.
  Dependencies: INT-002
  - [ ] A: OpenCode runs with the intended non-root identity if required by the specification and selected image.
  - [ ] B: Files created or modified in mounted source/worklog directories have usable host ownership and permissions.
  - [ ] C: Cleanup and failure paths do not leave inaccessible project data.

### Security

- [ ] **SEC-001 — Verify and correct reviewer artifact permissions** — `pending`
  Inspect the current OpenCode permission configuration. Ensure the reviewer can create/update /doc/review.md while remaining unable to edit any other file. Do not assume the earlier source inspection remains current.
  - [ ] A: The reviewer can create and update /doc/review.md.
  - [ ] B: The reviewer cannot edit any other path.
  - [ ] C: Analyst and coder permissions remain consistent with their intended role boundaries.
  - [ ] D: Automated tests cover the reviewer exception and denied paths.

- [ ] **SEC-002 — Verify filesystem and Docker isolation boundaries** — `pending`
  Verify the actual container mounts, devices, networks, and Docker endpoints against the normative isolation requirements. This is validation, not an invitation to redesign the architecture.
  Dependencies: INT-002
  - [ ] A: OpenCode has no host Docker socket or equivalent host Docker control interface.
  - [ ] B: OpenCode cannot see the host home directory, credentials, browser profiles, or unrelated host files.
  - [ ] C: OpenCode can access only the intended project source, worklog, and run-specific resources.
  - [ ] D: Per-run networking, adapter, and rootless DIND remain isolated from other runs and the host Docker daemon.

## Completed work

No tasks have been signed off as complete in this tracker.

## Decisions and working rules

- project-status.json is the authoritative machine-readable implementation tracker.
- IMPLEMENTATION_STATUS.md is generated from project-status.json and must not be edited manually.
- prosaic-spec.md defines requirements; its later addenda/reconciliation sections must be considered when interpreting older sections.
- AI_WORKFLOW.md defines the collaboration and source-archive protocol.
- A task is complete only after its acceptance criteria have been individually verified and a human explicitly signs it off.
