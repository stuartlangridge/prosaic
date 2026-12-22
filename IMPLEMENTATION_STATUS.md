# Prosaic Implementation Status

> GENERATED FILE — DO NOT EDIT BY HAND.
> Edit `project-status.json` and run `python tools/project_status.py render`.

Last updated: 2026-12-22

## Current position

The core orchestration, per-run adapter, isolated OpenCode/DIND runtime, persistent run state, role-specific settings, and three role prompts are implemented. A real local-model analyst run has successfully produced a detailed analysis plan.
The focused tests and complete unittest suite passed after test maintenance on 2026-12-22, as confirmed by the user. This establishes regression-test status, not end-to-end workflow acceptance.
The reviewer has not yet been validated in a complete real-model workflow. The immediate next task is verifying reviewer artifact permissions. Role-specific tool profiles and structured coder status handoff, including durable implementation-report validation, remain outstanding.
Source preservation, resume, lifecycle recovery, persistent events, reporting, and end-to-end reliability remain outstanding.

## Current next task

**SEC-001 — Verify and correct reviewer artifact permissions** (in_progress)

Inspect and verify the reviewer OpenCode edit permissions. The reviewer must be allowed to create and update /doc/review.md through the native edit tool and denied native edit operations on other paths. This is a tool-level restriction, not a filesystem security boundary: the reviewer retains shell access, which can bypass OpenCode edit permissions. The agent operates on the disposable project copy, not the developer's original checkout.

## Baseline recorded from source inspection

- Source inspection shows that the CLI, project management, per-run runtime, adapter integration, rootless DIND orchestration, role-specific settings, persistent orchestration state, coder iteration state, reviewer verdict parsing, and three-role runner are implemented.
- Automated tests cover role settings, OpenCode configuration, prompt loading, coder iteration state and limits, runtime logs, CLI iteration settings, analyst recovery, and project-status management. On 2026-12-22, the user confirmed that both the focused test suites and the complete unittest suite passed after the test-maintenance changes.
- A real local-model analyst run 20261221T203721Z-bcc4b4f6 completed and produced a detailed analysis document. INT-001 criteria A and B have been verified by the user.
- Real coder trials on 2026-12-22 created tests and executed them, but did not complete the required status handoff. The latest reported test summary was inconsistent with the user's independent test result. No complete reviewer cycle has yet been demonstrated.
- The published archive is a source snapshot. Re-run focused and full tests in the current checkout before relying on source-reported test coverage.

## Outstanding and deferred work

### Agents

- [ ] **AGENT-001 — Define and enforce role-specific OpenCode tool profiles** — `pending`
  Inventory the tools exposed by the pinned OpenCode version and define minimal role-specific tool profiles. Reduce unnecessary model-visible tools while preserving the capabilities each role needs. Verify the resulting profiles with the actual OpenCode version used by Prosaic.
  Dependencies: SEC-001
  - [ ] A: Inventory the actual tools exposed to each role under the pinned OpenCode version.
  - [ ] B: Define explicit minimal tool profiles for analyst, coder and reviewer.
  - [ ] C: Ensure unnecessary tools are not exposed to each role.
  - [ ] D: Verify each role retains the tools needed to perform its responsibilities.

