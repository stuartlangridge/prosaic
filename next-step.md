# Prosaic: current workflow, outstanding problems and implementation plan

## 1. How to create a Prosaic project and test it

### Requirements

The current target environment is an Ubuntu host with:

- Docker Engine.
- Ollama running on the host.
- The required models already installed in Ollama.
- The Prosaic source checkout and its `bin/prosaic` launcher.

Prosaic uses locally hosted Ollama models exclusively. There is no cloud fallback.

### Build Prosaic

From the Prosaic source checkout:

```bash
cd ~/Scratch/prosaic
docker build -t prosaic:dev .
```

### Create a project

Create a directory in which to keep Prosaic projects, then create a new project:

```bash
mkdir -p ~/prosaic-projects
cd ~/prosaic-projects

~/Scratch/prosaic/bin/prosaic new myproj
cd myproj
```

This creates:

```text
myproj/
├── prosaic.json
├── settings.json
├── source/
├── worklog/
├── prompts/
│   ├── analyst.md
│   ├── coder.md
│   └── reviewer.md
└── scaffolding/
```

The directories have distinct purposes:

- `source/`: the working copy of the existing software project.
- `worklog/`: Prosaic's records of analysis, implementation, reviews and execution.
- `prompts/`: the three role instructions.
- `scaffolding/`: supporting templates and files.

The original project should remain separate. Copy or clone it into `source/`:

```bash
git clone <existing-project-repository> source
```

Alternatively, copy an existing local project into `source/`.

For the primary Prosaic use case, this should be an existing software project with little or no automated test coverage.

### Verify the project

```bash
~/Scratch/prosaic/bin/prosaic list
~/Scratch/prosaic/bin/prosaic verify
```

`list` shows the available role prompts.

`verify` checks the project configuration and directories, Docker connectivity and Ollama connectivity.

### Run the workflow

From the Prosaic project directory:

```bash
~/Scratch/prosaic/bin/prosaic run
```

No separate task description is required. The bundled prompts define the default workflow.

The iteration limits can be specified:

```bash
~/Scratch/prosaic/bin/prosaic run \
    --max-revisions 2 \
    --max-coder-iterations 3
```

The default limits are two reviewer revisions and three coder iterations per coder attempt.

**Important:** `prosaic runs create` is not the command for executing the workflow. It creates a persistent run-state record only. `prosaic run` is the user-facing execution command.

### Test Prosaic itself

From the Prosaic source checkout:

```bash
python3 -m unittest discover -s tests -v
```

The current baseline reported during development is 45 passing tests.

These unit tests establish that individual components and their simulated interactions work. They do not, by themselves, establish that the complete workflow works reliably with real local models.

### Test the actual use case

The meaningful end-to-end test is:

1. Create a fresh Prosaic project.
2. Put an existing application with no automated tests in `source/`.
3. Run `prosaic verify`.
4. Run `prosaic run`.
5. Confirm that the analyst produces a useful test plan.
6. Confirm that the coder creates automated tests for existing behaviour.
7. Confirm that the tests are executed and their actual results recorded.
8. Confirm that the reviewer independently evaluates the test suite.
9. Confirm that reviewer findings cause coder revisions.
10. Confirm that the run ends with an explicit, persisted outcome.

The primary deliverable should be a useful automated test suite, not new application features or modifications to production code.

---

## 2. Why it does not yet work reliably

There are two different questions: whether the individual components work, and whether a real autonomous run reliably completes the intended task.

### What already works

The following parts have been implemented and tested:

- Project creation and discovery.
- Project configuration and prompt loading.
- Host Docker and Ollama connectivity.
- Per-run private Docker networks.
- Per-run Ollama adapter containers.
- Rootless Docker-in-Docker with TLS.
- OpenCode running in its own container.
- OpenCode access to the independent inner Docker daemon.
- Model discovery and actual local inference.
- Managed runtime startup and cleanup.
- Persistent orchestration state.
- Analyst, coder and reviewer sequencing.
- Coder iteration state and limits.
- Reviewer verdict parsing.
- Reviewer revision cycles.
- Role-specific model, context and temperature settings.

The orchestration implementation is not merely a collection of disconnected state-machine functions: `runner.py` invokes the runtime and implements the role sequence. The CLI invokes this workflow through `prosaic run`.

The reported 45 passing unit tests are useful evidence of this progress.

