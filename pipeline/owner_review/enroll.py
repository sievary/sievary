"""Enroll one owner-controlled SSH public key for G9. Never read a private key."""

import argparse
from pathlib import Path
import subprocess
import sys

from prepare import REPO
from sievary.ledger import G9_NAMESPACE, G9_PRINCIPAL, allowed_signers_path


def enrollment(public_key):
    fields = public_key.split()
    if len(public_key.splitlines()) != 1 or len(fields) < 2 or fields[0] not in {
        "ssh-ed25519", "sk-ssh-ed25519@openssh.com",
    }:
        raise ValueError("Expected a single Ed25519 or hardware Ed25519 public key")
    key = " ".join(fields[:2])
    result = subprocess.run(["ssh-keygen", "-lf", "-"], input=key + "\n",
                            capture_output=True, text=True)
    if result.returncode:
        raise ValueError("Invalid SSH public key")
    return result.stdout.split()[1], f'{G9_PRINCIPAL} namespaces="{G9_NAMESPACE}" {key}\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public_key", type=Path)
    args = parser.parse_args()
    if not sys.stdin.isatty() or not sys.stdout.isatty() or args.public_key.suffix != ".pub":
        parser.error("Run in a terminal and supply the owner's .pub file")
    path = allowed_signers_path(REPO / "schema")
    try:
        if path.exists():
            parser.error("An owner key is already enrolled. Review rotation separately.")
        fingerprint, line = enrollment(args.public_key.read_text())
        print(f"Compare with your own key fingerprint: {fingerprint}")
        if input("Type the fingerprint to enroll this key: ").strip() != fingerprint:
            parser.error("Fingerprint mismatch. No key enrolled.")
        path.parent.mkdir(exist_ok=True)
        with path.open("x") as output:
            output.write(line)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Enrolled {path}. Review and commit the public signer before recording decisions.")


if __name__ == "__main__":
    main()
