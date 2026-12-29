"""Unit tests for FareWay expense access policy."""
import pytest
from app.models import Employee, Expense
from app.permissions import can_view_expense, can_review_expense

ROLES = ['traveler', 'travel_booker', 'manager', 'finance_admin', 'owner']

@pytest.mark.parametrize('role', ROLES + ['unknown'])
@pytest.mark.parametrize('relationship', ['self', 'direct_report', 'unrelated'])
@pytest.mark.parametrize('boundary', ['same_company', 'foreign_actor', 'foreign_expense', 'wrong_employee'])
def test_expense_permissions(role, relationship, boundary):
    employee = Employee(id=10, company_id=1, role='traveler', manager_id=20)
    actor_id = {'self': 10, 'direct_report': 20, 'unrelated': 30}[relationship]
    actor = Employee(id=actor_id, company_id=2 if boundary == 'foreign_actor' else 1, role=role)
    expense = Expense(id=100, company_id=2 if boundary == 'foreign_expense' else 1,
                      employee_id=99 if boundary == 'wrong_employee' else 10)
    allowed = boundary == 'same_company' and role in ROLES
    expected_view = allowed and (relationship == 'self' or role in {'finance_admin', 'owner'}
                                  or (role == 'manager' and relationship == 'direct_report'))
    expected_review = expected_view and relationship != 'self' and role in {'manager', 'finance_admin', 'owner'}
    assert can_view_expense(actor, employee, expense) is expected_view
    assert can_review_expense(actor, employee, expense) is expected_review
