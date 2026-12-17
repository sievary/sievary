"""Read checked-in review records and hash the candidate inputs they bind."""

from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat

import jsonschema
from referencing import Registry
import yaml


MAX_DOCUMENT_BYTES = 1024 * 1024


class ReviewError(Exception):
    """A review input or the local review environment cannot be used."""


class RestrictedCandidate(ReviewError):
    """A candidate was screened out of the correctness workflow."""


def read_file(path, limit=MAX_DOCUMENT_BYTES):
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise ReviewError(f"Expected a regular file: {path}")
            data = source.read(limit + 1)
    except OSError as exc:
        raise ReviewError(f"Cannot read {path}: {exc.strerror}") from exc
    if len(data) > limit:
        raise ReviewError(f"File exceeds {limit} bytes: {path}")
    return data


def unique_mapping(pairs):
    mapping = {}
    for key, value in pairs:
        if not isinstance(key, str):
            raise ValueError("Object keys must be strings")
        if key in mapping:
            raise ValueError(f"Repeated object key {key!r}")
        mapping[key] = value
    return mapping


class CandidateLoader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise ValueError("YAML aliases are unsupported")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        return unique_mapping(self.construct_pairs(node, deep=deep))


def json_bytes(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, sort_keys=True).encode()


def load_object(data, label, *, is_yaml=False):
    try:
        if is_yaml:
            value = yaml.load(data.decode("utf-8"), Loader=CandidateLoader)
        else:
            value = json.loads(data.decode("utf-8"), object_pairs_hook=unique_mapping)
        if not isinstance(value, dict):
            raise ValueError("Expected one object")
        json_bytes(value)
    except (ValueError, TypeError, RecursionError, yaml.YAMLError) as exc:
        raise ReviewError(f"Cannot parse {label}: {exc}") from exc
    return value


@lru_cache(maxsize=8)
def _schema_validator(schema_path, content):
    schema = load_object(content, schema_path)
    validator_class = jsonschema.validators.validator_for(schema)
    try:
        validator_class.check_schema(schema)
        return validator_class(schema, registry=Registry(), format_checker=jsonschema.FormatChecker())
    except jsonschema.SchemaError as exc:
        raise ReviewError(f"Invalid review schema {schema_path}: {exc.message}") from exc


def validate_schema(value, schema_path):
    # Reuse the validator across receipts, but always read the current schema bytes.
    validator = _schema_validator(schema_path, read_file(schema_path))
    problem = jsonschema.exceptions.best_match(validator.iter_errors(value))
    if problem:
        suffix = ".".join(str(part) for part in problem.absolute_path)
        raise ReviewError(f"{schema_path.stem} {suffix or 'document'}: {problem.message}")


def candidate_file(directory, name):
    relative = PurePosixPath(name)
    if (not relative.parts or str(relative) != name or relative.is_absolute()
            or ".." in relative.parts or "\x00" in name):
        raise ReviewError(f"Expected a relative candidate file path: {name!r}")
    current = directory
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise ReviewError(f"Candidate file paths cannot use symlinks: {name!r}")
    return current


@dataclass(frozen=True)
class Candidate:
    path: Path
    metadata: dict
    manifest: bytes

    def read(self, name):
        if name == "candidate.yaml":
            return self.manifest
        return read_file(candidate_file(self.path, name))

    def hashes(self, *names):
        return {name: hashlib.sha256(self.read(name)).hexdigest() for name in names}


def load_candidate(path, schemas):
    if path.is_symlink():
        raise ReviewError("Candidate directories cannot be symlinks")
    path = path.resolve()
    if not path.is_dir():
        raise ReviewError(f"Expected a candidate directory: {path}")
    manifest = read_file(path / "candidate.yaml")
    metadata = load_object(manifest, path / "candidate.yaml", is_yaml=True)
    if metadata.get("security") is True:
        raise RestrictedCandidate("Candidate is outside the correctness workflow")
    validate_schema(metadata, schemas / "candidate.schema.json")
    return Candidate(path, metadata, manifest)
