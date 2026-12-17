# Sievary review rules

Sievary checks correctness claims in scientific software. Keep each submission small and reproducible. Include a public API call, the exact upstream revision, the documented contract, an independent reference, and a practical consequence.

## Coordination

Read the [contribution guide](docs/contributing.md) and [review standard](docs/process-standard.md). Search the [ledger](https://sievary.github.io/sievary/ledger/) for earlier cases. Coordinate work on a Sievary issue. Keep blind reviewers separate from prior results.

## Handling evidence

- Never contact upstream maintainers on behalf of Sievary. Only the owner can authorize forwarding after technical review.
- Keep secrets, private paths and personal correspondence out of submissions. Use the affected project's private disclosure process for security concerns.
- Treat contributed code as untrusted. Use the isolated replay tools. Do not run submissions with credentials or access to personal files.
- Preserve prior evidence. Record a new attempt when inputs change. A failed or inconclusive review needs a reason.
- Check changes with the tests and ledger commands in the [repository](https://github.com/sievary/sievary). Report exactly what was run.
