# Prosaic

**Have a local AI write tests for or otherwise inspect an existing project safely.**

Prosaic is a local-first AI agent orchestrator designed primarily to retrofit automated test suites onto existing software projects, particularly projects that were developed with little or no automated testing.

It gives a locally hosted AI coding agent an isolated environment in which it can inspect a project, understand its behavior, write tests, execute them, and document its work, while keeping the AI agent away from other files on the host computer so that it can be allowed to make changes without individual approval.

Prosaic can also be used for other software development and code inspection tasks.
Its default workflow, however, is focused on understanding an existing project and building a useful test suite for it.

> **Status of this document:** Stage 1 consolidated normative specification, based on decisions agreed through 2026-12-20. This describes intended product behaviour, not a claim that every requirement is implemented. Implementation status is tracked separately.

## 1. Product purpose and scope

Prosaic is a local-first orchestrator for one opinionated, baked-in workflow: inspecting an existing software project and retrofitting a useful, maintainable automated test suite.

It is not initially a general-purpose coding agent, arbitrary workflow framework, or mechanism for defining unrelated multi-agent processes. The three roles and their orchestration are part of the product design. Project-specific customisation is provided by editing the project's copies of the role prompts.

The primary deliverable is an independent test suite that ordinary developers can run and maintain without Prosaic, OpenCode, Ollama, an LLM, or any other AI runtime. Prosaic is a one-time test-suite bootstrapper, not an ongoing test runner or AI maintenance service.

A useful suite may expose defects in the application. Prosaic's job is to test existing behaviour, not repair the application. A completed Prosaic workflow does not imply that the application's tests all pass.

## 2. Normative language

**MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT**, and **MAY** express requirements at their ordinary standards-documentation strength. A SHOULD-level requirement may be departed from only for a documented reason.

## 3. Operating principles

- **Local inference:** all model inference MUST use locally hosted Ollama models. Cloud inference, cloud-model fallback, remote inference APIs, and API-key-based model providers are out of scope.
- **Autonomy:** after a run starts, the workflow proceeds without approval prompts or questions to the developer between roles or stages. The developer may observe or cancel it.
- **Reliability and quality:** long-running analysis is acceptable. Reliability, test usefulness, and evidence quality take precedence over speed or throughput.
- **Source preservation:** no file that existed in `source/` at the beginning of a run may be modified, deleted, or renamed by any role.
- **Isolation:** agents receive only explicitly mounted project/run resources, not the host home directory, credentials, browser profiles, SSH material, host Docker socket, Prosaic installation, or unrelated host files.
- **Durability:** run state, role output, logs, evidence, and reports are persistent. A live dashboard is only a view of that record.
- **No silent scope drift:** the analyst's original plan and acceptance criteria remain authoritative throughout the run. Material scope changes require explicit recorded treatment; later roles may not quietly weaken or replace the plan.

## 4. Project workspace and source preparation

A Prosaic project is created with `prosaic new`. Each project contains its own metadata, settings, `source/`, worklog/run records, scaffolding, and copies of the three role prompts. The exact on-disk layout may evolve, but these responsibilities MUST remain distinct.

The developer populates `source/` by cloning a repository or copying a project. Prosaic operates on this supplied project copy, not the developer's live working checkout. The developer is responsible for choosing and preparing that copy.

### 4.1 Git source cleanliness

If `source/` is already a Git repository, Prosaic MUST refuse to start a new run if the repository has staged, unstaged, or untracked changes. The purpose is to avoid treating unfinished developer work as a pristine input snapshot. Any exceptions must be explicit, narrow, and documented; there is no general allowance for dirty source.

If `source/` is a clean Git repository, Prosaic MUST preserve its existing history and record its starting HEAD commit.

If `source/` is not a Git repository, Prosaic SHOULD initialise local Git control and create an initial commit representing the supplied pristine source, provided Git is available and the operation can be done safely. This is a recommended capability rather than a prerequisite for running Prosaic. Prosaic MUST NOT push to a remote. Git history supplements, but does not replace, the source-preservation safeguards.

### 4.2 Source baseline and immutable-existing-file rule

Before any agent runs, Prosaic MUST establish a baseline inventory of the existing source tree. It MUST record a cryptographic source-tree fingerprint and, where available, the Git HEAD.

