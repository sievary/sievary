# Severity rubric (G5)

Draft v0. Used by the G5 agent and checked by the owner at G9. Score each criterion from 0 to 3, using the anchor that fits best. Be conservative: when two anchors fit, take the lower one (L9: maintainers say severity gets inflated).

| Criterion | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| **Wrongness**: how far is the output from correct? | within the project's documented tolerance | precision loss beyond documented tolerance, result still usable | badly wrong value, NaN or inf where a finite answer exists, or an error raised on valid input | answer on the wrong side of a decision (sign flip, p-value across 0.05, estimate outside its valid range, probability outside [0, 1]) |
| **Silence**: does the user notice? | exception with a clear message | warning emitted | plausible-looking but odd output (NaN, obvious overflow) | silent, plausible, wrong |
| **Reach**: how ordinary is the triggering input? | contrived; no realistic data looks like this | supported edge case (extreme dtype limit, subnormals) | realistic data that some users have (large offsets such as timestamps, integer counts, tied values, zero weights) | default parameters on common data |
| **Consequence**: what breaks downstream? | nothing beyond a display | diagnostics or intermediate values | a reported statistic or estimate | conclusions or decisions (test results, fitted models, published numbers) |

**Total** = sum (0–12). Bands:

| Band | Total | Meaning |
|---|---|---|
| S1 | 10–12 | Silent wrong answers on ordinary data that can change conclusions. Rare. |
| S2 | 7–9 | Wrong results users can plausibly hit. |
| S3 | 4–6 | Real but narrow; worth a short report if the fix is small. |
| S4 | 0–3 | Cosmetic or contrived. Not forwarded by default. |

**Worth reporting** (G5 passes) requires all of:
- band S1–S3;
- the fix is a bug fix, not a behavior change that needs a deprecation cycle (those become owner-level documentation questions);
- the project would plausibly accept it under its own stated priorities (check its contributing guide and recent triage of similar issues);
- the report does not depend on behavior that the project documents as unsupported.

The G5 record must quote the anchor text it chose for each criterion and give one sentence per score.
