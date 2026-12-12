# Bun facts for CI (verified 2026-12-12)

Contents: versions, bun check, bun lint, bun fmt, bun test, bun compile, install.

## Versions
- Stable is 1.4.5; `1.4.5-canary.20261212.1` reports `bun --version` 1.5.0.
- 1.4.5 has `check`, `fmt`, `test --changed/--shard/--timings/--parallel/--check`. It lacks `bun lint` and `bun compile`; canary has all.
- Docs: https://bun.com/docs/llms.txt, pages at `https://bun.com/docs/<path>.md`.

## bun check (docs/runtime/check.md)
- Behaves like TypeScript 7.1; no `typescript` package needed. Replaces `tsc --noEmit`, `tsc -b` → `bun check -b`, `tsc --noEmit && bun test` → `bun test --check`.
- `-i`/`--incremental` saves `tsconfig.bun-check.tsbuildinfo`; `-f` forces a full check. Not incremental when naming files, with `--aot`, or `--check` on another command. Add `*.tsbuildinfo` to `.gitignore`.
- Defaults changed: `strict` on, `types` empty (list `bun`, `node`, ...), side-effect imports checked. Removed options (`moduleResolution: node`, `baseUrl`, `target: es5`) make it fail.
- Exit 1 on errors or when nothing is checked. Prints GitHub annotations in Actions. `--threads N` for shared runners.

## bun lint (docs/lint.md)
- Reads `.oxlintrc.json` and ESLint config (oxlint wins if both). `--changed[=ref]`, `--staged`, `--fix`, `-f github|junit|sarif|json`, `--type-aware`, `--max-warnings`, `--rules`, `--explain`.
- No cache. Exit 1 on errors, 2 for unknown rules, unsupported config or plugins unless `--allow-unsupported`. `jsdoc/*` and `vue/*` oxlint rules and formatting rules (`semi`, `quotes`) do not run. No Biome guide.

## bun fmt (docs/format.md)
- Reads `.prettierrc`, `prettier.config.*`, `.prettierignore`, `.editorconfig`, `.oxfmtrc.json`. `--check` exits 0, 1 (needs formatting) or 2 (error). `--changed`, `--staged`. No cache.
- Built-in plugins only (tailwind, sort-imports, svelte, packagejson); other plugins skip files and exit 2.

## bun test
- Jest map: `setupFilesAfterEnv` → `preload`, `testEnvironment` → `[test] environment`, `coverageThreshold` as a fraction. No `[test] timeout` key: use `--timeout` (default 5000 ms).
- Vitest: `[test] globals = "vitest"` or `import ... from "vitest"`; `vi.fn/mock/hoisted/stubEnv/useFakeTimers` work; no `vitest/config`; `inject()` returns `undefined`.
- `--parallel[=N]` implies `--isolate`; `--parallel --no-isolate` is faster but files can leak state. `--shard=i/N`; `--timings=f.json --update-timings` (repeatable; written to the first file; under `--shard` only that shard's files); files without a record get the median. Workers set `BUN_TEST_WORKER_ID`, `JEST_WORKER_ID`, `VITEST_WORKER_ID`.
- `--changed[=ref]` runs test files affected per git. Probe: editing `a.ts` ran only `a.test.ts`; editing `package.json` ran 0 tests.
- Reporters: `--reporter=junit --reporter-outfile=f`, `--dots`; Actions annotations are automatic. Merged across workers.

## bun compile (docs/compiler/aot.md, experimental)
- `bun compile` = `bun build --compile --aot`; `--no-aot` keeps the JIT. Type checks first. Builds only for the host platform; build takes longer, nothing cached. `bun check --aot` checks without building. Untyped code may run slower; `--explain` lists slow paths. Improves startup and memory of a shipped binary, not CI time.

## Install and scripts
- `bun ci` or `bun install --frozen-lockfile` (not automatic in CI). Cache `~/.bun/install/cache`. `--filter`, `--linker isolated`.
- `bun run --parallel --no-exit-on-error lint check build test` runs scripts concurrently with prefixed output.
- `setup-bun`: `oven-sh/setup-bun@v2` with `bun-version: canary` (docs list "canary", "latest", "1.3.x").
