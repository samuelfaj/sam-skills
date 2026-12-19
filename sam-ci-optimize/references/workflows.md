# Workflow patterns

Contents: GitHub Actions skeleton, GitLab CI skeleton, shards, diff-scoped PR tests, CI config validation, shipping to a protected branch, flaky retries, coverage and parallel DB suites, report template, decide-by-evidence.

## GitHub Actions skeleton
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
        with: { bun-version: "1.5.x" }
      - run: bun install --frozen-lockfile
      - run: bun lint --no-script <dirs>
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

## GitLab CI skeleton
Stages serialize: a job waits for every earlier stage unless it sets `needs`. Start independent jobs with `needs: []`.
```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
    - if: $CI_COMMIT_BRANCH

stages: [test, deploy]

.bun:
  image: oven/bun:1.5-alpine
  before_script:
    - bun install --frozen-lockfile

guardrails:
  extends: .bun
  stage: test
  needs: []
  interruptible: true
  timeout: 10m
  script:
    - bun run banlist
    - bun run i18n:parity
    - bun test scripts/ci/gitlab-ci.test.ts

backend-e2e:
  extends: .bun
  stage: test
  needs: []
  parallel: 4
  interruptible: true
  timeout: 30m
  variables:
    DB_NAME: "app_test_${CI_JOB_ID}"   # own database per job; services are per job
  services:
    - name: mysql:8.4
      alias: mysql
  script:
    - bunx playwright test --shard=$CI_NODE_INDEX/$CI_NODE_TOTAL

deploy-production:
  extends: .bun
  stage: deploy
  # no needs: waits for every test job in the test stage
  interruptible: false
  timeout: 15m
  rules:
    - if: $CI_COMMIT_BRANCH == "production"
  script:
    - ./scripts/deploy.sh
```
Rules:
- `interruptible: true` on test jobs only. Never on deploy jobs.
- `timeout` on every job.
- Each `parallel` job starts its own service containers. Make shared names unique per job (`CI_JOB_ID`).
- Keep the deploy job in a later stage (or gated with `needs` on every test job) so it runs only after all tests pass.
- Deploy and post-deploy smoke stay in the branch pipeline, not the MR pipeline.

Adapt names and commands to the real repo. Do not copy the example's jobs without checking the local gate script.

## Shards with recorded timings
Source: https://bun.com/docs/test.md#large-codebases. Matrix `shard: [1,2,3,4]`; each shard restores the last timings with `actions/cache/restore` (key prefix `bun-test-timings-`), runs:
```sh
bun test --parallel --shard=$S/4 --update-timings \
  --timings=.bun-test-timings/next/$S.json \
  $(ls .bun-test-timings/*.json 2>/dev/null | sed 's/^/--timings=/')
```
and uploads `next/$S.json`. A final job downloads all artifacts, then `actions/cache/save` under `bun-test-timings-${{ github.run_id }}`. Every shard must read the same set of timing files; writing to `next/` keeps in-flight siblings from reading half-updated data. Save timings from the default branch only if PR timings would skew them.

GitLab: the same pattern with `parallel:` and artifacts or `cache:` keyed by pipeline.

## Diff-scoped PR tests
```sh
fetch-depth: 0   # checkout, needed for the base ref
if git diff --name-only origin/$BASE...HEAD | grep -E '^(bun\.lock|package\.json|bunfig\.toml|tsconfig.*|\.github/|\.gitlab|.*(setup|preload).*)'; then
  bun test --parallel          # shared inputs changed: run all
else
  bun test --parallel --changed=origin/$BASE
fi
```
Default branch pushes always run all. Adjust the pattern to the repo's real shared inputs (test setup, fixtures, build config, generated code, CI config). `--changed` found no tests for a `package.json` change, so the all-tests fallback is required. Shard and `--changed` can combine; with zero affected files the shard job must still succeed.

## One build per pipeline
- Build job uploads `dist/` as an artifact; test jobs download it. Tests then never rebuild.
- Under `--parallel`, a `bunfig.toml` preload runs per worker, so a preload build is repeated per worker. Share one build through the artifact.

## Validate GitLab CI config
`glab ci lint` resolves `include: local` from the remote default branch, so it validates the wrong tree before the change is pushed. Validate the merged working tree instead:
1. Inline every `include` into one file, `/tmp/ci-merged.yml`.
2. Wrap it as JSON: `jq -Rs '{content: .}' /tmp/ci-merged.yml > /tmp/ci-lint.json`.
3. `glab api -X POST "projects/<enc path>/ci/lint" --input /tmp/ci-lint.json`. Check that the response has `"valid": true` and no `errors`.

Do not use `glab api -f content=@file`: it does not read the file.

Update the repo's own CI config test (for example `scripts/ci/gitlab-ci.test.ts`) to the new job names. Keep what it checks; drop only names that no longer exist, and replace them with the new ones.

## Shipping to a protected branch
Production is protected in the probe repo: a direct push is rejected by a pre-receive hook. Flow:
1. `git push origin main`.
2. `glab mr create -s main -b production -y`.
3. Wait for the MR pipeline to go green.
4. `glab mr merge <iid> -y` (no branch deletion).
5. Watch the branch pipeline, including deploy and post-deploy smoke.

Watch with a background monitor that polls the pipeline's jobs (`glab api projects/<enc>/pipelines/<id>/jobs`) and exits on the first failed job. Print only `DONE`, `FAILED` or `CANCELLED`.

## Known-flaky jobs
Retry the failed job once: `glab api -X POST projects/<enc>/jobs/<id>/retry`. Record it as a retry in the report with the original failure. Never hide it. Run the pipeline again only after the retry is recorded.

## Coverage gates and parallel DB suites
- Coverage gates: keep Vitest for the coverage thresholds (see bun-facts.md). Do not claim `bun test` speeds up a job that still runs Vitest coverage. In the probe the gate job dominated at 1000 to 1300 s and bun test did not change it.
- Integration files: the coverage run included all integration files, so a separate integration job duplicated them. Note the duplication. Do not drop a gate unless the same suites are shown to run elsewhere.
- Vitest `fileParallelism` with `maxWorkers: 4` cut local coverage from 389 s to 142 to 268 s. But 2 of 3 runs flaked on a test polling `performance_schema.data_lock_waits` (global counts across schemas; a schema-scoped filter did not fix timing under load).
- Rule: require 3 consecutive clean runs before adopting parallelism for DB suites. Otherwise revert and report.

## Report template
- Table: per job and whole pipeline, baseline versus new wall time (`duration`) and job `duration`, with the run ids. Note run-to-run variance (same job varied about ±20% between identical runs); attribute gains only when beyond noise.
- Migrations: each tool, the gate, the test or finding counts before and after, and the stability runs.
- Not migrated and why: everything JS/TS goes to Bun unless Bun lacks it. Known exceptions: Vitest coverage thresholds (statements/branches/functions/lines split), Playwright browser E2E, browser features Bun does not implement (for example `vitest/config`, Vitest browser mode), `compile --aot` for web apps. Name each one and the parity check that proved Bun could not do it.
- Open risks: floating `1.5.x` tag, flaky tests, duplicated suites.
- Retries recorded.
- State plainly if no green run was observed.

## Decide by evidence
When the gate job dominates, try in this order and measure each:
1. Shard coverage and merge the reports.
2. Fix the flaky lock-wait test, then retry parallelism under the 3-clean-runs rule.
3. Dedupe integration suites that run in both coverage and the integration job.
