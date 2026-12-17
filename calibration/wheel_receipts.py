"""Verify a local scientific distribution against the wheel used to install it."""

import hashlib
import json
from zipfile import ZipFile


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_installation(wheel, dist):
    wheel_digest = digest(wheel)
    direct = json.loads((dist / "direct_url.json").read_bytes())
    if direct["archive_info"]["hashes"]["sha256"] != wheel_digest:
        raise ValueError(f"The installed distribution does not identify {wheel.name}")
    with ZipFile(wheel) as archive:
        for member in archive.infolist():
            if member.is_dir() or member.filename == f"{dist.name}/RECORD":
                continue
            with archive.open(member) as stream:
                expected = hashlib.file_digest(stream, "sha256").hexdigest()
            if digest(dist.parent / member.filename) != expected:
                raise ValueError(f"Installed file differs from {wheel.name}: {member.filename}")
    return {"wheel_sha256": wheel_digest, "installed_record_sha256": digest(dist / "RECORD")}
