
import uuid
import json
from pathlib import Path
from datetime import date, timedelta


# ==================================================
# PATH CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"


# ==================================================
# JSON FILE OPERATIONS
# ==================================================

def load_json(filename):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(filename, data):
    file_path = DATA_DIR / filename

    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)


# ==================================================
# EMPLOYEE FUNCTIONS
# ==================================================

def get_employee(employee_id):
    employees = load_json("employees.json")

    for employee in employees:
        if employee["employee_id"].upper() == employee_id.upper():
            return employee

    return {"error": f"Employee {employee_id} not found."}


def get_leave_balance(employee_id):
    employee = get_employee(employee_id)

    if "error" in employee:
        return employee

    return {
        "employee_id": employee["employee_id"],
        "name": employee["name"],
        "leave_balance": employee["leave_balance"]
    }


# ==================================================
# HOLIDAY AND POLICY FUNCTIONS
# ==================================================

def get_company_holidays():
    return load_json("holidays.json")


def get_leave_policy(leave_type):
    policies = load_json("leave_policies.json")
    leave_type = leave_type.lower()

    if leave_type not in policies:
        return {"error": f"Invalid leave type: {leave_type}"}

    return policies[leave_type]


# ==================================================
# WORKING DAYS CALCULATION
# ==================================================

def calculate_leave_days(start_date, end_date):
    """Count working days, excluding weekends and company holidays."""

    holidays = {
        holiday["date"]
        for holiday in get_company_holidays()
    }

    working_days = []
    current_date = start_date

    while current_date <= end_date:
        date_string = current_date.isoformat()

        if current_date.weekday() < 5 and date_string not in holidays:
            working_days.append(date_string)

        current_date += timedelta(days=1)

    return working_days


# ==================================================
# LEAVE VALIDATION
# ==================================================

def validate_leave_request(
    employee_id,
    leave_type,
    start_date,
    end_date,
    medical_certificate_provided=False
):
    """Validate an employee's leave application."""

    employee = get_employee(employee_id)

    if "error" in employee:
        return employee

    leave_type = leave_type.lower()

    policy = get_leave_policy(leave_type)

    if "error" in policy:
        return policy

    try:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)

    except (ValueError, TypeError):
        return {
            "valid": False,
            "error": "Invalid date format. Use YYYY-MM-DD."
        }

    today = date.today()

    if end < start:
        return {
            "valid": False,
            "error": "End date cannot be before start date."
        }

    if start < today:
        return {
            "valid": False,
            "error": "Past leave dates are not allowed."
        }

    requested_days = calculate_leave_days(start, end)
    total_days = len(requested_days)

    if total_days == 0:
        return {
            "valid": False,
            "error": "The selected dates contain no working days."
        }

    if total_days > policy["max_days_per_request"]:
        return {
            "valid": False,
            "error": (
                f"Maximum {policy['max_days_per_request']} "
                "working days allowed per request."
            )
        }

    notice_days = (start - today).days

    if notice_days < policy["minimum_notice_days"]:
        return {
            "valid": False,
            "error": (
                f"This leave requires at least "
                f"{policy['minimum_notice_days']} days of advance notice."
            )
        }

    if (
        policy["requires_medical_certificate"]
        and not medical_certificate_provided
    ):
        return {
            "valid": False,
            "error": "A medical certificate is required for this leave."
        }

    balance = employee["leave_balance"].get(leave_type, 0)

    if total_days > balance:
        return {
            "valid": False,
            "error": (
                f"Insufficient {leave_type} leave balance. "
                f"Available: {balance}, Requested: {total_days}."
            )
        }

    return {
        "valid": True,
        "employee_id": employee["employee_id"],
        "employee_name": employee["name"],
        "leave_type": leave_type,
        "start_date": start_date,
        "end_date": end_date,
        "working_days": requested_days,
        "total_days": total_days,
        "remaining_balance": balance - total_days,
        "message": "Leave request is valid. Awaiting employee confirmation."
    }


# ==================================================
# CREATE PENDING LEAVE REQUEST
# ==================================================

def create_pending_leave_request(
    employee_id,
    leave_type,
    start_date,
    end_date,
    medical_certificate_provided=False
):
    """Create a pending leave application after validation."""

    validation = validate_leave_request(
        employee_id,
        leave_type,
        start_date,
        end_date,
        medical_certificate_provided
    )

    if not validation.get("valid"):
        return validation

    requests = load_json("leave_requests.json")

    request = {
        "request_id": str(uuid.uuid4()),
        "employee_id": validation["employee_id"],
        "employee_name": validation["employee_name"],
        "leave_type": validation["leave_type"],
        "start_date": validation["start_date"],
        "end_date": validation["end_date"],
        "working_days": validation["working_days"],
        "total_days": validation["total_days"],
        "status": "PENDING_CONFIRMATION",
        "medical_certificate_provided": medical_certificate_provided
    }

    requests.append(request)
    save_json("leave_requests.json", requests)

    return {
        "success": True,
        "request": request,
        "message": "Leave request created. Awaiting employee confirmation."
    }


# ==================================================
# CONFIRM LEAVE REQUEST
# ==================================================

def confirm_leave_request(request_id, employee_id):
    """Confirm a pending request and deduct leave balance exactly once."""

    requests = load_json("leave_requests.json")

    request = next(
        (
            item for item in requests
            if item["request_id"] == request_id
        ),
        None
    )

    if request is None:
        return {
            "success": False,
            "error": "Leave request not found."
        }

    if request["employee_id"].upper() != employee_id.upper():
        return {
            "success": False,
            "error": "Employee ID does not match."
        }

    if request["status"] != "PENDING_CONFIRMATION":
        return {
            "success": False,
            "error": f"Request is already {request['status']}."
        }

    employees = load_json("employees.json")

    employee = next(
        (
            item for item in employees
            if item["employee_id"].upper() == employee_id.upper()
        ),
        None
    )

    if employee is None:
        return {
            "success": False,
            "error": "Employee not found."
        }

    leave_type = request["leave_type"]
    total_days = request["total_days"]

    balance = employee["leave_balance"].get(leave_type, 0)

    if total_days > balance:
        return {
            "success": False,
            "error": "Insufficient leave balance at confirmation."
        }

    employee["leave_balance"][leave_type] -= total_days
    request["status"] = "APPROVED"

    save_json("employees.json", employees)
    save_json("leave_requests.json", requests)

    return {
        "success": True,
        "request_id": request_id,
        "employee_id": employee_id,
        "approved_days": total_days,
        "remaining_balance": employee["leave_balance"][leave_type],
        "status": request["status"],
        "message": "Leave request confirmed successfully."
    }
