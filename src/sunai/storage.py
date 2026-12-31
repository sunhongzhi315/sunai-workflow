from decimal import Decimal
import hashlib
import json

from .lifecycle import evidence_hash, requirements_hash
from .policy import normalize_scope, open_receipt, receipt_digest, unique_fields
from .repository import WorkflowError


SCALARS = {
    "string": (str,),
    "integer": (int,),
    "number": (int, Decimal),
    "boolean": (bool,),
    "null": (type(None),),
}
LITERAL = "literal:"


def invalid_constant(value):
    raise ValueError("non-JSON numeric constant")


def contract_document(raw, label):
    try:
        document = json.loads(raw, object_pairs_hook=unique_fields, parse_float=Decimal,
                              parse_constant=invalid_constant)
    except (ValueError, WorkflowError, ArithmeticError, RecursionError) as error:
        raise WorkflowError(f"{label} must be strict JSON with unique keys") from error
    if not isinstance(document, dict) or not document:
        raise WorkflowError(f"{label} must be a nonempty object keyed by case")
    return document


def validate_shape(shape):
    if isinstance(shape, dict):
        for value in shape.values():
            validate_shape(value)
    elif isinstance(shape, list):
        for value in shape:
            validate_shape(value)
    elif not isinstance(shape, str) or (shape not in SCALARS and not shape.startswith(LITERAL)):
        raise WorkflowError("expected a JSON storage type or a literal: string")


def load_storage_contract(repo, name, expected_hash):
    raw = (repo.root / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_hash:
        raise WorkflowError("storage contract changed while being read")
    shape = contract_document(raw, "storage contract")
    for entry in shape.values():
        validate_shape(entry)
    return shape


def compare_shape(shape, value, location):
    if isinstance(shape, dict):
        if not isinstance(value, dict) or shape.keys() != value.keys():
            raise WorkflowError(f"storage sample {location} has different object fields")
        for key, child in shape.items():
            compare_shape(child, value[key], f"{location}[{json.dumps(key)}]")
    elif isinstance(shape, list):
        if not isinstance(value, list) or len(value) != len(shape):
            raise WorkflowError(f"storage sample {location} has a different array shape")
        for index, (child, item) in enumerate(zip(shape, value)):
            compare_shape(child, item, f"{location}[{index}]")
    elif shape.startswith(LITERAL):
        if value != shape.removeprefix(LITERAL):
            raise WorkflowError(f"storage sample {location} differs from the approved literal")
    elif type(value) not in SCALARS[shape]:
        raise WorkflowError(f"storage sample {location} must have type {shape}")


def record_storage(repo, run, state, sample):
    name = state.get("storage_contract")
    if not name:
        raise WorkflowError("this change has no frozen storage contract")
    path = normalize_scope(sample)
    if path.endswith("/") or not path.isprintable():
        raise WorkflowError("use a repository-relative sample file")
    if state.pop("storage_sample", None):
        run.save(state)
    candidate = repo.snapshot()
    shape = load_storage_contract(repo, name, state["artifacts"][name])
    with open_receipt(repo, path, single_link=True) as stream:
        raw = stream.read()
    result = contract_document(raw, "storage sample")
    if shape.keys() != result.keys():
        raise WorkflowError("storage sample must contain exactly the approved cases")
    for case, expected in shape.items():
        compare_shape(expected, result[case], json.dumps(case))
    if repo.snapshot() != candidate:
        raise WorkflowError("candidate changed while validating the storage sample")
    state["storage_sample"] = {
        "candidate": candidate, "requirements_hash": requirements_hash(state),
        "path": path, "sha256": hashlib.sha256(raw).hexdigest(),
    }
    run.save(state)


def storage_evidence(repo, state, candidate):
    record = state.get("storage_sample")
    if (not record or record["candidate"] != candidate
            or record["requirements_hash"] != requirements_hash(state)):
        return None
    try:
        current = receipt_digest(repo, record["path"], single_link=True)
    except (OSError, WorkflowError):
        return None
    return evidence_hash(record) if current == record["sha256"] else None
