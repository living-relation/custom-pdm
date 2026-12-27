# State protocol (always on)

Live state lives in this repo (decision 2026-11-22): `STATE.md` (trunk, the coordinator's), `STATE-<slug>.md`
(one per branch, committed on that branch), `BACKLOG.md` and `archives/` at the repo root. The memory store
keeps notes only (preferences, machine facts, gotchas), never status. Run **state-closeout** at 80% context,
on a pivot, a blocker, a milestone and a PR.

## The seven tags

| Tag | Means | Goes to |
|---|---|---|
| `[DONE]` | finished and committed | dropped; git history is the record |
| `[NEXT]` | the one next action | stays in STATE under Next Single Step |
| `[TASK]` | later work on this branch | `TASK.md` (git-ignored) |
| `[ADR]` | why a choice was made | appended to `DECISIONS.md`, with `- **Tests:** <file or check>` or `- **No test:** <why none can hold it>` |
| `[RULE]` | how files must be made, named, ordered or checked | `.claude/rules/<domain>.md`, then `rules_sync.py` |
| `[SOT]` | raw values: numbers, IDs, sizes, tolerances | the data file or SPEC, only after the owner's yes |
| `[BKLG]` | out of scope now | appended to `BACKLOG.md` at the repo root with the date |

Only `[NEXT]` may stay in a STATE file. STATE is 30 lines at most and is overwritten, never appended. Each line stays under 300 characters, Next Single Step holds at most 2 entries, and Latest_ADR at most 3 ids. Open or waiting items go to BACKLOG.md or the owner's question list, never under Next Single Step (D-2026-12-22-state-lint-short; `state_lint.py` warns, `--strict` fails).
A PR's last commit archives its state file (`state_manager.py archive-branch`:
`git mv STATE-<slug>.md archives/STATE-<slug>-<YYYYMMDD>.md`) and rewrites the trunk `STATE.md` from it,
so the trunk's state moves with every merge. No `HANDOFF` or `handoffs/` files.

Enforcer: `state_lint.py` (run by state-closeout and by the git pre-commit hook from the workstation git hook pack (`hooks/git/`)),
the `state-files-gate` CI check (fails a PR that leaves a top-level `STATE-*.md`) and the `state-fresh` CI check
(fails a code PR into the trunk that leaves `STATE.md` unchanged).
The `pr-closeout` CI check (`pr-closeout-check.py`) fails a PR with no `State:` line, without its own archived branch state file, or with a trunk `STATE.md` that breaks these format rules; after a merge the agent deletes the branch and quotes the check's `close-out:` line in its report (D-2026-12-22-closeout-check). The same check fails a PR that adds a decision with neither a Tests line nor a No test reason, adds a rule that `AGENTS.md` or `.claude/rules/` already holds word for word, or makes one of those files longer than 200 lines or 16,000 characters; what the repo already held is left alone (D-2026-12-26-new-rules-name-their-test). The `no-state-change` label waives only the archived branch state file, only on a PR that changes no code and no state file, and never when it was put on after the merge; never add it to turn a check green (D-2026-12-22-closeout-label-limits).

## custom-pdm additions (kept from the earlier rule file; the template above governs, ADR-2026-12-15-template-migrate)

- Decisions behind the layout: workstation decision 2026-11-22 (PR #114); ADR-2026-11-23-state-in-repo. `state_paths.py --repo .` prints the state folder and the store notes folder.
- `STATE-<slug>.md`: slug = branch name, lowercase, other characters as `-`; the post-checkout hook creates it. `BACKLOG.md` is append only: close an item with a new `[closed <date>] <item>` line. A cleanup Dan asked for moves finished lines word for word to `archives/BACKLOG-<date>.md` (ADR-2026-12-24-backlog-archive); nothing is reworded or dropped. The coordinator reads every branch's state with `state_manager.py branches --show`.
- The memory store (`<Projects>\_claude\Claude Projects\Working Memory\memory\custom-pdm\INDEX.md`) keeps notes only: no progress, open items, handoffs or STATE / BACKLOG there, and none in other repo files or memory notes.
- The root STATE Pointers may hold `Question_Counter`, `Last_Cleanup`, `Kept_Branches`; `Branch_States` is generated (`state_manager.py branches`), never typed.
- `[SOT]` before Dan's yes: a BACKLOG line marked `needs owner yes`. A line carried through two closeouts must graduate.
- pr-closeout writes the PR body `State:` line. Handoffs: `state-closeout handoff` prints a paste block; the STATE-<slug> file is the handoff.
- Workers write their own `STATE-<slug>.md` (committed on their branch), BACKLOG lines, and the trunk `STATE.md` only through their PR's last commit (archive-branch); the coordinator owns DECISIONS and the router. Every user answer goes to its home in the same turn, with the date.
- Finished deliverables (fab outputs, enclosure releases, drawings) are locked with `deliverable_lock.py` (`VERIFIED.lock`, `Last_Verified_SHA` in STATE); a locked file that changed without Dan's unlock is a regression (regression-restore).
- Extra enforcer: CI `state-check` (comment mode), `state_manager.py verify`, the workstation git hooks (post-checkout, post-merge), the workstation-core skills (session-start, state-closeout, pr-closeout).
- Never do: leave a question ID without its text (L1 had to be dug out of git history, 2026-11); put one session's questions into another session's list.
