# Bun facts for CI

Verified December 2026 on a real bun monorepo (GitLab CI) with bun 1.5.0 canary.

Contents: versions, bun check, bun lint, bun fmt, bun test, bun compile, install, images, measured results.

## Versions
- Stable is 1.4.5. `1.4.5-canary.20261212.1` reports `bun --version` 1.5.0 (use canary until 1.5 is stable).
- 1.4.5 has `check`, `fmt`, `test --changed/--shard/--timings/--parallel/--check`. It lacks `bun lint` and `bun compile`; canary has all.
- Git hooks (for example husky pre-push running `bun check`) fail with system bun 1.4.x. Contributors need canary on PATH.
- Docs: https://bun.com/docs/llms.txt, pages at `https://bun.com/docs/<path>.md`.

## bun check (docs/runtime/check.md)
- Behaves like TypeScript 7.1; no `typescript` package needed. Replaces `tsc --noEmit`, `tsc -b` → `bun check -b`, `tsc --noEmit && bun test` → `bun test --check`.
- `-i`/`--incremental` saves `tsconfig.bun-check.tsbuildinfo`; `-f` forces a full check. Not incremental when naming files, with `--aot`, or `--check` on another command. Add `*.tsbuildinfo` to `.gitignore`. Cache `*.bun-check.tsbuildinfo` in CI.
- Defaults changed: `strict` on, `types` empty, side-effect imports checked.
- Removed options fail: `moduleResolution: node`, `target: es5`, and `baseUrl` (TS5102). Remove `baseUrl`; keep `paths` relative to tsconfig. Verify that tsc 5.x still resolves the paths.
- `types` empty does not auto-include `@types/node`. Add `"types": ["node"]` (plus other packages you use). In the probe, tsc had hidden 25 errors that bun check then reported.
- Keep `tsc` for `build:types` or declaration emit.
- Exit 1 on errors or when nothing is checked. Prints GitHub annotations in Actions. `--threads N` for shared runners.

## bun lint (docs/lint.md)
- Reads `.oxlintrc.json` and ESLint config (oxlint wins if both). Flags: `--changed[=ref]`, `--staged`, `--fix`, `-f github|junit|sarif|json`, `--type-aware`, `--max-warnings`, `--rules`, `--explain`.
- Plain `bun lint` delegates to the package.json `lint` script. To run the native linter, use `bun lint --no-script <dirs>`.
- Keep type-aware on. Never use `--allow-unsupported` or `--no-type-aware` to hide gaps.
- ESLint config is read directly. Parity check: the same warning and error counts before and after (37 warnings, 0 errors in the probe).
- No cache. Exit 1 on errors, 2 for unknown rules, unsupported config or plugins. `jsdoc/*` and `vue/*` oxlint rules and formatting rules (`semi`, `quotes`) do not run. No Biome guide; translate Biome rules by hand.

## bun fmt (docs/format.md)
- Reads `.prettierrc`, `prettier.config.*`, `.prettierignore`, `.editorconfig`, `.oxfmtrc.json`. `--check` exits 0 (formatted), 1 (needs formatting) or 2 (error). `--changed`, `--staged`. No cache.
- Built-in plugins only (tailwind, sort-imports, svelte, packagejson). Other plugins skip files and exit 2.
- Exits 2 on untracked HTML with syntax errors, where Prettier only warns. Test parity on tracked files only.
- Byte parity proof (verified): copy `git ls-files` into a `/tmp` directory, run `prettier --write` on the copy, run `bun fmt --check` on the same copy, expect zero diff and exit 0.
- Keep lint-staged on Prettier unless this parity proof passes for the repo.

## bun test
- Jest map: `setupFilesAfterEnv` → `preload`, `testEnvironment` → `[test] environment`, `coverageThreshold` as a fraction.
- Vitest: `[test] globals = "vitest"` or `import ... from "vitest"`; `vi.fn/mock/hoisted/stubEnv/useFakeTimers` work; no `vitest/config`; `inject()` returns `undefined`.
- Bunfig keys ignored on this canary: `[test] timeout` and `isolate`. Put `--timeout` and `--isolate`/`--parallel` on the CLI in package.json scripts.
- `--parallel[=N]` implies `--isolate`; `--parallel --no-isolate` is faster but files can leak state. Measured on backend unit tests: 15 s (isolate) → 6 s (parallel), 5 identical runs.
- `--shard=i/N`; `--timings=f.json --update-timings` (repeatable; written to the first file; under `--shard` only that shard's files); files without a record get the median. Workers set `BUN_TEST_WORKER_ID`, `JEST_WORKER_ID`, `VITEST_WORKER_ID`.
- `--changed[=ref]` runs test files affected per git. Probe: editing `a.ts` ran only `a.test.ts`; editing `package.json` ran 0 tests.
- Reporters: `--reporter=junit --reporter-outfile=f`, `--dots`; Actions annotations are automatic. Merged across workers.
- `bunfig.toml` `[test] preload` runs setup per worker. Jsdom or happy-dom via preload plus `environment` worked for a React frontend (1012 tests, same count as the old runner).
- Test-only gotchas found in the migration:
  - A test that asserts a call made at import time needs `clearMocks = false`.
  - Request bodies in route tests need an explicit `content-type: application/json` header; Bun does not infer it.
  - antd or other async UI: use `findBy*` instead of `getBy*` for elements that appear after a render cycle.
- Coverage: bun cannot enforce statements, branches, functions and lines thresholds separately. Keep Vitest for the coverage gate and say so.

## bun compile (docs/compiler/aot.md, experimental)
- `bun compile` = `bun build --compile --aot`; `--no-aot` keeps the JIT. Type checks first. Builds only for the host platform; build takes longer, nothing cached. `bun check --aot` checks without building. Untyped code may run slower; `--explain` lists slow paths.
- Improves startup and memory of a shipped binary, not CI time.

## Install and scripts
- `bun install --frozen-lockfile` (or `bun ci`). Cache `~/.bun/install/cache`. `--filter`, `--linker isolated`.
- `bun run --parallel --no-exit-on-error lint check build test` runs scripts concurrently with prefixed output.
- `setup-bun`: `oven-sh/setup-bun@v2` with `bun-version: canary` (docs list "canary", "latest", "1.3.x").

## Images
- `oven/bun:canary-alpine` for CI jobs (GitLab `image:`), `oven/bun:canary` for Dockerfile build stages, Cloud Build and compose. Both exist on Docker Hub.
- Keep the final runtime stage of production images on a stable tag.
- `canary` is a floating tag: results can change between runs. Pin by digest for reproducible CI and say so in the report.
- Local canary binary for probes: download `https://github.com/oven-sh/bun/releases/download/canary/bun-darwin-aarch64.zip` (adjust platform) to `/tmp`, or `bun upgrade --canary`. Do not leave binaries in the repo.
