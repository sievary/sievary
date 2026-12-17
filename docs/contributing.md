# Contribute to Sievary

You can check a calculation by hand, run a small example, examine the API contract, or verify a proposed fix. A documented explanation that retires a false alarm is a completed contribution. Use the [public intake form](https://github.com/sievary/sievary/issues/new?template=candidate.yml) for correctness claims. Remove private data first. Report security concerns privately to the affected project.

## Pick and claim one task

Choose an API from the [target list](../targets/README.md), or ask the coordinator for an open review gate. Before opening an existing case, decide if you want to do a blind reference review. That role receives only its assigned packet.

Search candidate metadata for the package and API, then look at active claims. The coordinator can do this for blind reviewers. Agree on one API question or candidate ID, the role, the worker, and an expiry in UTC. A one-hour lease is the local default. Tell the coordinator when you renew, hand off, or finish. Different reviewers can take independent roles on the same case.

Coordinate on a Sievary issue before editing shared files. A contributor working with a human coordinator can give them the claim or evidence directly. The coordinator assigns new candidate IDs before intake. [Coordination](../AGENTS.md#coordination)

## Try local intake

From the root of a checkout, validate an existing record with Python 3.12. A successful check exits zero and prints the individual intake checks. It leaves the case directory untouched.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install ./pipeline
.venv/bin/sievary validate candidates/SV-0001-gradient-byte-order
```

For a new record, provide `candidate.yaml` and `reproduce.py` in the assigned candidate directory. Put only the imports, exact inputs and library call in `claim.call`. Independent reviewers receive that snippet. Put the claimed answer and derivation in their own fields. The last line of the reproducer carries the observed and expected values. [Candidate schema](../schema/candidate.schema.json) · [Reproducer protocol](process-standard.md#the-reproducer-protocol)

The coordinator records intake with `.venv/bin/sievary gate CANDIDATE G0`, replacing `CANDIDATE` with the directory path. Use `.venv/bin/sievary status CANDIDATE` to see which gates have receipts. The dormant manual CI example runs the same read-only validator. [CLI guide](../pipeline/README.md) · [Inactive workflow](../.github/workflows/intake.yml.disabled)

## Investigate a discrepancy

1. Write down the documented contract, exact inputs, dtype and expected answer. Give an independent derivation, an exact small solution or a reference with its assumptions. Two calls that share the implementation can share the same error.
2. Run the public API on those inputs and one nearby control. Save the actual output, package and Python versions, platform, command and upstream source revision. A wheel version alone leaves the source revision unverified. For floating-point results explain the tolerance and scale, and set `claim.tolerance` to one of `exact`, `correctly rounded binary64`, `missing versus finite`, or `rtol=R, atol=A`. A float printed with `repr()` is not exact: use `correctly rounded binary64` for it.
3. Check that the input is supported. Search the tracker and release history for the mechanism. If documentation explains the result, or an existing issue covers it, send the specific citation to the coordinator and stop there.
4. For a surviving discrepancy, give the coordinator an intake record with the minimal reproducer, contract link, observed value, reference and practical consequence. Leave unknown facts explicit. Describe who proposed the case and any AI assistance. [Intake form](../.github/ISSUE_TEMPLATE/candidate.yml)

## Review and hand off

| If you take this role | Return to the coordinator |
| --- | --- |
| Blind reference | Derive the answer from the supplied call and documentation. Return the derivation before opening other evidence. If you have seen the claim, disclose it and choose another role. |
| Contract or prior art | Identify a supported input and the exact promise it would violate. Give dated searches and links, including the strongest explanation for the observed behavior. |
| Patch | Record the focused test failing on baseline, the same test passing with the minimal change, and relevant neighboring test results. Include commands and revisions. Tie each added assertion to the reported public behavior. Flag tests that require a particular implementation or an unrelated change. |
| Cold replay | Use the supplied report and a fresh environment. Record what you could reproduce and the first missing instruction or artifact if you got stuck. |

Separate the observation from what you infer. Link the evidence and say which question remains open. A candidate advances only when its required gates pass and Cinna approves it. Leave G9 records out of contributor pull requests. The review template records that handoff. [Review handoff](../.github/pull_request_template.md)
