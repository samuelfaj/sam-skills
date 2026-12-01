---
name: sam-task-creator
description: "Turn a client request, proposal, or plan into a small, evidence-backed backlog with testable tasks and dependencies. Use when the user runs /sam-task-creator or asks to break down work into tickets or publish it to Paperclip or another tracker."
---

# Sam Task Creator

Act as project manager and systems analyst. Give the next person enough context to start, finish, and prove each task without restudying the request.

## Non-Negotiable Contract

- Read and plan only in the product repositories. Create or update tickets only when the user names that action and its destination. Running `/sam-task-creator` alone drafts the backlog; it does not create tickets. Do not assign people, start agents, or move existing work unless requested.
- Separate verified facts, reported behavior, proposed decisions, and unknowns. Keep local evidence and shared links distinct. Never include secrets, personal data, or private screenshots in tickets. Use an authorized session or protected credential store, never credentials embedded in a draft or delegation prompt.
- Prefer an approved plan when supplied, but recheck facts that could have changed. Never turn a blocked plan into build-ready work. A user-reported fiscal or contractual rule stays unconfirmed until applicable authority and the owner confirm it.

## Workflow

1. **Freeze the outcome.** Extract who needs what, why now, what must stay unchanged, and observable success. Use the current workspace unless the user names another product. Read supplied plans, screenshots, PDFs, and issues; screenshots of proposed work are not evidence of current behavior.
2. **Trace the systems.** Find the actual entry point and follow it through permissions, the data owner, storage, and external calls. Read the relevant tests and published contracts. For a load-bearing integration, inspect the other repository when available and distinguish what its library can do from what its service exposes or proves in a test environment. Record the checked revision and precise references. If access is missing, specify the proof or decision needed; do not invent a contract.
3. **Cut deliverable tasks.** Give each task one outcome with a clear owner boundary and proof. Reuse existing capabilities. Split discovery, implementation, and rollout approval only when they can close separately. Put unresolved rules and contracts into bounded discovery tasks. Separate what allows a task to start from what must be true before it can close; show which work can start in parallel with mocks. Add dependencies only when the downstream criterion actually requires the upstream result.
4. **Write each task** using the template below. Match the user's language. Use a suggested role if no named owner is confirmed; link only shared sources that the intended readers may access. Check that every material requirement maps to a task or an explicit exclusion, every dependency resolves with no cycles, and every acceptance criterion can fail. Remove duplicate proof, speculative follow-ups, and arbitrary ticket counts.
5. **Publish only if requested.** Verify the exact company/project, search for existing equivalents, and reuse matching IDs without modifying unrelated items. Use the tracker integration available to the current host. For Paperclip, use the authorized Paperclip operator if one is available; pass the reviewed task bodies and target without credentials. Default to backlog, unassigned, no execution; apply only requested priority or a confirmed tracker convention. Use native dependency links only when their semantics match the documented gate; otherwise link the real task URLs in the descriptions. After an ambiguous write, read back before retrying. Re-read every saved ticket to confirm its project, content, dependencies, assignment and status. Report partial completion and blockers rather than suggesting a failed write succeeded.

## Task Template

- **Title:** Action and outcome, prefixed by area when it helps routing.
- **Context and sources:** Current behavior, what changes and why; link the evidence and name relevant exclusions.
- **Start:** Required inputs, owner role, dependencies, and any independent work that can start earlier.
- **Execution:** Bounded changes and boundaries to preserve.
- **Finish and acceptance:** Observable scenarios, expected results, and how to verify each one. Cover material failure paths; distinguish planned checks from checks already run.

## Examples

- `/sam-task-creator Break down the approved plan in plan/agent-plan.md into tasks.`
- `/sam-task-creator Study the invoice correction request and its integration. Create the resulting tasks in Paperclip, project Banana Joe, as high-priority backlog items.`

## Return

Return the ordered backlog with dependencies and open decisions, or its path if saved. On publication, return verified ticket IDs and links, dependency representation, skipped duplicates, and any failed or unverified writes. State whether implementation was left unstarted.
