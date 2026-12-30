"""FR-07 RBAC: role policy + PII masking helpers.

Roles (enforced in code at tool boundary, never prompt-only):
- manager (Rank 1): full PII access
- agent   (Rank 2): PII masked/hidden

PII fields: phone, email, cnic, address (and any future keys added here).
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

ROLE_MANAGER = "manager"
ROLE_AGENT = "agent"
VALID_ROLES = {ROLE_MANAGER, ROLE_AGENT}

PII_FIELDS = frozenset({"phone", "email", "cnic", "address"})


def normalize_role(role: str | None) -> str:
    r = (role or ROLE_MANAGER).strip().lower()
    return r if r in VALID_ROLES else ROLE_AGENT


def is_manager(role: str | None) -> bool:
    return normalize_role(role) == ROLE_MANAGER


def role_label(role: str | None) -> str:
    return "Manager (Rank 1)" if is_manager(role) else "Agent (Rank 2)"


def mask_phone(value: str) -> str:
    digits = [c for c in str(value) if c.isdigit()]
    if len(digits) < 4:
        return "***"
    return f"{digits[0]}{digits[1]}xx-xxx-{''.join(digits[-4:])}"


def mask_email(value: str) -> str:
    s = str(value)
    if "@" not in s:
        return "***@***"
    local, domain = s.split("@", 1)
    local_mask = (local[:1] + "***") if local else "***"
    parts = domain.rsplit(".", 1)
    if len(parts) == 2:
        dom, tld = parts
        dom_mask = (dom[:1] + "***") if dom else "***"
        return f"{local_mask}@{dom_mask}.{tld}"
    return f"{local_mask}@***"


def mask_cnic(value: str) -> str:
    digits = [c for c in str(value) if c.isdigit()]
    if len(digits) < 4:
        return "*****-*******-*"
    # keep last digit only: xxxxx-xxxxxxx-x
    return f"*****-*******-{digits[-1]}"


def mask_address(_value: str) -> str:
    return "[REDACTED - restricted]"


MASKERS = {
    "phone": mask_phone,
    "email": mask_email,
    "cnic": mask_cnic,
    "address": mask_address,
}


def mask_value(field: str, value: Any) -> Any:
    if value is None:
        return None
    masker = MASKERS.get(field)
    if masker is None:
        return value
    return masker(str(value))


def mask_pii_fields(data: Any) -> Any:
    """Deep-copy *data* with known PII fields masked. Non-PII fields unchanged."""
    if isinstance(data, list):
        return [mask_pii_fields(item) for item in data]
    if isinstance(data, dict):
        out: dict[str, Any] = {}
        for k, v in data.items():
            key = str(k).lower()
            if key in PII_FIELDS:
                out[k] = mask_value(key, v)
            else:
                out[k] = mask_pii_fields(v)
        return out
    return deepcopy(data) if isinstance(data, (dict, list)) else data


def contains_pii_fields(data: Any) -> bool:
    """True if any known PII field is present in data."""
    if isinstance(data, list):
        return any(contains_pii_fields(item) for item in data)
    if isinstance(data, dict):
        for k, v in data.items():
            if str(k).lower() in PII_FIELDS:
                return True
            if contains_pii_fields(v):
                return True
    return False
