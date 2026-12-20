# Prosaic — Stage 1 decision record

**Purpose:** durable record of product decisions agreed in the specification discussion through 2026-12-20. The normative consolidated requirements are in `prosaic-spec.md`; this file preserves the decision rationale and key qualifications for later stages.

## Product scope
- Prosaic is primarily a local-first test-suite retrofit tool for existing software.
- Initial product has exactly one baked-in three-role workflow. It is not a general-purpose coding agent or arbitrary workflow framework.
- Customisation is through project-local role prompt files.
- It is a one-time bootstrapper. The resulting suite must run without Prosaic or AI.

## Roles and loops
- Analyst runs once; broad, deep, iterative investigation; no fixed iteration cap. It produces authoritative plan and acceptance criteria.
- Coder is a smaller/faster coding role with an inner implementation/self-test loop.
- Reviewer is independent and returns actionable feedback to coder in an outer review/revision loop.
- No coder-to-analyst feedback loop. If coder finds a material plan impossibility/contradiction, it reports and aborts.
- Original analyst criteria remain authoritative. Reviewer can suggest improvements but cannot silently redefine scope or demand edits to existing files.
- Coder/reviewer limits are independent, configurable safeguards. Exhaustion is incomplete, never approval.
- The workflow is autonomous after start; no approval prompts or detailed questions between stages.
- Analyst may reject only for specific, evidenced infeasibility and should favour finding a workable plan.
- A successful workflow need not mean application tests pass. Accurate tests exposing application bugs are valuable.

## Source and safety
- Developer prepares a Prosaic project and puts a copy/clone of the source into `source/`; Prosaic does not work in the developer's live checkout.
- No pre-existing file in `source/` may be modified, deleted, or renamed. New test and support files are allowed.
- Git source must be clean before a new run (no staged, unstaged, or untracked changes). Existing clean Git history is retained.
- For non-Git source, Prosaic SHOULD initialise local Git and commit pristine input if safely possible. Git support is not a hard prerequisite; never push.
- Establish a source-tree fingerprint and record Git HEAD where available.
- Enforce source preservation technically where possible and verify it again afterwards. If violated, record exact discrepancy and stop; do not silently restore.
- Existing tests are in scope: analyst inspects their quality and gaps; coder adds complementary files without altering existing tests/configuration.

## Test environment and external services
- Existing ecosystem/tooling should be reused where possible.
- Installing packages/software, building, compiling, creating virtual environments, starting local services, and nested Docker are allowed.
- Initial test suite should not rely on live application services, real accounts, production data, or external credentials. Use mocks/fakes/local substitutes where practical.
- Package repositories/software distribution network access is allowed.
- No container-level network isolation in initial version; this is a pragmatic compromise, not a hard offline guarantee.
- If a behaviour cannot be tested without live services/credentials, document the gap.

## Deliverable and CI
- Durable, maintainable suite for ordinary developers, independent of Prosaic/OpenCode/Ollama/LLM.
- Document setup and execution; report pass/fail/not-runnable/uncovered.
- Coverage, machine-readable results, CI-compatible formats, and baseline comparisons are useful where supported.
- No universal coverage threshold.
- Prosaic supplies a CI-ready suite and guidance but does not edit existing CI files or integrate CI policy.
- “What to do next” application remediation document is a future/low-priority enhancement, not initial requirement.

## Models and prompts
- Opinionated bundled local Ollama model defaults per role; do not inspect local inventory to choose defaults; no automatic fallback/substitution. Verify/run preflight reports missing model.
- Analyst may be large and CPU/system-RAM offloaded.
- Coder and reviewer must fit weights + context/KV cache + runtime in RTX 5070 12 GB VRAM for normal use; CPU offload not acceptable for routine work.
- Reviewer must be different model family from coder, preferably different developer/training lineage. Same-family override may be allowed with warning.
- Exact model choices still require current research; earlier speculative model suggestions were not accepted.
- Project-local copies of prompts are the right existing design. Editing one project does not affect another.
- Role prose/model settings are customisable; Prosaic-controlled security/orchestration contracts are not.

## Run lifecycle and observability
- Terminal dashboard only; no web app. Dashboard is an ephemeral live view over the persistent run record, not the record itself.
- Persistent logs include agent output, tool activity, transitions, retries, errors, and diagnostics. Do not expose hidden reasoning or secrets.
- Headless mode for scripts/unattended execution, with same durable records.
- `prosaic run` always creates a new independent run.
- `prosaic resume` resumes most recent resumable run by default or a specified run ID. It must not resume successful completed runs.
- If interrupted during model generation, restart that role's current iteration from its beginning; preserve completed work/notes. Partial-response continuation is deferred.
- Automatically retry transient infrastructure failures with small, sensible configurable limits. Keep retries separate from coder/reviewer iteration budgets. Do not blindly retry substantive agent failures.
- Ctrl-C/termination cancels cleanly, stops run-owned resources, preserves work and records cancellation; resumable when safe.
- Abrupt-kill recovery reconciles leftover resources before restarting iteration.
- Only one active run per Prosaic project; no concurrent resume of same run. Different projects can run independently.
- Keep all run history indefinitely; no automatic cleanup. Developers clean up explicitly.
- Re-running on changed source in the same project is discouraged; recommend a new Prosaic project. It remains allowed. New runs never inspect or reuse previous run artefacts.
- Every run produces a report, including for incomplete runs.

## Implementation and documentation workflow
- The updated spec describes intended product, not current implementation.
- Implementation status must be based on source inspection and tests, not assumed from old prose.
- Existing `project-status.json` remains authoritative; `IMPLEMENTATION_STATUS.md` is generated from it.
- Do not mark requirements complete without per-criterion evidence and explicit user sign-off.
- Stage 1 is a first consolidation. Further questions and refinements continue after these files are incorporated.
