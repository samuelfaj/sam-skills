---
name: sam-ci-optimize
description: "Make a JS/TS repository's CI fast by moving it to Bun 1.5 (stable) and restructuring the pipeline on GitHub Actions or GitLab CI: bun test, bun check -i, bun lint, bun fmt, optional bun compile --aot, time-balanced shards, diff-scoped PR tests, parallel jobs, sharded jobs, interruptible test jobs. Use when the user runs /sam-ci-optimize or asks to speed up, shrink or migrate CI to Bun, from Vitest, Jest, tsc, oxlint, ESLint, oxfmt or Prettier, on GitHub Actions or GitLab CI."
---

# Sam CI Optimize

`sam-ci-optimize [--audit-only]`. Audit the repo and its CI, migrate tools to Bun behind parity gates, restructure the pipeline, and prove the gain with a green run against a measured baseline. `--audit-only` stops after step 2.

Bun facts, flags and verified limits: [references/bun-facts.md](references/bun-facts.md). Pipeline patterns for GitHub Actions and GitLab CI, the CI config validation recipe, the shipping flow and the report template: [references/workflows.md](references/workflows.md). Read both before editing CI.

## Non-Negotiable Contract

- Never delete, skip or weaken a test, lint rule, type option, format rule or CI gate to make a migration pass. A gap is reported, never hidden.
- Local gate scripts (for example `feature:check`, `check`, `ci`) keep working unchanged. Every step they run must also run in CI. Diff the two step lists before and after.
- Pin Bun 1.5 (stable since 2026-12-18; check `npm view bun dist-tags`, today `latest` is `1.5.0`). GitHub Actions: `bun-version: 1.5.x` in `oven-sh/setup-bun@v2`. GitLab CI: `oven/bun:1.5-alpine`. Never pin `canary`: it can be older than the latest stable release (on 2026-12-19 it was `1.4.5-canary`, without `bun lint` or `bun compile`). Stable 1.4.x has no `bun lint` and no `bun compile`. A floating tag is a risk; mention pinning by digest or exact patch in the report. Do not add a `bun --version` guard to committed CI; check the version by hand during the run.
- Bun 1.5 for everything JS/TS. Move every tool that has a Bun built-in: Vitest/Jest → `bun test`, `tsc --noEmit` → `bun check`, ESLint/oxlint/Biome → `bun lint`, Prettier/oxfmt → `bun fmt`, esbuild/rollup/webpack/Vite build → `bun build`, ts-node/tsx → `bun run`, npm/pnpm/yarn → `bun install`/`bunx`, `concurrently` → `bun run --parallel`, `dotenv` → Bun loads `.env`. When two Bun options work, take the faster one and measure it. Keep a non-Bun tool only when Bun lacks the capability or fails byte/result parity, and say which in the report.
- Final runtime stage of production Docker images stays on a stable tag.
- Verify each command with `--help` on the pinned version before using it. If one is missing, stop that item and report; do not invent flags.
- These flags ship a script of the same name first (for example `bun lint` runs a `lint` script in package.json). Pass `--no-script` to call the built-in tool: `bun lint --no-script <dirs>`, `bun check --no-script`, `bun fmt --no-script`.
- Show the workflow diff before applying it. Commit one step at a time so each can be reverted. Never force-push. Never push to or merge into a protected branch directly; protected branches get a merge request.
- Claim a gain only from measured runs: baseline versus a green post-change run, per job and for the whole pipeline. A same-job difference inside run-to-run noise (about ±20% in the probe) is not a gain.
- Parallel jobs and shards each get their own service containers. Any shared database name must include a per-job unique suffix.
- Clean up after local runs: stop and remove any Docker containers you started (for example MySQL for coverage). Keep no Bun binaries in the repo; download them to `/tmp` or use `bun upgrade`.

## Workflow

1. **Detect the CI system first.** `.github/workflows` means GitHub Actions (check `gh auth status`). `.gitlab-ci.yml` plus `.gitlab/ci/*.yml` means GitLab CI (check `glab auth status`). Anything else: report it and stop after step 2. Then read the package manager and lockfile, workspaces, test runner and config, lint, formatter, tsconfig, build, services (databases, browsers) and the existing CI. Trace what each CI job really runs.
2. **Baseline.** Use recent runs on the same branch type; MR or PR pipelines skip deploy, so do not compare them with default-branch runs.
   - GitHub: `gh run list` and `gh run view --json jobs` for per-job time, critical path, queue time, cache hits and flaky retries.
   - GitLab: `glab ci list`, then `glab api projects/<enc path>/pipelines/<id>/jobs` (`duration`, `queued_duration`). Record the whole pipeline wall time from the pipeline `duration`.
   - Count tests and record lint and type error counts. Without CI access, say the baseline is unmeasured.
