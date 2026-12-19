# Bun facts for CI

Verified December 2026 on a real bun monorepo (GitLab CI) with a 1.5.0 pre-release (canary build); updated for stable 1.5.0 from the release blog for the rest.

Contents: versions, bun check, bun lint, bun fmt, bun test, bun compile, install, images, measured results.

## Versions
- 1.5.0 is the latest stable release (blog dated December 18, 2026). Use `1.5.x` / `oven/bun:1.5-alpine`; do not use `canary`, which can lag behind stable (`1.4.5-canary` on December 19, 2026). Release notes: https://bun.com/blog/bun-v1.5.
- 1.4.5 has `check`, `fmt`, `test --changed/--shard/--timings/--parallel/--check`. It lacks `bun lint` and `bun compile`.
- Built-in `bun check`, `bun lint`, `bun fmt`, `bun compile` run a package.json script with the same name first. Pass `--no-script` to call the built-in tool (`bun lint --no-script <dirs>`). `--help` always shows the built-in command.
- Git hooks (for example husky pre-push running `bun check`) fail with system bun 1.4.x. Contributors need Bun 1.5 on PATH.
- Docs: https://bun.com/docs/llms.txt, pages at `https://bun.com/docs/<path>.md`.

## bun check (docs/runtime/check.md)
- Behaves like TypeScript 7.1 (in 1.5 it moved from 7.0, with no switch back); no `typescript` package needed. New 7.1 errors can appear, such as TS2344 in a distributive conditional type. Default `target` is now `es2026`. Replaces `tsc --noEmit`, `tsc -b` → `bun check -b`, `tsc --noEmit && bun test` → `bun test --check`.
- `-i`/`--incremental` saves `tsconfig.bun-check.tsbuildinfo` and only rechecks affected files. In 1.5, a tsconfig with `incremental` or `composite` also writes that file even without `-i`. Bun trusts that file, so pass `-f`/`--force` when checking untrusted code. Not incremental when naming files, with `--aot`, or `--check` on another command. Add `*.tsbuildinfo` to `.gitignore`. Cache `*.bun-check.tsbuildinfo` in CI.
- Defaults changed: `strict` on, `types` empty, side-effect imports checked.
- Removed options fail: `moduleResolution: node`, `target: es5`, and `baseUrl` (TS5102). Remove `baseUrl`; keep `paths` relative to tsconfig. Verify that tsc 5.x still resolves the paths.
- `types` empty does not auto-include `@types/node`. Add `"types": ["node"]` (plus other packages you use). In the probe, tsc had hidden 25 errors that bun check then reported.
- Keep `tsc` for `build:types` or declaration emit unless `bun build --dts` is proven: it emits `.d.ts` only for files reachable from the entry point, not everything in `include`, and rewrites `./area` to `./area.js`.
- Exit 1 on errors or when nothing is checked. Prints GitHub annotations in Actions. `--threads N` for shared runners.
- `--no-follow-imports` loads the whole project but reports errors only in named files (or `@filelist`): useful in hooks and file-by-file migrations.

## bun lint (docs/lint.md)
- Reads `.oxlintrc.json` and ESLint config (oxlint wins if both). Flags: `--changed[=ref]`, `--staged`, `--fix`, `-f github|junit|sarif|json`, `--type-aware`, `--max-warnings`, `--rules`, `--explain`.
- Plain `bun lint` delegates to the package.json `lint` script. To run the native linter, use `bun lint --no-script <dirs>`.
- Keep type-aware on. Never use `--allow-unsupported` or `--no-type-aware` to hide gaps.
- ESLint config is read directly. Parity check: the same warning and error counts before and after (37 warnings, 0 errors in the probe).
- `bun lint --doctor` lists which rules run natively, which plugins still run as JavaScript and which packages can be removed.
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
- Bun 1.5: `"vitest"` is a built-in module that behaves like Vitest (context as first test argument, mocks cleared before each test). Bun does not read `vitest.config.ts`: move `environment`, `globals = "vitest"`, `preload`, `restoreMocks` to `bunfig.toml`. Unsupported: browser mode, `bench`, in-source tests, Chai chains, `vitest/config`.
- `bunfig.toml` `[test] preload` runs setup per worker. DOM via `jsdom`/`happy-dom` with `--environment` or `// @vitest-environment jsdom` (also `@jest-environment`). Worked for a React frontend (1012 tests, same count as the old runner).
- `--isolate=modules` gives each file fresh modules, mocks and DOM window while sharing one global object; global, prototype and `process.env` changes are undone between files, but built-in modules like `node:fs` are shared.
- 1.5 breaks existing tests that need fixing at migration:
  - `.resolves`, `.rejects` and `toThrow()` on an async function now return a promise. Without `await`, assertions after them run first.
  - Top-level `vi.mock()` and `jest.mock()` are hoisted above imports, and the mocked module exports only what the factory returns (spread `await importOriginal()`). Factory values must be primitives or come from `vi.hoisted()`. `mock.module()` is not hoisted. Module mocks, spies and fake timers no longer leak into the next test file; set them in a `--preload` script.
  - Files importing from `"vitest"` or with `globals = "vitest"`: a function returned from `beforeEach` is teardown (`beforeEach(() => mock.mockClear())` calls the mock; use a block body), `afterEach`/`afterAll` run in reverse, and there is no `jest` global (Testing Library `waitFor` needs `shouldAdvanceTime: true`). Import from `bun:test` to keep the old behavior.
  - `toEqual()` treats two different functions as different; `expect.stringMatching("a.c")` is a RegExp; `test.failing` no longer passes on an uncaught error; `%p`/`%o` in `test.each` titles and `expect.any(URL)` change snapshot keys. Update snapshots deliberately and review them.
  - `--coverage` no longer counts skipped branches as covered, so percentages can drop.
  - `bun test ./a .` and `bun test ../` now include the current directory.
