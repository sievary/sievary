# Gate G3: contract check

Question: is the claimed behavior a bug, or is it intended, documented, or outside supported use?

`packet.json` contains the claim (what the API returns, what the claimant says it should return, how they derived that), the documentation they cite, and the API's docstring. The library's installed source is at the path given in `packet.json` (`source_root`); you may read it.

Decide:
- `contract_violated`: does the project's own documentation (docstring, reference docs, documented definitions) promise the behavior the claim expects? A claim based on what the claimant thinks is sensible, without a documented promise, is not a violation.
- `inputs_supported`: are the triggering inputs within documented use (dtypes, ranges, shapes, argument combinations)? Inputs the docs exclude, or that callers are expected to validate first, are not supported.
- `strongest_counterargument`: the best case a maintainer could make that this is not a bug (intended design, documented limitation, accepted floating-point tolerance, unsupported input, deprecation path, known trade-off).
- `counterargument_defeated`: true only if a specific citation defeats it.
- `verdict`: pass only if contract_violated, inputs_supported and counterargument_defeated are all true. fail if the behavior is documented, intended, or the input is unsupported. inconclusive if the documentation is silent or ambiguous.

Quote sources exactly in `citations` (file path and line, or doc URL as given in the packet).