3. **Migrate tools, one gate each.** Each gate: same suite, same test count, same or fewer findings, before versus after. Repeat test runs 3 to 5 times to prove stability.
   - Vitest or Jest → `bun test`. Bun 1.5 ships a built-in `"vitest"` module; move options from `vitest.config.ts` to `bunfig.toml` (`environment`, `globals = "vitest"`, `preload`, `restoreMocks`). Still unsupported: browser mode, `bench`, in-source tests, Chai chains, `vitest/config`. Report gaps after a 1.5 upgrade (unawaited async assertions, hoisted `vi.mock()`, changed `vitest` semantics); see the references. Coverage gates stay on Vitest; see the references.
   - `tsc --noEmit` → `bun check -i`. Fix TS7 defaults in tsconfig instead of silencing them. For declaration emit (`build:types`), try `bun build --dts` first; keep `tsc` only if the `.d.ts` output differs (Bun emits only files reachable from the entry points; see the references).
   - Bundlers (esbuild, rollup, webpack, Vite build) → `bun build`. Compare the built output before and after; pass `--development` for dev builds, and `--dts`/`--library` for packages. A dev server that needs HMR stays as is.
   - Script runner (ts-node, tsx) → `bun run`; package manager (npm, pnpm, yarn) → `bun install --frozen-lockfile` and `bunx`; `concurrently`/`npm-run-all` → `bun run --parallel`; `dotenv` in scripts → Bun loads `.env` automatically.
   - Coverage: try `bun test --coverage` (it no longer counts skipped branches as covered, so compare the numbers); separate statements/branches/functions/lines thresholds cannot be enforced, so those gates stay on Vitest.
   - oxlint, ESLint or Biome → `bun lint --no-script <dirs>` (plain `bun lint` runs the package.json `lint` script). Keep type-aware on. Biome rules are translated by hand; show the mapping.
   - oxfmt or Prettier → `bun fmt`. Prove byte parity on tracked files first. Keep lint-staged on Prettier unless parity is proven.
   - `bun compile --aot` only when the project ships an executable or service binary. Measure against `--no-aot`; skip for libraries and web apps and say why.
4. **Restructure the pipeline.** Restructuring gave the biggest win in the probe, more than any tool swap.
   - Independent jobs for lint, typecheck, build and each test group, plus one required gate job (`ci-ok` or the final deploy gate).
   - GitLab: stages serialize, so add `needs: []` to start independent jobs at once. Split broad jobs into guardrails, contract, frontend and backend jobs. Use `parallel: N` with `$CI_NODE_INDEX` and `$CI_NODE_TOTAL` for sharded suites.
   - Set `interruptible: true` on test jobs only, with `workflow: auto_cancel: on_new_commit: interruptible`. Never set it on deploy jobs. Set `timeout` on every job.
   - Deploy jobs without `needs` wait for every earlier stage. Keep them gated on all test jobs.
   - Test shards balanced by recorded time, with timing files restored and saved by a final job.
   - Pull requests run only the tests the diff reaches (`bun test --changed=origin/<base>`). `--changed` does not fall back: a `package.json` change ran zero tests in a probe. Run everything when the diff touches the lockfile, `package.json`, `bunfig.toml`, tsconfig, test setup or preload files, CI config, or shared build config, and always on the default branch.
   - Build the app once per pipeline (artifact), not once per test worker.
   - Check production vs dev builds after 1.5: `bun build` now builds for production whatever `NODE_ENV` is, and `Bun.serve()` now defaults to production mode. Scripts that relied on the old default need `--development` or `--hot`.
5. **More optimizations, only where the baseline justifies them:** `bun install --frozen-lockfile` with the Bun install cache; `concurrency` or `workflow:auto_cancel` for PRs; `paths-ignore` or `rules:changes` for docs; `--filter` for affected workspaces; lint and format `--changed`/`--staged` in hooks; skipping browser downloads when the diff cannot reach E2E; Docker layer cache; tmpfs databases; a larger runner for the one bottleneck job. Say which were skipped and why. Local tool gains (lint, unit tests) are small in CI because install and build dominate; say so, do not promise them.
6. **Validate the CI config.** Run the repo's own CI config test after updating it to the new job names; keep its intent. For GitLab, validate the merged tree with the recipe in references/workflows.md, because `glab ci lint` resolves `include: local` from the remote default branch.
7. **Prove it.** Run the pipeline to green, compare against the baseline per job and for the whole pipeline, and read back the required-check or deploy status. For a protected branch, use the MR flow in references/workflows.md. Retry a known-flaky job once, record the retry in the report, never hide it. Report the measured gain, what migrated, what could not, and open risks.

## Return

Follow the report template in references/workflows.md: baseline versus new time per job and for the whole pipeline, migrations with parity numbers, unsupported gaps, `--changed` fallback rules, skipped optimizations with reasons, and a "decide by evidence" list. State plainly if no green run was observed.