- Test-only gotchas found in the migration:
  - A test that asserts a call made at import time needs `clearMocks = false`.
  - Request bodies in route tests need an explicit `content-type: application/json` header; Bun does not infer it.
  - antd or other async UI: use `findBy*` instead of `getBy*` for elements that appear after a render cycle.
- Coverage: bun cannot enforce statements, branches, functions and lines thresholds separately. Keep Vitest for the coverage gate and say so.

## bun compile (docs/compiler/aot.md, experimental)
- `bun compile` = `bun build --compile --aot`; `--no-aot` keeps the JIT. Type checks first. Builds only for the host platform; build takes longer, nothing cached. `bun check --aot` checks without building. Untyped code may run slower; `--explain` lists slow paths.
- Improves startup and memory of a shipped binary, not CI time.

## Builds and servers (1.5 breaking changes)
- `bun build` builds for production whatever `NODE_ENV` is, even with `--watch`; minifying stays opt-in. Pass `--development` (or `development: true`) for dev builds. `--env` inlines `.env.production`; use `--env-file` to pick another.
- `Bun.serve()` runs in production mode unless `--hot` or `--watch` is passed; `NODE_ENV=development` does not turn it back on. Dev scripts that relied on the old default need `--hot`.
- CSS targets Chrome 111, Edge 111, Firefox 114, Safari 16.4; `--css-target` (or `cssTarget`) for older browsers. `light-dark()` and `:dir()` polyfills are gone.
- `bun build --dts` and `--library` generate `.d.ts` (and a package.json for `--library`); AOT binary size grew, `--trim` shrinks it.
- Top-level await with nothing left to settle exits with code 13 (test files fail fast with the stuck import).
- `fetch()` sends the requested non-standard method (e.g. `LIST`); a missing `Bun.file()` is a 404; compressed bytes changed (hashes/shasums differ); `Intl` output changed for some locales (snapshots).

## Install and scripts
- Run TypeScript directly: `bun run file.ts` replaces `ts-node`/`tsx`. Bun loads `.env` files itself (`--env-file` to choose another); script inlining replaces `dotenv`. `bunx` replaces `npx`; `bun install` replaces `npm`/`pnpm`/`yarn`.
- `bun build` replaces esbuild and rollup bundles, and a Vite/webpack build when the output matches; it is not a dev server (keep Vite for HMR).
- `bun install --frozen-lockfile` (or `bun ci`). Cache `~/.bun/install/cache`. `--filter`, `--linker isolated`.
- The package manager rejects unknown flags; `bun publish` needs `--tag` for prereleases; `bun pm fetch`/`--offline` exist.
- `bun run --parallel --no-exit-on-error lint check build test` runs scripts concurrently with prefixed output.
- `setup-bun`: `oven-sh/setup-bun@v2` with `bun-version: "1.5.x"`.

## Images
- `oven/bun:1.5-alpine` for CI jobs (GitLab `image:`), `oven/bun:1.5` for Dockerfile build stages, Cloud Build and compose.
- Keep the final runtime stage of production images on a stable tag.
- `1.5` and `1.5-alpine` are floating minor tags: results can change between patch releases. Pin by digest or exact patch for reproducible CI and say so in the report. Never use `canary` in CI: it can be older than stable 1.5.
- Local 1.5 binary for probes: download `https://github.com/oven-sh/bun/releases/download/bun-v1.5.0/bun-darwin-aarch64.zip` (adjust platform) to `/tmp`, or `bun upgrade`. Do not leave binaries in the repo.
