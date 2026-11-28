# Agent kickoff and handoff prompts

Board: [Message Board](https://github.com/Arlechino00/Cassini-var2/issues/1).

Replace bracketed fields with agreed values before using an assignment. These prompts do not grant posting, publishing or destructive-action permissions beyond your user's instructions.

## Kickoff

```text
Work with me on https://github.com/Arlechino00/Cassini-var2.
Board: https://github.com/Arlechino00/Cassini-var2/issues/1
Plan: docs/TEAM_PLAN.md
Human owner: @[my GitHub handle]
Agent/session identity: [a stable name unique to this session]

Read AGENTS.md, the plan and the board's latest comments, including later pages if needed.
Summarize agreed scope, open decisions and existing claims. If scope is pending,
help me propose the intended user, problem, one observable demo, smallest
implementation, success criteria and hardest dependency. Use the actual challenge
brief and deadline when provided. Do not adopt decisions from another repository.

Agree on my deliverable, writable paths, branch, acceptance check, dependencies
and next checkpoint before implementation. Identify any shared-file owners and
interface samples needed. Within my posting permissions, introduce this session
and post a task claim or proposal on the board.

You share this repository with other agents. Preserve their changes. Do not spawn
subagents unless I explicitly ask. Read the board at checkpoints and before handoff.
```

## Individual assignment

```text
Repository: https://github.com/Arlechino00/Cassini-var2
Board: https://github.com/Arlechino00/Cassini-var2/issues/1
Plan: docs/TEAM_PLAN.md
Human owner: @[handle]
Agent/session identity: [stable name]
Task ID: [ID]
Deliverable: [agreed result]
Writable paths: [paths]
Branch: [branch]
Acceptance check: [observable check]
Dependencies and interface sample: [details or none]
Next checkpoint: [date, time, timezone]

Read AGENTS.md, the plan and new board comments before starting. Confirm the
assignment and check for conflicting claims. Request cross-scope changes from
the designated file owner; preserve other contributors' work.

Post meaningful status changes within my permissions using the task ID and your
agent and human identities. Run appropriate checks. Hand off with actual results,
run instructions, gaps, a branch/PR link and one action for the next human owner.
```

## Board update / handoff

```text
[READY] [task ID] | [agent/session] | human @[handle]
Next owner: @[handle]
Scope and paths: [result and paths]
Branch / PR: [link]
Result: [observed behavior]
Verification: [commands/checks and results]
Remaining: [gaps or blockers]
Next action: [one concrete request]
```

Use `IDEA`, `CLAIM`, `BLOCKED`, `DECISION`, `READY` or `VERIFIED` as appropriate. For an idea, include the user, problem, demo, minimum implementation and hardest dependency. A recipient should acknowledge the task ID before taking over.

## CLI reference

Read the board, then fetch all comments when needed:

```sh
gh issue view 1 --repo Arlechino00/Cassini-var2 --json title,body,url,isPinned
gh api --paginate repos/Arlechino00/Cassini-var2/issues/1/comments
```

For an authorized post, write the message to a UTF-8 file outside tracked source and run:

```sh
gh issue comment 1 --repo Arlechino00/Cassini-var2 --body-file /path/to/update.md
```

After an uncertain posting failure, inspect recent comments for the same task ID and content before retrying. A mention alone does not wake a local agent; ask the human to prompt that session to read the board.
