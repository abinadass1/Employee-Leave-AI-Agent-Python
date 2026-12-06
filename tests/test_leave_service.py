
import pytest

from src.services.leave_service import (
    get_employee,
    get_leave_balance,
    get_company_holidays,
    get_leave_policy,
    calculate_leave_days,
    validate_leave_request,
    create_pending_leave_request,
    confirm_leave_request,
)


def test_get_employee():
    employee = get_employee("EMP001")

    assert employee is not None
    assert employee["employee_id"] == "EMP001"


def test_get_leave_balance():
    result = get_leave_balance("EMP001")

    assert result["employee_id"] == "EMP001"
    assert "casual" in result["leave_balance"]
    assert "sick" in result["leave_balance"]
    assert "earned" in result["leave_balance"]


def test_get_company_holidays():
    holidays = get_company_holidays()

    assert isinstance(holidays, list)
    assert len(holidays) > 0


def test_get_leave_policy():
    policy = get_leave_policy("casual")

    assert policy is not None
    assert policy["max_days_per_request"] == 3
    assert policy["minimum_notice_days"] == 2


def test_calculate_leave_days_excludes_weekends():
    from datetime import date

    # Monday to Friday: five working days.
    days = calculate_leave_days(
        date(2026, 12, 7),
        date(2026, 12, 11)
    )

    assert len(days) == 5


def test_invalid_employee():
    result = validate_leave_request(
        employee_id="INVALID001",
        leave_type="casual",
        start_date="2026-12-21",
        end_date="2026-12-22"
    )

    assert result["success"] is False


def test_invalid_employee():
    result = validate_leave_request(
        employee_id="INVALID001",
        leave_type="casual",
        start_date="2026-12-21",
        end_date="2026-12-22"
    )

    assert "error" in result
    assert "not found" in result["error"]


def test_invalid_leave_type():
    result = validate_leave_request(
        employee_id="EMP001",
        leave_type="special",
        start_date="2026-12-21",
        end_date="2026-12-22"
    )

    assert "error" in result
    assert "Invalid leave type" in result["error"]


def test_invalid_date_range():
    result = validate_leave_request(
        employee_id="EMP001",
        leave_type="casual",
        start_date="2026-12-22",
        end_date="2026-12-21"
    )

    assert result["valid"] is False
    assert "End date cannot be before start date" in result["error"]


import json
import pytest
from pathlib import Path
from datetime import date, timedelta

import src.services.leave_service as leave_service


@pytest.fixture
def isolated_data(tmp_path, monkeypatch):
    """Use temporary JSON files instead of real employee data."""

    data_dir = tmp_path / "data"
    data_dir.mkdir()

    employees = [
        {
            "employee_id": "TEST001",
            "name": "Test Employee",
            "department": "Testing",
            "leave_balance": {
                "casual": 8,
                "sick": 5,
                "earned": 10
            }
        }
    ]

    holidays = []

    policies = {
        "casual": {
            "max_days_per_request": 3,
            "minimum_notice_days": 2,
            "requires_medical_certificate": False
        },
        "sick": {
            "max_days_per_request": 5,
            "minimum_notice_days": 0,
            "requires_medical_certificate": True
        },
        "earned": {
            "max_days_per_request": 10,
            "minimum_notice_days": 7,
            "requires_medical_certificate": False
        }
    }

    (data_dir / "employees.json").write_text(
        json.dumps(employees), encoding="utf-8"
    )
    (data_dir / "holidays.json").write_text(
        json.dumps(holidays), encoding="utf-8"
    )
    (data_dir / "leave_policies.json").write_text(
        json.dumps(policies), encoding="utf-8"
    )
    (data_dir / "leave_requests.json").write_text(
        json.dumps([]), encoding="utf-8"
    )

    monkeypatch.setattr(leave_service, "DATA_DIR", data_dir)

    return data_dir


def test_create_pending_leave_request(isolated_data):
    start = date.today() + timedelta(days=10)
    end = start + timedelta(days=1)

    result = leave_service.create_pending_leave_request(
        "TEST001",
        "casual",
        start.isoformat(),
        end.isoformat()
    )

    assert result["success"] is True
    assert result["request"]["status"] == "PENDING_CONFIRMATION"
    assert result["request"]["total_days"] == 2

    balance = leave_service.get_leave_balance("TEST001")
    assert balance["leave_balance"]["casual"] == 8


def test_confirm_leave_request(isolated_data):
    start = date.today() + timedelta(days=10)
    end = start + timedelta(days=1)

    created = leave_service.create_pending_leave_request(
        "TEST001",
        "casual",
        start.isoformat(),
        end.isoformat()
    )

    request_id = created["request"]["request_id"]

    result = leave_service.confirm_leave_request(
        request_id,
        "TEST001"
    )

    assert result["success"] is True
    assert result["status"] == "APPROVED"
    assert result["remaining_balance"] == 6

    balance = leave_service.get_leave_balance("TEST001")
    assert balance["leave_balance"]["casual"] == 6


def test_duplicate_confirmation_is_prevented(isolated_data):
    start = date.today() + timedelta(days=10)
    end = start + timedelta(days=1)

    created = leave_service.create_pending_leave_request(
        "TEST001",
        "casual",
        start.isoformat(),
        end.isoformat()
    )

    request_id = created["request"]["request_id"]

    first = leave_service.confirm_leave_request(
        request_id,
        "TEST001"
    )

    second = leave_service.confirm_leave_request(
        request_id,
        "TEST001"
    )

    assert first["success"] is True
    assert second["success"] is False
    assert "already APPROVED" in second["error"]

    balance = leave_service.get_leave_balance("TEST001")
    assert balance["leave_balance"]["casual"] == 6
