"""Recompute a browser evidence file with the independent Python rules.

This checks consistency with the fictional cases, not who created the file.
"""

import json
import sys
from datetime import date
from decimal import Decimal

from cases import CASES, WireCase
from controls import evaluate, rules_on


def record(wire: WireCase) -> dict:
    result = evaluate(wire)
    edition, threshold = rules_on(wire.review_date)
    clauses = {c.code: c for c in edition.clauses}
    return {
        "amount": int(result.amount * 100),
        "date": result.review_date.isoformat(),
        "changed": wire.instructions_changed,
        "conflict": wire.creator == wire.reviewer,
        "version": result.policy_version,
        "effective": result.policy_effective.isoformat(),
        "threshold": int(threshold * 100),
        "outcome": result.outcome.value,
        "findings": [{**clauses[f.code].model_dump(), "triggered": f.triggered}
                     for f in result.findings],
    }


def verify(report: dict) -> int:
    sample = next((c for c in CASES if c.case_id == report["caseId"]), None)
    rows, active = report["history"], report["active"]
    if (not sample or not isinstance(rows, list) or not 1 <= len(rows) <= 30
            or type(active) is not int or not 0 <= active < len(rows)):
        raise ValueError("Unknown wire or invalid history")
    expected = [record(sample)]
    for row in rows[1:]:
        amount = row["amount"]
        if type(amount) is not int or not 1 <= amount <= 999999999999:
            raise ValueError("Invalid cents")
        wire = WireCase(
            case_id=sample.case_id, purpose=sample.purpose,
            amount=Decimal(amount) / 100, review_date=date.fromisoformat(row["date"]),
            instructions_changed=row["changed"], creator=sample.creator,
            reviewer=sample.creator if row["conflict"] else None,
        )
        expected.append(record(wire))
    canonical = {
        "format": "policy-desk/1", "mode": "fictional offline simulation",
        "currency": "CAD", "amountUnit": "cents", "caseId": sample.case_id,
        "active": active, "history": expected,
    }
    # JSON distinguishes true from 1 even though Python equality does not.
    if json.dumps(canonical, sort_keys=True) != json.dumps(report, sort_keys=True):
        raise ValueError("Evidence does not match the simulator")
    return len(rows)


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Ambiguous JSON")
    return result


if __name__ == "__main__":
    try:
        data = sys.stdin.buffer.read(131073)
        if len(data) > 131072:
            raise ValueError("Oversized report")
        count = verify(json.loads(data, object_pairs_hook=unique_fields))
    except (KeyError, TypeError, ValueError, RecursionError):
        sys.exit("Invalid or inconsistent Policy Desk evidence")
    print(f"Reproduced {count} fictional review records")
