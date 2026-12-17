# Owner review

Once G0 through G8 pass, only the owner decides whether to forward a report. Use a trusted checkout of [Sievary](https://github.com/sievary/sievary) with the [review environment](../README.md) installed. No signing key or enrollment is needed.

Read the report first, then check the reference calculation, supported input, competing explanations, prior art and both patches. The [SV-0052 page](https://sievary.github.io/sievary/candidates/sv-0052/) shows one example. In a terminal at the repository root, substitute the submission ID or its directory in this command.

```sh
.venv/bin/python pipeline/owner_review/decide.py SV-0052
```

Answer the five questions in the [review standard](../../docs/process-standard.md). Choose `approve` only if all five answers are yes. For `revise` or `reject`, give a short reason suitable for publication. Choose `cancel` or press Ctrl+C at a prompt to leave the evidence untouched.

The command rechecks the packet and appends a numbered G9 record locally. Review the new record before committing it. Nothing is posted upstream. The owner handles any forwarding personally.

## Inspect a packet without deciding

```sh
.venv/bin/python pipeline/owner_review/prepare.py SV-0052
```

This prints the report, reproducer, proposed changes, project policy link and current evidence summaries as JSON. An incomplete submission lists the outstanding gates. A reviewer can help inspect this packet without recording a decision.

The ledger reconstructs the packet and checks its hash, the reviewed files, every current technical receipt and the decision record. Changes require another review. Hashes check content and cannot identify who typed a decision. Only the owner's decisions published on the [official main branch](https://github.com/sievary/sievary/tree/main) count for Sievary. Keep G9 records out of contributor pull requests.