All three roles MUST treat the source as append-only:
- They MAY create new files and directories.
- They MUST NOT modify, truncate, replace, delete, or rename any file or directory that existed at run start.
- They MUST NOT modify existing manifests, lockfiles, build/test configuration, documentation, CI configuration, application code, or existing tests.
- They MUST NOT evade the rule through symlinks, path traversal, alternate mounts, or indirect commands.

Prosaic MUST enforce this boundary through filesystem permissions or an equivalent technical control where practical, and MUST independently compare the source tree against its baseline after execution. The comparison is a second line of defence, not the sole protection.

If a pre-existing source item is changed or removed, Prosaic MUST record the exact discrepancy, mark the run as a source-preservation violation, and stop the workflow. It MUST NOT silently restore or conceal the change. The supplied source is already a separate project copy, so the developer's original checkout remains outside the agent workspace.

New files may include test files, test-specific configuration, helper scripts, dependency/setup documentation, examples, and other additions needed to make the suite independently runnable. Because existing manifests cannot be edited, Prosaic must work within that constraint and document cases where project-native integration would normally require changing an existing file.

### 4.3 Multiple projects and repeated runs

A run examines only the current source snapshot and its own run-specific records. It MUST NOT read, reuse, or depend on artefacts from earlier runs in the same project.

Developers are strongly advised to create a **new Prosaic project** when they want to run Prosaic again against a changed source tree. Reusing the same project is permitted, but historical run records then describe earlier source snapshots and may be confusing. Prosaic SHOULD warn about this risk; it MUST NOT silently import earlier tests, plans, or notes into a new run.

Each run records the source-tree fingerprint, Git HEAD if available, cleanliness result, project identity, and timestamps so its findings can be associated with the exact source snapshot analysed.

## 5. The three-role workflow

There is exactly one built-in workflow in the initial product: Analyst → Coder → Reviewer, with two distinct feedback loops. Each role has its own project-local prompt and model settings.

### 5.1 Analyst: one-time strategic investigation

The analyst runs once per run. It is a powerful, slower, broad-reasoning role with a large context window. It may inspect the project in parts, make multiple passes, revisit earlier findings, keep durable intermediate notes, and consolidate its conclusions. There is no fixed analyst iteration count. General process timeouts, cancellation, and resource safeguards still apply.

The analyst must make a comprehensive, coherent, actionable plan that allows the coder to implement tests without redoing the entire strategic investigation. It should:
- Map the project structure, architecture, languages, frameworks, components, and execution paths.
- Identify observable behaviours, important modules/APIs/user journeys, edge cases, failure modes, and risks.
- Discover and assess existing tests, their conventions, apparent quality, strengths, duplication, and coverage gaps.
- Prioritise what should be tested and explain why.
- Choose appropriate test levels, frameworks/tools, fixtures, test data, and assertions.
- Identify external application-service dependencies and plan mocks, fakes, local substitutes, or document genuinely untestable gaps.
- Determine environment preparation, build/install/run steps, and safe test execution procedures.
- Identify defects, ambiguities, unknowns, and conflicts between documented intent and observed behaviour.
- Produce explicit coder acceptance criteria and the evidence needed to demonstrate them.
- Explain limitations caused by the prohibition on modifying pre-existing source files.

The analyst MUST distinguish observed behaviour from documented intent. It MUST report conflicts and uncertainty rather than silently choosing one interpretation.

The analyst MAY reject a project before coding only when it cannot produce a sufficiently reliable, feasible plan within the constraints. It SHOULD lean strongly towards acceptance: difficult or poorly engineered projects are often precisely those that need tests. A rejection report MUST identify specific obstacles, unmet constraints, and practical changes the developer could make to enable a future run. Generic statements such as “too complicated” are insufficient.

The analyst writes a durable plan and supporting notes in the run worklog. It does not implement tests and cannot modify `source/`.

### 5.2 Coder: implementation and inner self-test loop

The coder is a smaller, faster, code-oriented model. It implements the analyst's plan and uses the plan as its authoritative specification. It may inspect relevant source as needed, but is not expected to repeat the analyst's whole-project investigation.

The coder inner loop is:
1. Read the analyst plan and relevant project material.
2. Implement the planned tests and new supporting files.
3. Build/install/configure the test environment as needed.
4. Run tests and inspect actual output.
5. Diagnose failures, classify them, make appropriate corrections, and rerun.
6. Repeat until its completion conditions are met or its configured iteration limit is reached.
7. Record commands, results, changes, and unresolved issues.

The coder MUST NOT change existing application behaviour or production code to make tests pass. It MUST NOT weaken or delete meaningful tests merely to obtain a green result.

