from typing import Any, Literal

from pydantic import BaseModel

Status = Literal["Pass", "Fail", "Refer", "Unknown"]


class RuleResult(BaseModel):
    rule_id: str
    kind: Literal["rule", "check"]
    text: str
    value: Any = None  # applicant's value (left side of the main comparison)
    limit: Any = None  # policy limit (right side)
    operator: str | None = None
    value_display: str = "-"
    limit_display: str = "-"
    status: Status
    waivable: bool
    inputs_missing: list[str] = []
    citation: dict[str, Any]


class Explanation(BaseModel):
    text: str
