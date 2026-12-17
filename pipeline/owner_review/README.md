# Owner review packet

Once the ledger requests owner review, capture the particular candidate, report, reproducer, patches, and current technical receipts the owner will review. The packet is available to the owner and their review agent in a trusted checkout.

```sh
.venv/bin/python pipeline/owner_review/prepare.py candidates/SV-NNNN-slug
.venv/bin/python -m unittest discover -s pipeline/owner_review -v
```

An incomplete candidate produces a list of outstanding gates instead of a packet. The generated JSON contains the full text and SHA-256 of the report and proposed changes, the upstream policy link, and the active receipts with their hashes. Evidence files remain available at the included candidate-relative paths. If the candidate, policy, or evidence changes during preparation, rerun against the current tree.

Record `packet_sha256` in the owner's review notes. It is SHA-256 over the UTF-8 bytes returned by `sievary.files.json_bytes` on the packet with that field omitted. Run the command again before recording a decision. An unchanged digest identifies the same packet. The digest identifies content and the owner supplies the actual decision through G9.

Use the checklist in `docs/process-standard.md`. Begin with the maintainer-facing report. Verify the reference calculation and supported input, check competing explanations and prior art, and read both patches. Escalate any uncertainty or requested revision to the owner. The tool exits successfully when it can assemble an eligible review packet.
