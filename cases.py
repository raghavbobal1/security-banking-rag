"""Fixed examples for comparing amount, beneficiary and reviewer controls."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class WireCase(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str = Field(pattern=r"^WIRE-[0-9]{3}$")
    purpose: str
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: Literal["CAD"] = "CAD"
    review_date: date = date(2026, 12, 27)
    creator: str = "maker-01"
    reviewer: str | None = None
    instructions_changed: bool = False
    independently_verified: bool = False


CASES = (
    WireCase(case_id="WIRE-101", purpose="Equipment invoice", amount="9999.00"),
    WireCase(case_id="WIRE-102", purpose="Lease deposit", amount="10000.00"),
    WireCase(
        case_id="WIRE-103", purpose="Supplier update", amount="4200.00",
        instructions_changed=True,
    ),
    WireCase(
        case_id="WIRE-104", purpose="Inventory purchase", amount="18400.50",
        reviewer="maker-01",
    ),
)