The coder MUST distinguish:
- **Test implementation/setup failures:** fix the tests or their setup.
- **Application behaviour failures:** preserve tests that accurately expose the defect; do not change the application or weaken the test.
- **Environment failures:** resolve where feasible, otherwise document.
- **Uncertain results:** investigate; if uncertainty cannot be resolved, report it rather than guess.

If the coder discovers a material flaw that makes the analyst's plan impossible, contradictory, or unimplementable within the agreed constraints, it MUST report the issue and abort the run. There is deliberately no coder-to-analyst feedback loop. The coder MUST NOT silently reinterpret, omit, or replace the analyst's plan.

### 5.3 Reviewer: independent assessment and outer revision loop

The reviewer MUST be a genuinely independent model from the coder, using a different model family and preferably a different developer/training lineage. It evaluates the actual tests, source, plan, and execution evidence—not merely the coder's account.

Review covers at least:
- Completeness against the analyst's original plan and acceptance criteria.
- Whether tests exercise meaningful behaviours and edge cases.
- Whether assertions detect regressions rather than merely mirror implementation details.
- False positives, false confidence, missing assertions, brittleness, nondeterminism, and flaky behaviour.
- Maintainability, clarity, unnecessary complexity, and fit with project conventions.
- Repeatability and independence from Prosaic/LLM runtime.
- Test setup, execution instructions, CI usability, result reporting, and documented dependencies.
- External-service isolation and credential requirements.
- Preservation of all pre-existing source files.
- Gaps, limitations, and quality improvements worth making.

The reviewer may request additions, rewrites, or removals of newly created tests and support files. It MUST NOT require changes to pre-existing source files or redefine the analyst's acceptance criteria. It may identify a deficiency or proposed scope change, but any change to agreed scope must be explicitly recorded rather than silently adopted.

The reviewer produces an explicit verdict:
- **Approved:** the suite satisfies the plan and review standard; further revisions are unlikely to materially improve it within constraints.
- **Revisions required:** actionable deficiencies remain; return findings to the coder.
- **Unable to assess / blocked:** evidence or environment is insufficient for a defensible verdict.

The outer loop sends actionable reviewer feedback to the coder. The coder runs its inner loop again before the reviewer assesses the revision. The analyst is not rerun for ordinary revisions.

Approval is a pragmatic quality judgement, not a claim of perfection and not a requirement that all application tests pass. A suite that exposes genuine application defects may be approved.

### 5.4 Independent iteration limits

Coder inner-loop and reviewer outer-loop limits are independent configurable safeguards with sensible defaults. They are not targets. Reaching a limit MUST be recorded as exhaustion/incomplete, never as approval. Repeated unproductive changes or lack of meaningful progress should be recognised and reported.

Infrastructure retries do not consume coder or reviewer iterations. The analyst has no fixed iteration count.

## 6. Test execution, dependencies, and external services

Prosaic SHOULD use the project's existing ecosystem, dependencies, tools, and conventions where possible.

It MAY create virtual environments, install packages and other software, download dependencies from package repositories, compile/build the project, start local services, and use nested Docker containers. Package/software distribution network access is allowed.

The restriction on external services concerns the application's runtime dependencies, not package repositories. Initial-version test suites SHOULD run without live third-party application services, real user accounts, production data, or external application credentials. Where the application depends on a service such as an identity provider, payment service, or hosted API, the analyst should plan mocks, fakes, or local substitutes.

If a behaviour cannot be meaningfully tested without a live service or credentials, the analyst must document that gap and the reviewer must ensure it is visible in the final report.

There is no container-level network isolation requirement in the initial version. This is a deliberate practical compromise, particularly given nested Docker-in-Docker complexity. Prosaic should guide agents towards local-only tests and avoid live application-service calls, but MUST NOT claim a hard technical guarantee that network access is blocked. Strong network enforcement is a possible future enhancement.

## 7. Deliverable requirements

The deliverable is a durable, independently usable test suite added to the source tree, together with new supporting files as needed. It MUST NOT require Prosaic, OpenCode, Ollama, an LLM, or any AI runtime to execute or maintain.

It should follow the project's ecosystem and conventions as closely as possible without editing pre-existing files. It must provide understandable commands and results, distinguishing passed tests, failed tests, tests that could not run, and behaviours not covered. New dependencies and setup requirements must be documented.

