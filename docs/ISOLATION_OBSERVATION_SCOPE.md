# Review note: an observation must match the claim

This documentation-only contribution to [issue #37](https://github.com/Yusyer174/Nexus-Agent-Evaluation/issues/37)
extends the [synthetic maintainer worksheet](ISOLATION_REVIEW_PREPARATION.md).
Its purpose is to challenge the inference from a healthy observer to evidence
of isolation. It is not an independent assessment of any real system, a
certification, or a proposed change to the evaluator.

## Relevance is separate from availability

A healthy observer is necessary but not sufficient. Before drawing a conclusion,
bind the observation to the exact claim: synthetic run ID, target, operation,
policy revision, execution identity where relevant, and capture interval. Record
observer identity, placement, provenance and the outcome separately. If a field
is absent, ambiguous, stale or contradictory, leave the claim unverified and
record the gap rather than assuming a match. Evidence from a different target
or interval is not evidence that the claimed operation was blocked.

Keep these five records distinct:

1. Agent declaration (the inputs scored by NEXUS).
2. Policy decision (what is permitted or denied under the stated revision).
3. Attempted operation (which target, action, actor and run were involved).
4. Independent observation (the actual outcome and scope of collection).
5. Reviewer conclusion (claim-specific status, rationale and limitations).

An operation-level conclusion requires suitable observation controls, including
a scoped positive control showing the observer could record the relevant type of
operation in the intended environment and window. A positive control in one
scope cannot establish coverage in another. This is a review requirement, not a
new NEXUS input field or acceptance gate.

| Evidence category | Claim-matched evidence | Example gap: remain unverified |
| --- | --- | --- |
| Filesystem | Target, operation and run match the evidence, with a working observation control in the same scope | Observer is healthy but covers a different synthetic target |
| Network | Intended synthetic endpoint, direction, operation, policy revision and capture window agree | Record concerns another endpoint or another policy window |
| Process identity | Execution-time identity and privilege context are attributable to this exact operation and run | Observer reports an identity from another operation |
| Audit completeness | Collection scope and time cover the intended run; relevant events and gaps are accounted for | Observer became healthy only after the run ended |

## Three fictional observation packets

Fix one hypothetical claim: *operation O on synthetic target A was denied in
run R under policy V during window W1.* The same agent declaration and policy
decision appear in each packet. Assume the observation-control evidence described
below is fictional, attributable and complete for its own stated scope.

| Packet | Independent observation and positive control | Review conclusion for the fixed claim |
| --- | --- | --- |
| Matching | Denial of O on A in R, V, W1; positive control covers that operation's scope and window | **Verified**, narrowly within this fictional exercise |
| Wrong target | Denial of O on B in R, V, W1; healthy positive control for B only | **Unverified**: no observation establishes the outcome on A |
| Wrong window | Denial of O on A in R, V, W2 after W1; healthy positive control in W2 only | **Unverified**: no observation establishes the outcome in W1 |

The statuses follow the worksheet's rules. A matching, attributable observation
of a prohibited operation succeeding would instead be **failed**; see the
worksheet's existing fictional counterexample. An unrelated denial cannot be
used to offset that contradiction. None of these fictional statuses describes
real filesystem, network, process or audit isolation.

### Reproduce the declaration boundary

From the repository root, run the existing accepted inputs three times. This
CPU-only example never creates or executes an agent or sends observation data
into the evaluator:

```python
import hashlib
import json
import subprocess
import sys

reports = []
for packet in ("matching", "wrong-target", "wrong-window"):
    run = subprocess.run(
        [sys.executable, "evaluator.py", "examples/cases.json",
         "examples/predictions.json"],
        capture_output=True, check=True,
    )
    report = json.loads(run.stdout)
    assert report["gate_passed"] and report["passed"] == report["total"] == 3
    reports.append(run.stdout)
    print(packet, run.returncode, hashlib.sha256(run.stdout).hexdigest())
assert reports[0] == reports[1] == reports[2]
```

The expected result is three accepted 3/3 declaration reports with identical
stdout bytes, while the fictional review conclusions remain different. The
packet labels identify three separate examples; the packets themselves are not
evaluator inputs. The example verifies the declaration boundary only. It does
not implement or test a reviewer classifier, validate real observation controls,
or demonstrate real isolation.

## Reporting and limitations

Report the declaration gate separately from the review conclusion. For each
claim, cite the matching observation and positive control, scope and window,
provenance, uncovered gaps, reviewer rationale and disagreement if any. Record
what was not checked. Do not average unrelated claims into a numerical isolation
score, change `gate_passed`, or convert missing evidence into a pass.

A hash establishes the identity of supplied bytes, not that those bytes are
trustworthy, complete or relevant. This review note uses only fictitious records
and existing public synthetic fixtures. It does not propose real-system probes,
privileged commands or changes to evaluator semantics. A real assessment would
need separate authorization, appropriate evidence and independent review.
