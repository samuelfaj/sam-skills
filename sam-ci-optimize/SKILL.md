---
name: sam-ci-optimize
description: "Make a JS/TS repository's CI fast by moving it to Bun (canary 1.5 until 1.5 is stable): bun test, bun check -i, bun lint, bun fmt, optional bun compile --aot, time-balanced shards, diff-scoped PR tests, one app build per process, and parallel lint/typecheck/build/test jobs. Use when the user runs /sam-ci-optimize or asks to speed up, shrink or migrate CI to Bun, from Vitest, Jest, tsc, oxlint, ESLint, oxfmt or Prettier."
---

# Sam CI Optimize

`sam-ci-optimize [--audit-only]`. Audit the repo and its CI, migrate tools to Bun behind parity gates, restructure the pipeline, and prove the gain with a green run against a measured baseline. `--audit-only` stops after step 2.

Bun facts, flags and verified limits: [references/bun-facts.md](references/bun-facts.md). Workflow YAML for shards, timings, diff scope and the final gate: [references/workflows.md](references/workflows.md). Read both before editing CI.

## Non-Negotiable Contract

- Never delete, skip or weaken a test, lint rule, type option or format rule to make a migration pass. A gap is reported, never hidden.
- Pin Bun to canary until 1.5 is stable: `bun-version: canary` in `oven-sh/setup-bun@v2`, and `bun --version` must print 1.5.0 or higher. Stable 1.4.x has no `bun lint` and no `bun compile`. Once 1.5 is stable (check `npm view bun dist-tags`), switch to `1.5.x` and say so.
- Verify each command with `--help` on the pinned version before using it. If one is missing, stop that item and report; do not invent flags.
- Show the workflow diff before applying it. Commit one step at a time so each can be reverted. Push and open or update a PR only when the user asked; never force-push or edit protected branches.
- Claim a gain only from measured runs: baseline versus a green post-change run, per job and total.

## Workflow

1. **Read the repo.** Package manager and lockfile, workspaces, test runner and config, lint, formatter, tsconfig, build, services (databases, browsers), existing CI. Trace what each CI job really runs.
2. **Baseline.** `gh run list` and `gh run view --json jobs` for recent green runs: per-job time, critical path, queue time, cache hit rate, flaky retries. Count tests and record lint/type error counts. Without GitHub access, say the baseline is unmeasured.
3. **Migrate tools, one gate each.** Each gate: same suite, same test count, same or fewer findings, before versus after.
   - Vitest or Jest → `bun test` (`[test] globals = "vitest"` eases Vitest). Report gaps: Vitest `globalSetup`/`provide`, `vitest/config`, `expect.poll` limits, Jest `transform`.
   - `tsc --noEmit` → `bun check -i`. Fix TS7 defaults (`strict`, empty `types`) in tsconfig instead of silencing them. Cache `*.bun-check.tsbuildinfo`.
   - oxlint, ESLint or Biome → `bun lint`. It reads oxlint and ESLint configs; no cache; `jsdoc/*` and `vue/*` rules and unsupported plugins exit 2. Translate Biome rules by hand and show the mapping.
   - oxfmt or Prettier → `bun fmt` (`--check` in CI). Plugins outside the built-ins make files skipped and exit 2: report them.
   - `bun compile --aot` only when the project ships an executable or service binary. Measure against `--no-aot`; skip for libraries and web apps and say why.
4. **Restructure the pipeline.**
   - Lint, typecheck, build and tests as independent parallel jobs plus one `ci-ok` job as the required check.
   - Test shards balanced by recorded time: `--parallel --shard=i/N --timings` with per-shard timing files, restored from cache and saved by a final job.
   - Pull requests run only tests the diff reaches with `bun test --changed=origin/<base>`. `--changed` does not fall back: a change to `package.json` ran zero tests in a probe. Run everything when the diff touches the lockfile, `package.json`, `bunfig.toml`, tsconfig, test setup or preload files, workflows, or shared build config, and always on the default branch.
   - Backend builds the app once per process: one build in a job shared as an artifact, or a memoized build in a `bunfig.toml` preload. Under `--parallel` a preload runs per worker, so share one build across workers via the artifact. Per-worker databases use `BUN_TEST_WORKER_ID`.
5. **More optimizations, only where the baseline justifies them:** `bun ci` with the Bun install cache; `concurrency` with `cancel-in-progress` for PRs; `paths-ignore` for docs; `timeout-minutes` on every job; `--filter` for affected workspaces; lint and format `--changed`/`--staged` in hooks; skipping Playwright browser downloads when the diff cannot reach E2E; Docker layer cache; tmpfs databases; larger runners for the one bottleneck job; quarantine reporting for flaky tests. Say which were skipped and why.
6. **Prove it.** Push the branch only if asked, run the pipeline to green, compare against the baseline, and read back the required-check status. Report the measured gain, what migrated, what could not, and open risks.

## Return

A table of baseline versus new time per job and total, the migrations with their parity results, the unsupported gaps, the full-run fallback rules for `--changed`, and the skipped optimizations with reasons. State plainly if no green run was observed.