### The immediate operational problem: lack of visible progress

The current `Runtime.execute_opencode()` uses:

```python
subprocess.run(
    command,
    capture_output=True,
    text=True,
    timeout=timeout,
    check=False,
)
```

This captures stdout and stderr until the OpenCode process finishes.

Only after completion does Prosaic write the corresponding log files.

Consequently, when a model takes a long time, there is no continuously updated execution log showing what it is doing.

This is particularly problematic for the analyst, which is deliberately intended to use a large-context reasoning model. A long analysis can be legitimate, including when the model needs CPU and system RAM offload.

A long-running process is not necessarily a stalled process. The current logging behaviour makes it difficult to distinguish the two.

### Agent permissions need attention

The current OpenCode configuration gives the analyst permission to edit `/doc/analysis.md` and denies shell execution. The coder can edit `/src` and `/doc` and run shell commands. The reviewer can run shell commands but cannot edit files.

However, the role configurations do not explicitly grant the three roles `read`, `glob` and `grep` permissions.

This should be made explicit and verified against OpenCode's permission behaviour. The analyst must be able to inspect the existing project without being allowed to modify it.

The absence of explicit read/search permissions is a potential obstacle to reliable unattended code inspection, not proof that every current run fails for that reason.

### Real-model execution remains insufficiently proven

The most important missing evidence is a repeatable, successful end-to-end run on a fresh project containing existing software with no tests.

A successful inference request or a successful component-level runtime test is not enough.

The workflow must demonstrate that the models actually perform the required roles, produce the expected artifacts, hand off correctly and complete the full review cycle.

---

## 3. Features Prosaic needs

### A. Reliable role-specific permissions

Each role needs permissions appropriate to its responsibilities.

| Role | Read/search | Edit | Shell |
|---|---|---|---|
| Analyst | Allow | Only `/doc/analysis.md` | Deny |
| Coder | Allow | `/src/**` and `/doc/**` | Allow |
| Reviewer | Allow | Deny | Allow |

All roles should remain unable to ask the developer questions or launch unneeded subagents.

The analyst must inspect the project but must not write tests or modify production code.

### B. Live execution and progress logging

Prosaic needs to stream OpenCode output while it is running.

The runtime should:

- Use `subprocess.Popen` rather than waiting for a completed `subprocess.run`.
- Drain stdout and stderr concurrently to avoid pipe deadlocks.
- Write both streams incrementally to their existing log files.
- Flush output as it arrives.
- Produce a separate, timestamped progress log.
- Preserve timeout handling and process cleanup.
- Preserve existing return values and iteration-specific log names.

The progress log should show useful visible information such as assistant messages, tool activity, errors and execution milestones.

It must not attempt to expose hidden model reasoning.

A progress file should be available while the analyst is still working, not only after it finishes.

### C. A dependable analyst phase

The analyst should:

- Inspect the existing codebase.
- Identify its architecture, technologies and observable behaviour.
- Identify existing tests and coverage gaps.
- Identify important edge cases and failure modes.
- Produce a prioritised test strategy.
- Define acceptance criteria and the evidence needed to demonstrate completion.
- Write the durable result to `/doc/analysis.md`.

It must not implement tests or change production code.

The existing analyst recovery mechanism should also be tested with real models, not just simulated executions.

### D. A dependable coder inner loop

The coder should:

1. Read the analyst's plan.
2. Implement the planned automated tests.
3. Run them using the project's actual build and test procedures.
4. Inspect the real output.
5. Diagnose failures.
6. Correct the tests or their setup as appropriate.
7. Repeat until ready for review or the iteration limit is reached.

It must not weaken acceptance criteria or remove tests simply to achieve a passing result.

Production-code changes should not be made merely to make tests pass.

### E. Independent reviewer outer loop

The reviewer should independently assess:

- The original analyst plan.
- The tests that were actually written.
- Coverage of important behaviours and edge cases.
- Assertion quality and reliability.
- Actual test execution evidence.
- The coder's implementation log.

It must produce an explicit approval or revisions-required verdict.

A revision must return to the coder, which must run its inner loop again before the next review.

The analyst should not need to repeat its strategic planning phase for ordinary reviewer revisions.

### F. Reliable evidence and run history

The worklog must preserve:

- The analyst's plan.
- Each coder iteration.
- Actual test commands and results.
- Reviewer reports and verdicts.
- Coder responses to review findings.
- Final approval or failure.
- Any exhausted iteration limits.

The final run status must distinguish approval, exhausted limits and execution failure.

A successful test command alone must not be treated as proof of a good test suite.

### G. Long-running and recoverable execution

Long-running analysis is acceptable.

Prosaic should provide:

- Useful progress visibility.
- Appropriate execution timeouts.
- Clear diagnostics when a process fails.
- Safe handling of interruption.
- Persistent run state.
- Reliable cleanup.
- Repeatable execution without arbitrary manual waiting.

It must not shorten analyst execution simply to make the workflow appear faster.

---

## 4. Work required, in implementation order

### 1. Fix and verify OpenCode permissions

- Add explicit read, glob and grep permissions to the three roles.
- Preserve the existing role-specific edit and shell restrictions.
- Test that the analyst can inspect the source and write only its permitted analysis artifact.
- Test that the coder can read and modify the project and execute commands.
- Test that the reviewer can inspect and execute tests without modifying files.

### 2. Implement incremental execution logging

- Replace the captured-output execution path with concurrent stdout/stderr streaming.
- Retain the existing stdout and stderr files.
- Add an incrementally written progress log.
- Preserve timeout behaviour and process cleanup.
- Preserve per-role and per-iteration log naming.
- Extend the existing runtime tests rather than replacing them.
- Test partial output, simultaneous streams, process completion and timeout behaviour.

### 3. Prove the analyst on a fresh existing project

Use a fixture containing an actual application but no automated tests.

Verify that:

- The analyst can inspect the project.
- It does not modify production files.
- It produces a useful `/doc/analysis.md`.
- The progress log updates while the model is working.
- A long-running analysis is distinguishable from a stalled process.

### 4. Prove the coder inner loop

Verify that:

- The coder follows the analyst's plan.
- It creates meaningful tests for existing behaviour.
- It executes the tests.
- It records actual results.
- It diagnoses and corrects failures.
- It respects the iteration limit.
- It does not silently weaken the analyst's acceptance criteria.

### 5. Prove independent reviewer assessment

Verify that:

- The reviewer inspects the actual source, tests and evidence.
- It produces a valid explicit verdict.
- Revisions-required returns control to the coder.
- The coder performs another inner loop before review.
- Approval ends the workflow correctly.
- Exhausted revision limits are recorded as exhaustion, not approval.

### 6. Complete end-to-end acceptance testing

Run the complete workflow repeatedly against fresh fixtures.

Test at least:

- A successful first-pass review.
- A review requiring revisions.
- Multiple coder iterations.
- Coder iteration exhaustion.
- Reviewer revision exhaustion.
- Analyst failure and recovery.
- Model or runtime failure.
- Interrupted execution and recovery.
- Cleanup after success and failure.

### 7. Establish reliability and concurrency

- Run multiple independent projects.
- Verify their networks, containers, volumes and logs remain isolated.
- Verify cleanup cannot remove another run's resources.
- Test long-running execution.
- Test Docker Compose compatibility through rootless DIND.
- Verify ownership and file permissions.
- Confirm that project data and worklogs survive cleanup.

### 8. Bring documentation into line with the implementation

The specification and README should describe the actual implemented state.

In particular:

- Distinguish unit-test success from real-model end-to-end success.
- Document the current `prosaic run` workflow and its options.
- Document the two independent feedback loops.
- Document role-specific model settings.
- Document progress and execution logs.
- Record which acceptance tests have genuinely passed.

The dashboard and future macOS portability can follow once the core workflow is reliable.

---

## Definition of done

Prosaic's primary purpose is achieved when a user can:

1. Create a project.
2. Put an existing, largely untested software project into `source/`.
3. Run `prosaic verify`.
4. Run `prosaic run`.
5. Allow the analyst to understand the existing project and produce a test plan.
6. Allow the coder to create and execute an automated test suite.
7. Allow the reviewer to independently evaluate its quality.
8. Allow the coder to address reviewer findings.
9. Receive an explicit final outcome supported by recorded evidence.

The original application should remain separate from the working copy, all inference should remain local, and the agent should operate inside its isolated execution environment.

**The next practical milestone is not another architectural redesign. It is to fix role permissions, add live progress logging, and then prove the complete analyst → coder → reviewer workflow on a fresh existing project with no tests.**
