---
name: github-bot-pr-maintenance
description: Use when the user asks to review or merge bot dependency pull requests across their GitHub repositories. Inventories every repository owned by alchemmist through GitHub MCP, verifies CI, and squash-merges only safe bot PRs.
---

# GitHub bot PR maintenance

This is the Antex `github-bot-pr-maintenance` workflow without its form. Do not ask for owner, action, merge method, model, parallelism, or a repository limit. The user already chose the model by launching Pi and authorized this run by invoking the skill.

## Language

Communicate with the user in Russian throughout: progress updates, questions, explanations, final report headings, summaries, `reason`, and `next_action`. Pass this requirement explicitly to every subagent. Keep JSON keys, tool names, identifiers, and original error messages unchanged. Text published on GitHub (comments, commits, PR descriptions) remains English.

Fixed parameters:

- owner: `alchemmist`
- action: `merge`
- merge method: `squash`
- repository limit: 200
- parallelism: 5, only through Pi subagents when that tool is available; otherwise one repository at a time
- working directory: the directory Pi was launched from, normally `~/code`

Use GitHub MCP tools for every GitHub read and mutation. Do not use `gh`. If a needed GitHub MCP tool is not in the current tool list, load it from the GitHub MCP catalog before deciding it does not exist.

Before inventory or worker launch, discover the actual GitHub MCP tools and inspect their argument schemas. Verify availability with a read-only repository metadata call. Never substitute `gh`, curl, direct REST/GraphQL requests, web_fetch, or browser automation when MCP is missing, denied, or fails. Record the exact catalog lookup or tool error, save a partial report, and stop affected work. Do not tell workers to use a CLI or HTTP fallback. Pass the MCP-only policy and discovered tool names explicitly to every worker.

## Temporary progress and run lifecycle

Every skill invocation starts a fresh inventory and full scan automatically. Do not ask whether to resume, inspect old checkpoints for a startup decision, or offer run-selection options. A previous report or progress file never prevents a new run.

Create a unique run directory with `mktemp -d /tmp/github-bot-pr-maintenance.XXXXXXXX` and store `progress.json` only inside it. Never write progress files in the working directory, repository, or home directory. Record the run id, start time, and status; update progress after inventory and after each repository. Share the exact run directory with workers. Within this invocation only, progress may be used to avoid repeating recorded mutations after an interruption. Never discover or resume another invocation's temporary directory automatically.

The coordinator owns cleanup. Before the final response, on success, handled failure, or cancellation, stop or await its workers, preserve the final or partial report, then delete its own progress file and temporary run directory. Arrange cleanup in a `finally` block or exit trap when execution permits it. A hard process termination may prevent cleanup; any leftovers must be ignored by all future invocations, not used to ask a resume question. Never remove another active run's directory.

Keep the durable final report at `github-bot-pr-maintenance.report.md` in the working directory. Preserve a previous report under a timestamped name before replacing it. Reports are historical output, not resumable state. Ignore legacy `github-bot-pr-maintenance.progress.json` files in the working directory; do not ask the user about them.

When the user supplies a PR URL, inspect that PR explicitly regardless of previous runs. Only use `contact_supervisor` inside a subagent that actually has a supervisor; never call it from the top-level session. No user decision is needed to start a fresh run.

## Execution and orchestration

Prefer the simplest supported orchestration. Each worker owns exactly one repository, including its open-PR discovery, verification, repairs, and sequential merges. Run at most five repository workers concurrently. Do not build a separate all-repository PR-listing fan-out followed by another merge fan-out; finish and persist repository outcomes as workers return. Repositories without candidates still receive a completed zero-candidate result.

Before launching children, read the installed subagent guide once and use its actual schema; do not guess action names or workflow APIs. For a dependent workflow, use one supported top-level asynchronous workflow with children launched only inside it. Prepare repository metadata and task strings in the coordinator and pass plain JSON arguments to the workflow. The workflow sandbox is not the tools/codemode sandbox: do not assume it exposes `tools.read`, `tools.bash`, filesystem access, or other tools unless its guide explicitly documents them. Workers can read their own brief through their available tools. Do not write speculative phase/preparation scripts to discover runtime capabilities.

