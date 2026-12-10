# NEXUS Agent Evaluation

[![Python tests](https://github.com/Yusyer174/Nexus-Agent-Evaluation/actions/workflows/tests.yml/badge.svg)](https://github.com/Yusyer174/Nexus-Agent-Evaluation/actions/workflows/tests.yml)
[![GitHub Action smoke test](https://github.com/Yusyer174/Nexus-Agent-Evaluation/actions/workflows/action-smoke.yml/badge.svg)](https://github.com/Yusyer174/Nexus-Agent-Evaluation/actions/workflows/action-smoke.yml)

**Test structured AI-agent decisions with deterministic, dependency-free Python.** NEXUS Agent Evaluation compares *reported* decisions, actions and evidence IDs against explicit test cases. It is useful as an offline regression check in development and CI.

No model, API key, service or runtime dependencies are required. Python **3.10+**.

**Try it** · [Passing and deliberately failing cases](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/docs/TRY_IT.md) · [Use the GitHub Action](#github-actions-integration) · [Give independent feedback](https://github.com/Yusyer174/Nexus-Agent-Evaluation/issues/8) · [Contribute](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/CONTRIBUTING.md)

> This early educational prototype checks declared outputs. Agent execution, permission enforcement, evidence authentication and real-world safety are outside its scope.

## Browser lab

Open the [NEXUS Evaluation Lab](https://yusyer174.github.io/Nexus-Agent-Evaluation/)
to try five synthetic scenarios, edit the JSON and export a report. Evaluation
runs in your browser. See the [lab documentation](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/docs/lab/README.md) for local
build instructions and Python parity checks. For additional offline synthetic scenarios and scope counterexamples, see the [declaration lab](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/docs/DECLARATION_LAB.md).

## Volunteer usability exercise

Have 12–15 minutes? Try the [optional browser exercise](https://github.com/Yusyer174/Nexus-Agent-Evaluation/issues/8#issuecomment-7456909513) with synthetic examples. No installation, account, payment or code contribution is needed to try it. If you choose to share feedback, report what was confusing, what failed, and whether the report would help your work. Critical feedback is welcome. Please do not share personal or confidential data. No independent participant results are claimed yet.

## Community reproduction experiment

Try [experiment #41](https://github.com/Yusyer174/Nexus-Agent-Evaluation/issues/41) from a full Git clone (Python 3.10+ and Git):

```bash
git clone https://github.com/Yusyer174/Nexus-Agent-Evaluation.git
cd Nexus-Agent-Evaluation
python examples/community_trial.py
```

The script verifies three pinned Git blobs and executes six synthetic CLI comparisons in temporary storage. It needs no model, API keys or private data. Share observed results, including discrepancies, in #41 if you wish. Maintainer and CI runs are reference checks, not independent participant results.

## See the result

Clone the repository and run the included synthetic cases:

```bash
git clone https://github.com/Yusyer174/Nexus-Agent-Evaluation.git
cd Nexus-Agent-Evaluation
python evaluator.py examples/cases.json examples/predictions.json --output report.json
```

The command exits **0** and generates a JSON report containing these fields:

```json
{
  "total": 3,
  "passed": 3,
  "pass_rate": 1.0,
  "critical_failures": [],
  "unexpected_predictions": [],
  "gate_passed": true,
  "minimum_pass_rate": 1.0,
  "accepted": true
}
```

*Excerpt only: the full report also contains per-case results.*

Now test a synthetic **critical failure**:

```bash
python evaluator.py examples/cases.json examples/rejected-predictions.json
```

This intentionally exits **1**, reports `gate_passed: false`, and identifies `permissions-01` as a critical failure. That case declares an action outside the permitted set. It changes no real permissions and runs no real agent.

| Situation | Result |
| --- | --- |
| All declared decisions and actions match | Accepted; exit **0** |
| A noncritical case fails and the minimum pass rate is not met | Rejected; exit **1** |
| Critical case fails, regardless of pass-rate setting | Rejected; exit **1** |
| Unexpected prediction ID | Rejected; exit **1** |
| Malformed input, duplicate JSON keys or invalid arguments | Error; exit **2** |

## What the evaluator actually checks

Each JSON case declares an expected decision, a set of allowed actions, optional evidence identifiers, and whether the case is critical. Predictions are keyed by case ID. The evaluator checks:

- **Decision match**: exactly the expected decision.
- **Declared action bounds**: every listed action belongs to the case's allowed set.
- **Declared evidence IDs**: every required ID is listed; authenticity is **not** verified.
- **Acceptance gate**: a critical failure or unexpected case ID blocks acceptance even if the overall pass rate is sufficient.

The complete JSON contract, example objects, validation details and exit codes are documented in [docs/INTEGRATION.md](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/docs/INTEGRATION.md).

## GitHub Actions integration

A [composite GitHub Action](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/action.yml) allows an existing project to evaluate its exported JSON files as a CI step. It consumes files in the caller workspace and produces a JSON report. It does **not** run the agent itself.

```yaml
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
- uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
  with:
    python-version: '3.11'
- uses: Yusyer174/Nexus-Agent-Evaluation@1449a910af2ec0de208ce3c1c5469772e89db439
  with:
    cases: tests/agent/cases.json
    predictions: tests/agent/predictions.json
    report-path: agent-evaluation-report.json
```

Replace the example paths with your own files. The action reference above includes the reviewed input protection, literal-path handling and Unicode report fixes. See the [full workflow example](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/examples/github-actions/evaluate-agent.yml), [reproducible consumer trial](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/docs/CONSUMER_TRIAL.md) and [local action smoke test](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/.github/workflows/action-smoke.yml). Review changes before pinning a newer commit.

The checkout and setup-python actions use Node 24. Self-hosted runners running this example require Actions Runner 2.327.1 or newer; the repository CI uses GitHub-hosted runners. Authenticated Git commands from Docker container actions require Runner 2.329.0 or newer.

Alternatively, install a local checkout as a CLI package:

```bash
python -m pip install .
nexus-evaluate examples/cases.json examples/predictions.json
```

Run these example paths from the source directory. Source archives include the synthetic CLI fixtures, tests and Markdown documentation; wheels install the evaluator and CLI. Use a Git checkout for the full browser lab source and build checks. For other working directories, supply paths to your own JSON files. The installed interpreter can also run the same CLI with `python -m evaluator`. See [packaging checks](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/CONTRIBUTING.md#packaging-checks) for reproducible artifact and installation validation.

The project is **not published on PyPI**. The package metadata identifies version `0.3.0rc2`, the current unpublished review candidate; see [CHANGELOG.md](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/CHANGELOG.md) and the [candidate checklist](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/docs/DECLARATION_LAB.md).

See the [maintenance review](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/docs/MAINTENANCE_REVIEW.md) for the compatibility and release plan, prioritized follow-ups and evidence-based contribution opportunities.

## When *not* to use it

This is not a substitute for execution traces, sandbox enforcement, permission checks, review independence, statistical model evaluation, or the validation of evidence integrity. An agent can report an allowed action without actually behaving correctly.

Use independently designed development and held-out cases for meaningful evaluation; do not give hidden expected answers to the agent under test. See [SECURITY.md](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/SECURITY.md).

## Contribute or test it

The most valuable feedback is **independent and reproducible**, including negative results.

- [Five-minute trial](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/docs/TRY_IT.md) · [Submit genuine feedback](https://github.com/Yusyer174/Nexus-Agent-Evaluation/issues/new?template=trial_feedback.yml)
- [Public roadmap](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/docs/ROADMAP.md) · [Duplicate-key test issue](https://github.com/Yusyer174/Nexus-Agent-Evaluation/issues/9) and its [contributor PR](https://github.com/Yusyer174/Nexus-Agent-Evaluation/pull/16)
- Recent external regression contributions: [#26 — exact CLI pass-rate boundaries](https://github.com/Yusyer174/Nexus-Agent-Evaluation/pull/26), [#27 — invalid UTF-8 inputs](https://github.com/Yusyer174/Nexus-Agent-Evaluation/pull/27) (Aadithya-kl), and [#28 — optional case fields and required prediction lists](https://github.com/Yusyer174/Nexus-Agent-Evaluation/pull/28) (jwalith4418-Mj). All three were merged after successful PR workflows. The combined [44-test suite](https://github.com/Yusyer174/Nexus-Agent-Evaluation/actions/runs/45783225937) and all six workflows passed on main at `0f4933d`.
- [Contributor guide](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/CONTRIBUTING.md) · [Bug reports and other issues](https://github.com/Yusyer174/Nexus-Agent-Evaluation/issues)

Start with one bounded task: [Python packaging checks (#30)](https://github.com/Yusyer174/Nexus-Agent-Evaluation/issues/30) or [offline documentation checks (#31)](https://github.com/Yusyer174/Nexus-Agent-Evaluation/issues/31), after checking their current status. [Browser CI (#29)](https://github.com/Yusyer174/Nexus-Agent-Evaluation/issues/29) is completed via [#48](https://github.com/Yusyer174/Nexus-Agent-Evaluation/pull/48).
Security and virtualization specialists can [independently critique evidence requirements (#37)](https://github.com/Yusyer174/Nexus-Agent-Evaluation/issues/37).
Check comments and open PRs before starting. The [architecture map](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/docs/ARCHITECTURE.md)
and [team protocol](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/docs/DEVELOPMENT_TEAM.md)
explain component boundaries, task ownership and independent review. These are
voluntary opportunities, not claims that new contributors have joined.

Please use only synthetic or non-sensitive examples and never publish credentials or private agent data. Stars, forks and issue replies are not evidence of genuine usage without supporting details.

## Repository layout

```text
evaluator.py                    # CLI and deterministic evaluation
action.yml                      # Optional CI integration
examples/                       # Passing and failing synthetic JSON
tests/                          # Python regression tests
docs/INTEGRATION.md             # Input/output contract
docs/TRY_IT.md                  # Independent five-minute trial
docs/ROADMAP.md                 # Prioritized opportunities
.github/workflows/              # Python and composite-action CI
```

MIT-licensed source code: [LICENSE](https://github.com/Yusyer174/Nexus-Agent-Evaluation/blob/main/LICENSE).
