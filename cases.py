"""Fixed examples for comparing amount, beneficiary and reviewer controls."""

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator


# Accept the plain and comma-grouped values shown in the demo, never a float.
CAD_INPUT = re.compile(r"(?:[0-9]{1,10}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,3})(?:\.[0-9]{1,2})?")
ActorId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,30}$")]


class WireCase(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str = Field(pattern=r"^WIRE-[0-9]{3}$")
    purpose: str
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: Literal["CAD"] = "CAD"
    review_date: date = date(2026, 12, 27)
    creator: ActorId = "maker-01"
    reviewer: ActorId | None = None
    instructions_changed: StrictBool = False
    independently_verified: StrictBool = False

    @field_validator("amount", mode="before")
    @classmethod
    def exact_amount(cls, value: object) -> Decimal:
        if isinstance(value, Decimal):
            return value
        if not isinstance(value, str) or not CAD_INPUT.fullmatch(value):
            raise ValueError("Enter a CAD amount with at most two decimal places")
        return Decimal(value.replace(",", ""))

    @field_validator("amount")
    @classmethod
    def as_cents(cls, value: Decimal) -> Decimal:
        # Field validation has already rejected amounts with fractional cents.
        return value.quantize(Decimal("0.01"))

    @model_validator(mode="after")
    def consistent_verification(self) -> "WireCase":
        if self.independently_verified and not self.instructions_changed:
            raise ValueError("Verification requires a reported instruction change")
        return self

    def with_amount(self, amount: str) -> "WireCase":
        """Validate an edit without changing the sample or bypassing validators."""
        return WireCase.model_validate({**self.model_dump(), "amount": amount})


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
