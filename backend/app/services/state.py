"""Review state machine: suggested -> confirmed | rejected. Nothing else is allowed."""
from app.enums import ReviewStatus
from app.utils.exceptions import Conflict

ALLOWED = {ReviewStatus.SUGGESTED: {ReviewStatus.CONFIRMED, ReviewStatus.REJECTED},
           ReviewStatus.CONFIRMED: set(), ReviewStatus.REJECTED: set()}


def ensure_transition(current: str, target: str) -> None:
    if ReviewStatus(target) not in ALLOWED[ReviewStatus(current)]:
        raise Conflict(f"Cannot change a '{current}' item to '{target}'")