- [ ] **AGENT-002 — Implement durable coder report and structured iteration handoff** — `pending`
  Implement two distinct parts of the coder-to-reviewer handoff: a durable, substantive implementation report and a structured machine-readable iteration status signal. The report is evidence for the reviewer; the status signal tells Prosaic whether the coder wants to continue or is ready for review. Prosaic must validate the handoff mechanically before invoking the reviewer, without treating the coder's status or reported test success as evidence of test quality.
  Dependencies: AGENT-001
  - [ ] A: Register a custom OpenCode tool whose status input is restricted to continue and ready_for_review.
  - [ ] B: Associate each status submission with trusted Prosaic run, coder attempt and iteration identifiers supplied by the execution context, not trusted to agent-provided identifiers.
  - [ ] C: Persist each status atomically in a per-run location accessible to Prosaic, with the associated attempt and iteration.
  - [ ] D: Reject invalid, duplicate, conflicting, stale or out-of-context status submissions.
  - [ ] E: Treat a missing or invalid status submission as an incomplete coder iteration; do not advance to another iteration or reviewer.
  - [ ] F: Remove the Markdown status-marker parser and obsolete prompt instructions once the structured status tool is integrated.
  - [ ] G: The coder creates and maintains worklog/implementation-log.md as a substantive, durable report. Each iteration records the files changed, tests added or changed, commands actually run, observed results (including failures), unresolved issues, suspected application bugs, and deviations from the analyst's plan. The report distinguishes observed facts from the coder's interpretations and claims.
  - [ ] H: The report contains an identifiable entry for the current coder iteration. Prosaic verifies that the report was created or updated for that iteration and that its required report fields are present. A non-empty file, changed timestamp, or status submission alone is insufficient. This is a mechanical completeness check, not an assessment of report truth or test quality.
  - [ ] I: Prosaic starts the reviewer only after both the structured ready_for_review status and a valid current implementation-report entry have been received. If either is missing or invalid, the run records a handoff failure and does not invoke the reviewer.
  - [ ] J: The reviewer is instructed and able to read the original analyst plan, implementation report, source and tests. It independently checks the work and reported test evidence rather than relying on the coder's conclusions.
  - [ ] K: On reviewer-requested revisions, the coder appends or updates the report with a distinct entry for each subsequent iteration, preserving useful evidence and recording how review findings were addressed. The next review receives the updated report.
  - [ ] L: Automated tests cover status validation and persistence, missing or incomplete reports, stale reports, iteration identity, reviewer gating, and report preservation across revision cycles. Tests prove that invalid handoffs cannot invoke the reviewer.
  - [ ] M: Assess whether reviewer verdicts need an equivalent structured handoff. Record the decision and rationale; implement it only if required for reliable orchestration.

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

Real-model trials observed 2026-12-22: the coder created test files and ran tests, but failed to provide the required completion marker. A subsequent run reported 26 passing tests despite the user's independent run finding 25 passed and 1 failed. The reviewer has not yet completed a real-model assessment. These trials do not satisfy end-to-end acceptance.
  Dependencies: SEC-001, INT-001, MODEL-001, RT-001, AGENT-001, AGENT-002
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

### Observability

- [ ] **OBS-001 — Implement persistent run events and headless execution** — `pending`
  Persist a structured event history for each run and make it available during execution. Support headless operation using the same durable records. Keep incremental process-output streaming in RT-001.
  Dependencies: RT-001
  - [ ] A: Persist role transitions, tool activity, retries, errors and lifecycle events.
  - [ ] B: Associate events with run, role, attempt and iteration identifiers.
  - [ ] C: Make useful execution records available while a run is active.
  - [ ] D: Support headless execution without losing persistent run records.
  - [ ] E: Avoid recording hidden model reasoning, credentials or secrets.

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

### Reporting

- [ ] **REP-001 — Produce durable reports for every run outcome** — `pending`
  Produce useful final and interim reports for successful, failed, cancelled, interrupted and exhausted runs. Reports must preserve agent-reported evidence without treating test success as proof of test-suite quality.
  Dependencies: INT-002, OBS-001
  - [ ] A: Produce a report for successful, failed, cancelled, interrupted and exhausted runs.
  - [ ] B: Include analyst output, coder iteration history and reviewer verdicts.
  - [ ] C: Record reported test commands and results while identifying them as agent-reported evidence.
  - [ ] D: Distinguish workflow execution outcome from test-suite quality and application correctness.
  - [ ] E: Produce useful reports when a run fails before all roles have completed.

### Run lifecycle

- [ ] **RES-001 — Implement prosaic resume and interrupted-iteration recovery** — `pending`
  Implement explicit recovery of eligible incomplete runs. Preserve completed role artefacts and state, and restart an interrupted model invocation safely rather than reusing untrusted partial output.
  Dependencies: INT-002
  - [ ] A: Resume the latest eligible incomplete run.
  - [ ] B: Resume a specified run by ID.
  - [ ] C: Reject attempts to resume completed or otherwise ineligible runs.
  - [ ] D: Preserve completed stages and their durable artefacts.
  - [ ] E: Restart an interrupted model invocation from a well-defined stage.
  - [ ] F: Detect and reconcile run-owned resources left by interrupted execution.
  - [ ] G: Prevent simultaneous processes from resuming the same run.