Where supported by the project's tools, the suite SHOULD provide:
- Coverage reports.
- Machine-readable test results.
- CI-compatible output formats.
- A way to compare coverage with a recorded baseline and detect coverage reductions or new code without tests.

Coverage is a useful metric, not proof of test quality. Prosaic MUST NOT impose a universal percentage threshold such as 90%.

Prosaic provides a CI-ready suite and documentation, not CI pipeline integration or project policy. It MUST NOT edit existing CI configuration. It MAY add new examples or configuration files and explain how maintainers can integrate the suite, choose thresholds, and add gates.

A future “what to do next” document identifying recommended application fixes is a low-priority enhancement, not an initial acceptance requirement. Defects and limitations discovered during a run must nevertheless be documented sufficiently for developers to act on them.

## 8. Models and configuration

Prosaic makes opinionated bundled model choices per role. It does not inspect the installed Ollama inventory to choose whichever model happens to be available. `prosaic new` copies bundled prompt files with recommended model identifiers. `verify` and/or run preflight must report clearly when a configured model is not installed. There is no automatic substitution or fallback.

All models are local Ollama models. Model identifiers, context length, and generation settings are configurable per role through that role's project-local prompt YAML front matter. Project prompts are copied on project creation; editing one project must not affect bundled templates or any other project.

Model-selection requirements:
- **Analyst:** prioritise broad reasoning, whole-codebase understanding, and large context. It may exceed 12 GB VRAM and use system RAM/CPU offload; slowness is acceptable.
- **Coder:** prioritise coding/tool competence and instruction following, while fitting model weights, working context/KV cache, and runtime overhead in the user's NVIDIA RTX 5070 12 GB VRAM for normal operation. CPU offload is not suitable for routine coder work.
- **Reviewer:** fit the same 12 GB VRAM operating constraint and be genuinely different in model family from the coder; preferably a different developer/training lineage. A different quantisation or size of the same family is not sufficient diversity. If a user override selects the same family, configuration may allow it but Prosaic should warn that independence is reduced.

Bundled model IDs and their rationale require current, evidence-based selection. No particular candidate is approved by this Stage 1 specification. The selection must consider actual Ollama identifiers, model size, context/KV-cache memory, practical VRAM fit, coding/review performance, and family independence. Prosaic must not alter host Ollama configuration.

## 9. Prompt customisation and orchestration boundary

Each Prosaic project has its own copies of `analyst.md`, `coder.md`, and `reviewer.md`. Developers may customise role instructions, analysis approach, coding guidance, review criteria, and role model settings for that project.

Prosaic retains control of orchestration and security contracts. Prompt edits MUST NOT override:
- Filesystem boundaries and source-preservation rules.
- Role responsibilities and permitted handoffs.
- Analyst-once rule and the two-loop workflow.
- Iteration limits and run-state transitions.
- Local-only inference.
- Persistent evidence and outcome recording.
- Cancellation, retry, and resource-cleanup behaviour.

The application should make this distinction clear in documentation and, where practical, in how prompts/configuration are composed.

## 10. Runtime architecture and isolation

The current architecture uses a trusted Prosaic container, a per-run OpenCode container, a Prosaic-managed Ollama compatibility adapter, and an independent rootless Docker-in-Docker daemon for builds/tests. This separation remains the intended architecture unless a later explicit decision changes it.

- Only the trusted Prosaic component may receive host Docker socket access.
- OpenCode MUST NOT receive the host Docker socket or equivalent host Docker control.
- OpenCode MUST NOT receive host home, SSH keys, browser profiles, credentials, Prosaic installation/configuration, or arbitrary host filesystem access.
- OpenCode sees the supplied source and run worklog through explicit mounts (currently `/src` and `/doc`).
- The adapter is per-run, private-network-only, not host-published, and connects to host Ollama.
- Rootless DIND is per-run, independent of host Docker, and exposed to OpenCode over TLS.
- Per-run resources must be uniquely labelled/named and cleanup must target only resources owned by that run.
- Host Docker daemon configuration must not need modification.
- Isolation primarily contains accidental mistakes and limits filesystem visibility; it is not a guarantee against sophisticated container/kernel exploits.

The Prosaic trusted container may control host Docker. This does not justify passing that capability into OpenCode or its nested containers.

## 11. Run records, logs, dashboard, and reports

### 11.1 Persistent record is authoritative

Every run has a durable, structured record. It records identity, source provenance, configuration/model choices, current and completed stages, role attempts and iterations, transitions, retries, failures, cancellation, artefact references, test commands/results, reviewer verdicts, and final outcome.

