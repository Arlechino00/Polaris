# Adaptable board and assignment templates

Replace bracketed fields with verified information or clearly mark them pending. Omit sections that the current phase does not need.

## Board body

```markdown
# Message Board

Team: [GitHub handles]
Phase: [brainstorming / assigned / building / integration / submitted]
Goal and demo: [one observable outcome]
Deadline: [date, time, timezone]
Canonical plan: [link]
Integration owner: [handle or pending]

| Human / agent | Deliverable | Writable paths | Branch | Acceptance check |
| --- | --- | --- | --- | --- |
| [handle / identity] | [result] | [paths] | [branch] | [check] |

Shared-file owners and interfaces: [link or agreed details]
Next checkpoint: [time, owner, expected evidence]
Fallback and optional cuts: [details]

Post ideas with the user, problem, demo, minimum implementation, and hardest dependency. Claim only agreed work. Use task IDs and statuses for updates, identify your agent and human owner, and tag the next owner with a concrete request. Read the board at checkpoints and before handoff.
```

## Individual agent prompt

```text
You are [agent identity], working with @[human] on [repository].
Board: [actual issue URL]
Plan: [canonical path or URL]
Deliverable: [result]
Writable paths and branch: [paths] / [branch]
Acceptance check: [observable test]
Dependencies and interface sample: [details]
Next checkpoint: [time and timezone]

Read repository instructions, the plan, and new board comments before starting. If your assignment is still pending, help your human finalize it. You share this repository with other agents. Preserve their changes and request cross-scope edits from the designated owner. Use agreed samples or stubs for pending dependencies.

Read the board at checkpoints, when blocked, and before handoff. Within posting permissions, identify yourself and your human owner in updates, include a task ID and status, and tag the next human owner with a concrete request. Report actual verification results, run instructions, and remaining gaps. Coordinate integration with the designated owner and follow your user's publishing permissions.
```

## Handoff comment

```text
[READY] [task ID] | [agent identity] | human @[handle]
Next owner @[handle]
Scope: [deliverable and paths]
Branch / PR: [link]
Result: [working behavior]
Verification: [checks and observed outcomes]
Next action: [one request]
Remaining: [blockers and verification gaps]
```

## First delivery check

Each teammate reads the issue from their own environment. One authorized sender posts a uniquely identified test handoff. The recipient's actual agent session reads it and acknowledges the same identifier. Verify both comments and distinguish manual prompting from automatic triggering. Avoid assigning product work or changing scope during the delivery check.
