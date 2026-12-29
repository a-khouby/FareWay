"""Expense access policy. Actors must come from trusted authentication, not request input."""
from app.models import Employee, Expense

ROLES = frozenset({"traveler", "travel_booker", "manager", "finance_admin", "owner"})


def can_view_expense(actor: Employee, employee: Employee, expense: Expense) -> bool:
    """Deny unknown roles and inconsistent or cross-company records."""
    if actor.role not in ROLES:
        return False
    if actor.company_id != employee.company_id or actor.company_id != expense.company_id:
        return False
    if expense.employee_id != employee.id:
        return False
    if actor.id == employee.id:
        return True
    if actor.role in {"finance_admin", "owner"}:
        return True
    return actor.role == "manager" and employee.manager_id == actor.id


def can_review_expense(actor: Employee, employee: Employee, expense: Expense) -> bool:
    """No self-approval; only assigned managers or company finance/owners."""
    return (
        actor.id != employee.id
        and actor.role in {"manager", "finance_admin", "owner"}
        and can_view_expense(actor, employee, expense)
    )
