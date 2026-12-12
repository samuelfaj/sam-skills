# Workflow patterns

Contents: pipeline skeleton, shards with timings, diff-scoped PR tests, final gate.

## Pipeline skeleton
```yaml
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
jobs:
  lint:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
      - uses: oven-sh/setup-bun@v2
        with: { bun-version: canary }
      - run: bun install --frozen-lockfile
      - run: bun lint
      - run: bun fmt --check
  typecheck:
    # same setup, plus actions/cache on **/*.bun-check.tsbuildinfo
    steps: [ ..., { run: bun check -i } ]
  build:
    # builds once; upload-artifact for jobs that need the app
  test:
    # matrix of shards, see below
  ci-ok:
    needs: [lint, typecheck, build, test]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - run: test "${{ contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled') }}" = false
```
Jobs have no `needs` between them. `ci-ok` is the single required check.

## Shards with recorded timings
Source: https://bun.com/docs/test.md#large-codebases. Matrix `shard: [1,2,3,4]`; each shard restores the last timings with `actions/cache/restore` (key prefix `bun-test-timings-`), runs:
```sh
bun test --parallel --shard=$S/4 --update-timings \
  --timings=.bun-test-timings/next/$S.json \
  $(ls .bun-test-timings/*.json 2>/dev/null | sed 's/^/--timings=/')
```
and uploads `next/$S.json`. A final job downloads all artifacts, then `actions/cache/save` under `bun-test-timings-${{ github.run_id }}`. Every shard must read the same set of timing files; writing to `next/` keeps in-flight siblings from reading half-updated data. Save timings from the default branch only if PR timings would skew them.

## Diff-scoped PR tests
```sh
fetch-depth: 0   # checkout, needed for the base ref
if git diff --name-only origin/$BASE...HEAD | grep -E '^(bun\.lock|package\.json|bunfig\.toml|tsconfig.*|\.github/|.*(setup|preload).*)'; then
  bun test --parallel          # shared inputs changed: run all
else
  bun test --parallel --changed=origin/$BASE
fi
```
Default branch pushes always run all. Adjust the pattern to the repo's real shared inputs (test setup, fixtures, build config, generated code). `--changed` found no tests for a `package.json` change, so the all-tests fallback is required. Shard and `--changed` can combine; with zero affected files the shard job must still succeed.

## One build per process
- Job-level: `build` uploads `dist/`; test jobs download it. Tests then never rebuild.
- In-process: a `bunfig.toml` `[test] preload` that builds once and caches the promise in a module-level variable. Each `--parallel` worker is its own process, so use the artifact there.
