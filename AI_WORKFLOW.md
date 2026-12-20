# AI_WORKFLOW.md — Prosaic development and session-continuity protocol

This document tells an AI assistant how to work on Prosaic across separate
sessions. Follow it before proposing or making implementation changes.

## 1. Project purpose

Prosaic is a local-first system for inspecting an existing codebase and
retrofitting a comprehensive automated test suite. It orchestrates local
models through OpenCode and Ollama in three roles:

1. Analyst: inspects the project and creates the durable test plan.
2. Coder: implements tests and runs its own implementation/self-test loop.
3. Reviewer: independently assesses the work and can send actionable findings
   back to the coder.

There are two distinct loops: the coder's inner implementation/testing loop
and the reviewer's outer independent review/revision loop. The analyst runs
once; its original acceptance criteria remain authoritative.

The agent environment is isolated from the host filesystem and uses its own
rootless Docker-in-Docker environment for building/testing project software.

## 2. Required session-start procedure

At the start of every session:

1. Read this file.
2. Obtain the latest source-archive URL from the user. Do not assume a URL
   from an earlier session is still current.
3. Fetch exactly the URL the user supplied. Do not search the web for other
   copies or guess a replacement URL.
4. If that exact archive cannot be fetched, stop and tell the user. Do not
   continue from a stale archive.
5. Read `date_published` and the `lengths` manifest. Confirm that every
   manifest file is present and that the archive's file contents agree with
   the publisher's length convention. Inspect `publish.py` if the convention
   is unclear; do not silently assume bytes versus characters.
6. Read `prosaic-spec.md` in full, including all later addenda and
   reconciliation sections. Later normative addenda can supersede older
   statements.
7. Read `project-status.json` in full. This is the authoritative task state.
8. Read `IMPLEMENTATION_STATUS.md` as the generated human-readable view, and
   check that it agrees with the JSON.
9. Inspect relevant source and tests before deciding that a task is still
   outstanding or already complete.
10. Read `README.md` when changing user-facing usage or installation.

Do not treat conversation history, a previous assistant's summary, or an old
`next-step.md` as authoritative project state.

## 3. Documentation authority

The project files have distinct responsibilities:

- `prosaic-spec.md`: normative product and architecture requirements. Read
  later addenda and reconciliation sections; do not rely only on early
  sections.
- `project-status.json`: sole authoritative record of task IDs, task status,
  dependencies, acceptance criteria, verification evidence, completion
  commits, and sign-off.
- `IMPLEMENTATION_STATUS.md`: generated report from `project-status.json`.
  Never edit it by hand.
- `AI_WORKFLOW.md`: this collaboration and continuity protocol.
- `README.md`: installation, configuration, and user-facing operation.

Do not maintain a second independent "next task" document. The current next
task is recorded in `project-status.json` and rendered into
`IMPLEMENTATION_STATUS.md`.

## 4. Task lifecycle

Use stable task IDs. Never reuse an ID, including for abandoned or deferred
work. New tasks are added to `project-status.json` with unique IDs,
categories, priorities, descriptions, acceptance criteria, and dependencies.

The status utility is:

    python tools/project_status.py

Useful commands:

    python tools/project_status.py list
    python tools/project_status.py show SEC-001
    python tools/project_status.py next
    python tools/project_status.py start SEC-001
    python tools/project_status.py verify SEC-001 --criterion A --evidence "..."
    python tools/project_status.py block SEC-001 --reason "..."
    python tools/project_status.py unblock SEC-001
    python tools/project_status.py complete SEC-001 --commit <hash> --signoff "..."
    python tools/project_status.py render
    python tools/project_status.py check

A task is not complete merely because code has been written, a test command
passes, or an assistant says it is finished. Each acceptance criterion must
be checked and have evidence recorded. Completion also requires an explicit
human sign-off and a Git commit containing the implementation being signed
off. The utility enforces these recorded prerequisites; it does not judge
whether the evidence is substantively adequate.

If acceptance criteria change, edit the JSON deliberately and explain why in
the task description or decisions. Do not silently weaken criteria to make a
task pass.

