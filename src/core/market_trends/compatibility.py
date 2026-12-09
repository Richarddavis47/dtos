"""Fail-closed comparison identity for sparse Market observations.

An opaque context hash or a matching legacy normalization version alone is not
evidence that two numbers have the same meaning. Never infer units from prices.
"""
from __future__ import annotations

import re
from typing import Any

FIELDS = ("value_concept", "value_scale", "format_key", "methodology")
_VERSIONED_METHOD = re.compile(r"\d+\.\d+\.\d+:([a-f0-9]{64})")


def comparison_identity(row: dict[str, Any]) -> tuple[str, ...] | None:
    semantic = row.get("comparison_semantics") or {}
    if not isinstance(semantic, dict):
        return None
    values = tuple(semantic.get(name) for name in FIELDS)
    if not all(isinstance(value, str) and value.strip() and value.casefold() not in
               {"unknown", "unavailable"} for value in values):
        return None
    # Provider membership is part of the measured market, not evidence of
    # independent consensus. This also prevents raw cross-provider comparisons.
    providers = tuple(sorted(set(row.get("providers") or ())))
    if not providers:
        return None
    return (*values, *providers)


def comparison_reasons(rows: list[dict[str, Any]]) -> tuple[str, ...]:
    if not rows:
        return ()
    reasons = []
    identities = [comparison_identity(row) for row in rows]
    methods = {row.get("model_version") for row in rows if row.get("model_version")}
    if len(methods) > 1 and identities[0] is not None and all(identity == identities[0] for identity in identities):
        # The checkpoint stamp includes the app release and a methodology digest.
        # Only compare across releases when the explicit price basis and the
        # recorded methodology digest agree. Leave legacy stamps as recorded.
        versioned = [_VERSIONED_METHOD.fullmatch(str(method)) for method in methods]
        if all(versioned):
            methods = {match[1] for match in versioned}
    explicit_methods = {semantic["methodology"] for row in rows
                        for semantic in (row.get("comparison_semantics"),)
                        if isinstance(semantic, dict) and isinstance(semantic.get("methodology"), str)}
    if len(methods) > 1 or len(explicit_methods - {None}) > 1:
        reasons.append("METHODOLOGY_VERSION_CHANGED")
    if any(identity is None for identity in identities):
        reasons.append("COMPARABLE_HISTORY_UNAVAILABLE")
    elif len(set(identities)) > 1:
        reasons.append("INCOMPATIBLE_OBSERVATION_BOUNDARY")
    contexts = {row.get("market_context_id") for row in rows if row.get("market_context_id")}
    normalizations = {row.get("normalization_version") for row in rows if row.get("normalization_version")}
    if len(contexts) > 1 or len(normalizations) > 1:
        reasons.append("INCOMPATIBLE_OBSERVATION_BOUNDARY")
    return tuple(dict.fromkeys(reasons))