Agent output, tool activity, stage transitions, errors, runtime diagnostics, and relevant execution events are retained in persistent per-run logs. Logs must be useful for diagnosing what happened after success, failure, interruption, or cancellation. Sensitive credentials, private keys, and unnecessary prompt contents must not be exposed. The system must not claim to expose hidden model reasoning.

The run record, not the terminal dashboard, is the authoritative history.

### 11.2 Terminal dashboard

The initial dashboard is a text-based terminal live view attached to `prosaic run`. It is not a web application. It reads the persistent run record/logs and presents a conveniently arranged live view. It is ephemeral: it may disappear, be redrawn, or be disabled without losing any record.

It should expose useful available information, including current stage/role, recent activity, tool calls, progress/liveness, elapsed time, retries, iteration counts, and context-window usage/remaining. Context information MUST be measured when available, estimated only when clearly labelled as an estimate, and otherwise explicitly shown as unavailable. It must never invent figures.

A headless/non-interactive mode MUST be available (initially a `--no-dashboard` option is acceptable). It performs the same workflow and records the same information without a live dashboard, suitable for scripts and unattended execution.

### 11.3 Final report

Every run produces a durable human-readable report, including:
- Whether the workflow completed, was approved, was incomplete, failed, was cancelled, or was blocked.
- Summary and location of the suite and new supporting files.
- Independent setup and test execution instructions.
- Test results, distinguishing application defects from test/setup/environment failures.
- Coverage and machine-readable results where available.
- Known gaps, untested behaviours, external dependencies, and limitations.
- Reviewer findings and unresolved recommendations.
- Source fingerprint and Git HEAD where available.
- Iteration/retry exhaustion and any other incomplete conditions.

Incomplete runs must retain a clearly marked interim/final report and must never be presented as a completed deliverable.

### 11.4 Retention

Run history is retained indefinitely by default. Prosaic MUST NOT automatically clean up old run directories, logs, plans, intermediate notes, or reports. Developers may explicitly remove old runs themselves. This preserves existing project behaviour.

## 12. Run lifecycle, resume, retry, cancellation, and concurrency

### 12.1 New run

`prosaic run` always creates a new, independent run with a new run ID and new run record. It MUST NOT silently resume, overwrite, or reuse an earlier run.

A run does not inspect prior run artefacts, even when they exist in the same Prosaic project.

### 12.2 Resume

`prosaic resume` resumes an interrupted or incomplete run.
- With no argument, it resumes the most recent resumable run.
- It also accepts an explicit run ID to select an older run.
- It reports clearly if no resumable run exists.
- It refuses to resume a run that completed successfully.

The run record must contain sufficient state to identify the last completed stage, current role/iteration, and remaining work, and to decide whether resumption is safe. Resume must not blindly repeat completed stages or overwrite useful artefacts.

If interruption occurs while a model is generating a response, the initial implementation restarts that role's current iteration from its beginning. It does not attempt to continue a partial model response. Completed work and durable notes from that iteration are preserved and made available to the restarted iteration. The interruption/restart is recorded. Resumption must not rerun already completed earlier stages or iterations.

### 12.3 Transient failure retries

Prosaic automatically retries transient infrastructure failures, using small, sensible, configurable retry limits and appropriate delays. Examples include temporary Ollama unavailability, dropped connections, and unexpected OpenCode process exits.

Persistent infrastructure failure stops the run after the retry limit, preserves all work and state, and leaves the run resumable where safe.

Substantive agent/workflow failures are not blindly retried as if they were transient infrastructure failures. Retry budgets are independent of coder/reviewer iteration budgets. Runtime readiness checks also use bounded retries and actionable layer-specific diagnostics.

### 12.4 Cancellation and signals

The developer may cancel a run, including with Ctrl-C or an appropriate termination signal. Prosaic must:
1. Stop the active agent/OpenCode process.
2. Stop and clean up containers and other resources owned by that run, including nested DIND resources where possible.
3. Preserve completed work, intermediate artefacts, logs, and run state.
4. Record cancellation and the exact execution state.
5. Mark the run resumable when safe.

Cleanup must be strictly scoped to resources owned by the run; it must never stop unrelated processes or containers. If Prosaic is killed abruptly and cannot clean up, resume must detect and reconcile leftover run resources before restarting the interrupted iteration.

### 12.5 One active run per project