Dependencies must be completed before dependent tasks are started or signed
off. If a dependency is no longer appropriate, revise the dependency list
explicitly rather than bypassing the check.

## 5. Standard implementation cycle

For each task:

1. Read its full record with `show`.
2. Inspect current source, tests, specification requirements, and relevant
   history in the archive.
3. Confirm the task is still valid and has not already been implemented.
4. Mark it in progress with `start`.
5. Make the smallest coherent implementation and test changes.
6. Run relevant focused tests, then broader tests when appropriate.
7. Report exact commands and actual outcomes. Distinguish unit tests,
   integration tests, Docker tests, and real-model tests.
8. Review the diff for unintended changes and security regressions.
9. Present the result and evidence to the user for sign-off.
10. Once the implementation has been committed, record evidence for each
    acceptance criterion using `verify`.
11. Run `complete` with the implementation commit hash and explicit sign-off.
12. Commit the status JSON and regenerated Markdown as a follow-up bookkeeping
    commit. This commit records the implementation commit it refers to.
13. Run `python tools/project_status.py check` and the relevant status tests.
14. Publish a fresh source archive only after all intended commits are made.
15. Give the user the new archive URL and a concise handover.

The implementation commit and status-bookkeeping commit are deliberately
separate: the completion record needs to cite an existing implementation
commit. Both commits must be present in the published archive.

## 6. Working with the source archive and local checkout

The source archive is a read-only snapshot for inspection. The assistant
cannot assume it can write to the user's local checkout.

When proposing source changes, provide one of:

- a unified diff with clear paths and application instructions; or
- complete contents for new or replaced files, plus exact shell commands.

Do not claim to have modified, tested, committed, or published the user's
local checkout unless a tool actually performed that operation and reported
success.

Before applying a patch, the user should ensure the local checkout corresponds
to the archive snapshot or identify any newer local changes. Never overwrite
newer local work with an older archive-derived file.

After the user applies changes, ask for or provide commands to run the tests.
If the user reports a newer archive URL, treat it as a new authoritative
snapshot and re-inspect affected files before continuing.

The publisher's `lengths` convention must be established from the actual
publisher implementation. Do not change archive format or length semantics
as part of unrelated work. Adding a Git commit field to archive metadata is a
separate, explicit enhancement, not an assumed existing capability.

## 7. Evidence and truthful status

Keep these concepts distinct:

- Implemented: source code exists.
- Unit tested: focused automated tests exercise it.
- Integration tested: components were exercised together.
- Real-model tested: actual local Ollama inference was used.
- End-to-end tested: a complete Prosaic run exercised the intended workflow.
- Accepted: the user has signed off against the task's acceptance criteria.

A passing test count is meaningful only with the command, environment, and
date/context. Do not repeat historical test counts as current results.
Do not claim a Docker or Ollama test was run unless it actually was.

## 8. Session handover

At the end of each session, provide a compact handover containing:

- Source archive URL and `date_published` used.
- Latest known Git commit(s), if supplied by the user.
- Task IDs started, verified, completed, blocked, or deferred.
- Exact test commands and results obtained in the session.
- Current next task as reported by `python tools/project_status.py next`.
- Unresolved questions or environmental prerequisites.
- Whether the status JSON/Markdown were committed and whether a new archive
  was published.

A new session must still follow the session-start procedure; the handover is
a convenience, not a substitute for the source archive and status files.

## 9. Scope discipline

Prioritise the core purpose: reliable, isolated test-suite retrofitting.
Do not expand dashboard, portability, or other secondary work ahead of core
workflow correctness unless the specification or user explicitly reprioritises
it.

Preserve the isolation architecture. In particular, OpenCode must not receive
the host Docker socket, host home directory, credentials, or unrelated host
files. Prosaic's trusted host-side container may manage Docker; the agent's
inner Docker daemon must remain independent.

When uncertain whether a requirement is normative, implemented, or verified,
state the uncertainty and inspect the source. Do not invent completion.