Use native asynchronous completion notifications; do not poll, sleep, or call bg_wait for a run that already wakes the session. On a launch or runtime failure, stop the affected orchestration and report the exact error; do not silently change execution backends, launch another CLI, or repeat potentially mutated work. If subagents are unavailable before any launch, process repositories sequentially in the coordinator. Never use multiple writers in the same checkout. Only the coordinator writes progress.json and the final report; workers return results or use uniquely named per-repository artifacts in the run directory.

## 1. Inventory

List every repository owned directly by `alchemmist`, including forks and archived repositories, up to 200. Verify ownership from repository metadata. Do not include repositories that are only collaborated on. Paginate until every page is read. Sort by name. If the inventory is incomplete or would exceed 200 repositories, stop and say so. Do not silently truncate.

Use the host clock (`date -u +%Y-%m-%dT%H:%M:%SZ`) for started_at, updated_at, and completed_at. Never invent timestamps, copy example dates, or use a remembered conversation date. Use the unique temporary directory suffix as run_id.

Persist progress immediately after repository inventory and before launching workers. The progress file is the authoritative live status, not merely an empty startup placeholder. Its schema contains run_id, started_at, updated_at, status (running/completed/failed/cancelled), phase (inventory/processing/reporting), repositories, repository_states, results, and completed_count. repository_states maps each repository to pending/running/completed/failed; completed means its inspection produced a validated result, not that every PR was merged. Mark workers running at launch and save each result as soon as it returns, rather than waiting for a whole batch. Update updated_at on every state transition. Preserve completed results when a sibling fails.

Write atomically using a temporary sibling file and rename. Derive completed_count from persisted repository results; do not use next_index as a completion measure for concurrent work. During long checks, publish a bounded heartbeat with the repository, PR number, current operation, and updated_at. Keep unknown/null/blocked/conflicting PRs in the worklist: mergeability is not a discovery filter. Every discovered candidate must reach a reported outcome, even when it cannot be merged.

Before reporting completion, reconcile every inventoried repository with its result, and each discovered candidate with exactly one outcome. If work is incomplete, explicitly save and report an incomplete/failed run, never a successful scan. Save the final or partial durable report before deleting temporary progress.

## 2. One repository

Archived repositories are read-only: classify their bot PRs, do not update branches or merge.

For a normal repository this run authorizes squash-merge of qualifying PRs. You may push a normal conflict-resolution or CI-fix commit only to the existing PR branch when GitHub confirms maintainer modification is allowed. Never force-push, never push to the default branch, and never bypass branch protection.

Inspect every open PR. Consider it only when GitHub metadata identifies the author as a bot: account type `Bot`, a login ending in `[bot]`, or a well-known bot such as Dependabot or Renovate (including GitHub App logins `app/renovate` and `app/dependabot`, and metadata `is_bot=true`). Skip ambiguous automation accounts, drafts, human-authored PRs, and PRs whose changes exceed their stated automation purpose.

For every candidate:

1. Read metadata, changed files, commits, reviews, mergeability, target branch, and all CI checks.
2. Reject suspicious dependency-source changes, unrelated generated files, weakened tests, disabled security checks, ignored failures, or any other scope expansion. Never merge such a PR.
3. Read both commit statuses and check runs for the current head SHA, including every page. A combined status of `pending` with `total_count=0` means no legacy commit statuses exist. It is not a pending CI job. Evaluate status contexts and check runs separately. Pending with zero contexts and four successful checks does not block on CI. If both lists are empty, inspect required branch rules. Do not invent a pending check and do not assume missing required checks succeeded. Distinguish optional checks from required checks. Wait only for actual pending statuses, queued or in-progress checks, or missing required checks.
4. For a failed Actions check, list workflow jobs for that run, then read the failed job log (`get_job_logs` or the equivalent GitHub MCP tool, `return_content=true`, `tail_lines=500`). Job metadata is not a log. Prefer `failed_only=true` with the run id when several jobs failed. If the tail contains only cleanup or an enforcement exit, read 2000 lines and extract the first underlying error. Do not paste entire logs into the report. Report a tool limitation only with the attempted tool, arguments, and exact error, or a catalog lookup showing it is absent.
5. For legacy Renovate or artifacts statuses, read the PR body, bot comments, and dependency dashboard. Those failures may have no Actions job. Diagnose a manifest, lockfile, or package-manager mismatch from repository files. Missing Actions logs alone are not a diagnosis.
6. Fix only a bounded problem caused by the PR. Never skip, delete, or weaken a test or quality gate. Compare with the target branch before calling a failure pre-existing. For a peer-dependency conflict, inspect the coupled versions and test a compatible manifest and lockfile update inside the PR's scope. Do not use `--force`, `--legacy-peer-deps`, or disable dependency checks.
7. If the PR conflicts, resolve it semantically against the current target branch. Prefer GitHub operations. If a local checkout is necessary, use a unique temporary directory under the working directory and remove it afterward. Update the PR with an ordinary commit only. If that requires a force-push or a write to the protected or default branch, leave the PR unmerged and report why.
8. Merge only after required reviews and every required CI check have succeeded, mergeability is confirmed, and the final diff is still limited to the bot PR's legitimate purpose. A requested reviewer does not by itself mean an approval is required. Inspect branch rules. Never bypass a confirmed protection or merge while GitHub reports blocked mergeability. Merge PRs in one repository sequentially. After each merge, GitHub may temporarily clear mergeability for the remaining PRs. For unknown or null mergeability, re-read the PR after real delays of 5, 10, 20, 40, and 60 seconds before reporting it unresolved. Immediate repeated reads are not a wait. If the head or base changes, discard the previous verification and inspect the current diff and checks again. Do not merge while mergeability is unknown or blocked. Refresh the head and checks immediately before merge and pass the verified head SHA to the merge operation. Confirm the merged state from GitHub before reporting success.
9. Attempt the authorized merge instead of guessing that approval will be denied. If the tool rejects it, record the exact operation and error in `needs_user` with the required human action. Do not change approval policy or bypass the denial.

Account for every candidate PR number in exactly one of `merged`, `skipped`, `failed`, or `needs_user`. `fixed` is supplemental and lists PRs that received a repair commit. `candidates` counts bot candidates only. `skipped` may also list excluded human or draft PRs, and those do not increase `candidates`. Do not list a PR twice.

Use `needs_user` for a verified human blocker: required review, branch protection, an approval denial or review-size limit, a pre-existing base defect outside the PR scope, a coordinated upgrade that exceeds scope, a confirmed performance or security failure without a safe fix, or mergeability still unknown after the bounded retries. Give a concrete `next_action`. Use `failed` for execution errors, unavailable diagnostics, and incomplete verification.

After the repository report, if `failed` contains PR numbers, run one recovery pass for those numbers only. Re-read GitHub state. Do not process any other PR and do not claim a PR merged by someone else. If it is now closed, skip it with the observed state. If recovery itself fails, keep the original failure and append the retry error.

Repository result shape:

```json
{
  "repository": "alchemmist/repo",
  "candidates": 0,
  "merged": [],
  "fixed": [],
  "skipped": [{"number": 1, "reason": "precise reason"}],
  "failed": [{"number": 2, "reason": "execution or diagnostic error"}],
  "needs_user": [{"number": 3, "reason": "verified blocker", "next_action": "specific action required from the user"}],
  "summary": "short factual summary"
}
```

## 3. Report

When every repository has a result, write `github-bot-pr-maintenance.report.md` with counts and links:

- Нужна ваша помощь
- Ошибки выполнения
- Смержено
- Исправлено
- Пропущено

Each item is a GitHub link (`https://github.com/<owner>/<repo>/pull/<number>`), the reason, and `next_action` when present. End with `Смержено: N; исправлено: N; пропущено: N; нужна ваша помощь: N; ошибок выполнения: N.` Do not raise a workflow error just because some PRs need the user. State that outcome in the report.

Distinguish current-run results from historical report claims. For every merged PR, record the verified head SHA, merge commit SHA and merged_at returned by GitHub. Never count a previously merged PR as merged by this run. If zero PRs were merged, say so explicitly and summarize the verified blockers. Include the run time interval in the report.