- [ ] **LIFE-001 — Implement cancellation, infrastructure retries and project run locking** — `pending`
  Implement safe cancellation, bounded retries for transient infrastructure failures, and project-level exclusion of conflicting active runs. Keep infrastructure retries separate from coder and reviewer iteration budgets.
  Dependencies: RES-001
  - [ ] A: Handle Ctrl-C and termination while preserving diagnosable run state.
  - [ ] B: Stop only containers, networks, volumes and processes owned by the affected run.
  - [ ] C: Retry transient infrastructure failures within configurable bounded limits.
  - [ ] D: Do not blindly retry substantive agent failures.
  - [ ] E: Prevent conflicting active runs for the same Prosaic project.
  - [ ] F: Handle stale locks safely without allowing concurrent execution.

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

- [ ] **SEC-001 — Verify and correct reviewer artifact permissions** — `in_progress`
  Inspect and verify the reviewer OpenCode edit permissions. The reviewer must be allowed to create and update /doc/review.md through the native edit tool and denied native edit operations on other paths. This is a tool-level restriction, not a filesystem security boundary: the reviewer retains shell access, which can bypass OpenCode edit permissions. The agent operates on the disposable project copy, not the developer's original checkout.
  - [ ] A: The reviewer can create and update /doc/review.md.
  - [x] B: OpenCode denies the reviewer's native edit operations on paths other than /doc/review.md. Shell access may bypass this tool-level restriction; filesystem enforcement is explicitly out of scope. — Evidence: Generated OpenCode configuration and ordered-permission unit test confirm reviewer native edit is denied globally except for /doc/review.md. Shell bypass is explicitly outside this criterion.
  - [x] C: Analyst and coder permissions remain consistent with their intended role boundaries. — Evidence: Automated role configuration tests confirm analyst, coder and reviewer edit permissions match their intended role boundaries.
  - [x] D: Automated tests cover the reviewer exception and denied paths. — Evidence: test_role_edit_permissions_are_ordered_and_restricted and existing OpenCode configuration tests pass; focused and full unittest suites passed.

- [ ] **SEC-002 — Verify filesystem and Docker isolation boundaries** — `pending`
  Verify the actual container mounts, devices, networks, and Docker endpoints against the normative isolation requirements. This is validation, not an invitation to redesign the architecture.
  Dependencies: INT-002
  - [ ] A: OpenCode has no host Docker socket or equivalent host Docker control interface.
  - [ ] B: OpenCode cannot see the host home directory, credentials, browser profiles, or unrelated host files.
  - [ ] C: OpenCode can access only the intended project source, worklog, and run-specific resources.
  - [ ] D: Per-run networking, adapter, and rootless DIND remain isolated from other runs and the host Docker daemon.

### Source preservation

- [ ] **SRC-001 — Implement source provenance and existing-file preservation** — `pending`
  Implement the normative source-preservation rules: record the starting source tree, prevent changes to pre-existing items, allow new test/support files, and independently detect violations after execution.
  Dependencies: INT-001
  - [ ] A: Record a cryptographic source-tree fingerprint and Git HEAD where available.
  - [ ] B: Refuse to start when a Git source tree has staged, unstaged or untracked changes.
  - [ ] C: Prevent modification, replacement, deletion or renaming of pre-existing source files and directories.
  - [ ] D: Permit creation of new test and supporting files.
  - [ ] E: Independently compare the final source tree with the baseline and record exact discrepancies.
  - [ ] F: Handle non-Git source directories without requiring Git as a prerequisite.

## Completed work

No tasks have been signed off as complete in this tracker.

## Decisions and working rules

- project-status.json is the authoritative machine-readable implementation tracker.
- IMPLEMENTATION_STATUS.md is generated from project-status.json and must not be edited manually.
- prosaic-spec.md defines requirements; its later addenda/reconciliation sections must be considered when interpreting older sections.
- AI_WORKFLOW.md defines the collaboration and source-archive protocol.
- A task is complete only after its acceptance criteria have been individually verified and a human explicitly signs it off.
- After every substantive implementation or validation milestone, reconcile project-status.json, record evidence against existing acceptance criteria, and add newly discovered work before moving to the next task.
- SEC-001 defines OpenCode native edit-tool permissions, not a filesystem security boundary. Reviewer shell access remains allowed and can bypass those edit restrictions; agents operate on a disposable project copy.
- The coder's implementation report is a durable reviewer-facing evidence artifact; the structured coder status is a separate machine-readable orchestration signal. Neither substitutes for the other.
