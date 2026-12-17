# Local review CLI

Run from the Sievary checkout. Setup installs the CLI into a separate Python 3.12 environment. PyYAML reads candidate manifests and jsonschema enforces the committed contracts.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -e pipeline
.venv/bin/sievary validate candidates/SV-0001-gradient-byte-order
.venv/bin/sievary gate candidates/SV-0001-gradient-byte-order G0
.venv/bin/sievary reproduce candidates/SV-0001-gradient-byte-order
.venv/bin/sievary reproduce candidates/SV-0001-gradient-byte-order --main-review-root /path/to/main-build-review-root
.venv/bin/sievary status candidates/SV-0001-gradient-byte-order
.venv/bin/sievary ledger
.venv/bin/python -m unittest discover -s pipeline/tests -v
```

Successful validation and passing gates exit `0`. Bad inputs and failed gates exit `2`. A locally recorded inconclusive replay exits `3`. `status` and `ledger` print JSON, with per-gate status and receipt freshness. They report evidence errors alongside otherwise readable records. An intake screened out by `security: true` is omitted from the ledger.

`reproduce` uses the named Python environment from `~/sc-review` for the pinned revision. `--review-root` changes that root. `--main-review-root` adds a separate installation. The CLI resolves `refs/heads/main` over HTTPS when you supply a main root. The Linux runner requires Bubblewrap and a systemd user manager. It passes the captured reproducer and the named environment into a network-isolated sandbox with bounded time, writable scratch space, memory and output. Prepare trusted review installations independently of candidate submissions.

G1 binds the package's full runtime Git metadata to the pinned revision and the live main revision. A successful single-wheel replay remains inconclusive when main is missing. A verified pinned run that agrees with the reference refutes the submitted claim. A verified absent discrepancy at main is recorded as already fixed if the pinned run reproduced it. The record labels its provenance as runtime Git metadata. It does not attest to a reproducible wheel build. NumPy, SciPy, pandas and Torch expose metadata supported by this runner. R needs a separate backend.

Gate commands append evidence in `evidence/`. The ledger checks schema, record and input hashes where supplied, and latest attempts per lane. Editing an input makes the corresponding attempt stale. Automated gates stop at G8. Only the owner runs the separate [interactive review command](https://github.com/sievary/sievary/blob/main/pipeline/owner_review/README.md) to record a G9 decision.