Only one active run per Prosaic project is allowed. A new run must be refused while another is active. The same run must not be resumed by two processes simultaneously. Completed and interrupted historical runs may coexist.

This requires robust locking and stale-lock handling. A stale lock must not permanently block the project, but Prosaic must verify that the owning process is no longer active before clearing it.

Different Prosaic projects may run independently, subject to resource availability and per-run isolation.

## 13. Outcomes and completion semantics

The system must distinguish at least:
- Successful workflow completion with reviewer approval.
- Reviewer revisions still required / reviewer limit exhausted.
- Coder iteration limit exhausted.
- Analyst rejection.
- Coder finding plan infeasible.
- Infrastructure failure after retries.
- Agent/workflow failure.
- Source-preservation violation.
- Cancellation.
- Interrupted/incomplete run.
- Reviewer unable to assess / blocked.

A completed workflow is not synonymous with passing application tests. A non-green test run may be a valuable successful outcome if it accurately exposes application defects and the reviewer approves the suite. Conversely, green tests do not prove the suite is complete or good.

A run is not complete merely because a process exits successfully. Approval requires a defensible reviewer verdict against the original analyst plan and available evidence.

## 14. CLI and user interaction

The existing commands such as `prosaic new`, `prosaic list`, and `prosaic verify` remain part of the CLI.

The primary execution command is `prosaic run`, which creates a new run. It supports configured coder/reviewer iteration limits and headless execution.

`prosaic resume [RUN_ID]` resumes the most recent resumable run or the specified run.

The workflow is autonomous after invocation. It must not ask the developer to answer project-specific questions between roles. The CLI should provide clear preflight failures, progress visibility, cancellation, and actionable final status/exit codes.

## 15. Acceptance criteria for the product

The initial product is acceptable when a real invocation can:
1. Validate a Prosaic project and its independent role prompts.
2. Validate source cleanliness when source is a Git repository.
3. Record a source fingerprint and Git HEAD where available.
4. Establish and enforce the immutable-existing-source-file boundary.
5. Create a new persistent run record for every `prosaic run`.
6. Execute the analyst once and produce a comprehensive, actionable test plan.
7. Execute the coder inner implementation/self-test loop within its limit.
8. Execute independent reviewer assessment and coder/reviewer outer revisions within their limit.
9. Preserve the analyst's original acceptance criteria throughout.
10. Create a useful, maintainable, independently runnable test suite, including when some tests already exist.
11. Avoid live application-service dependencies and credentials in the initial target suite, documenting exceptions.
12. Retain role outputs, tool activity, logs, test evidence, transitions, retries, and final report.
13. Provide a terminal dashboard over the persistent record and a headless mode.
14. Support `prosaic resume`, including restart of an interrupted current iteration.
15. Retry transient infrastructure failures within bounded independent limits.
16. Support cancellation and safe resource cleanup.
17. Prevent concurrent runs/resumes within one project and isolate resources between projects.
18. Retain old runs indefinitely by default.
19. Preserve all pre-existing source files and report any violation.
20. Produce a final report that distinguishes suite quality/workflow outcome from application test pass/fail.

## 16. Explicitly deferred or not promised in this version

- Continuing a partially generated model response rather than restarting its current iteration.
- Container-level network isolation / hard enforcement against live application-service access.
- A mode that uses live application services or real external credentials.
- Arbitrary user-defined workflows or general-purpose coding-agent operation.
- Automatic model selection based on installed Ollama models, or automatic model substitution.
- A universal coverage percentage threshold.
- Automatic CI pipeline editing/integration.
- Ongoing AI maintenance of the generated test suite.
- Automatic deletion/retention policies for old runs.
- macOS support until separately evaluated and prioritised.
- A separate application-fix/“what to do next” remediation document as a required deliverable.

## 17. Decisions still requiring later specification work

This Stage 1 document deliberately leaves some implementation/interface details open:
- Exact run-record schema and event/log format.
- Exact dashboard layout and key bindings.
- Exact CLI syntax for configurable retry budgets and reviewer revision limits.
- Exact exit-code mapping for every terminal outcome.
- Exact file/directory names for all run artefacts.
- Final role-specific bundled Ollama model IDs and model-selection evidence.
- Detailed source fingerprint algorithm and treatment of ignored/generated files.
- Exact strategy for safe Git initialisation when source is not a repository.
- Exact technical implementation of source write protection and post-run comparison.
- Resume behaviour when an interrupted run has ambiguous or corrupt state.
- Precise definition and implementation of stale-lock ownership checks.
