
import os
import json
import re
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from src.services.leave_service import (
    get_leave_balance,
    get_company_holidays,
    get_leave_policy,
    validate_leave_request,
    create_pending_leave_request,
    confirm_leave_request,
)


# ==================================================
# CONFIGURATION
# ==================================================

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.1-flash-lite"
)

if not API_KEY:
    raise ValueError(
        "GEMINI_API_KEY is missing. Check your .env file."
    )

client = genai.Client(api_key=API_KEY)

MAX_TOOL_ROUNDS = 8

PROJECT_ROOT = Path(__file__).resolve().parents[2]

LEAVE_REQUESTS_FILE = (
    PROJECT_ROOT / "data" / "leave_requests.json"
)


# ==================================================
# GEMINI TOOL DEFINITIONS
# ==================================================

TOOLS = [
    types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="get_leave_balance",
                description="Get the employee's current leave balance.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "employee_id": types.Schema(
                            type=types.Type.STRING
                        )
                    },
                    required=["employee_id"]
                )
            ),

            types.FunctionDeclaration(
                name="get_company_holidays",
                description="Get company holidays.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={}
                )
            ),

            types.FunctionDeclaration(
                name="get_leave_policy",
                description="Get the policy for a leave type.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "leave_type": types.Schema(
                            type=types.Type.STRING
                        )
                    },
                    required=["leave_type"]
                )
            ),

            types.FunctionDeclaration(
                name="validate_leave_request",
                description="Validate an employee leave request.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "employee_id": types.Schema(
                            type=types.Type.STRING
                        ),
                        "leave_type": types.Schema(
                            type=types.Type.STRING
                        ),
                        "start_date": types.Schema(
                            type=types.Type.STRING
                        ),
                        "end_date": types.Schema(
                            type=types.Type.STRING
                        ),
                        "medical_certificate_provided": types.Schema(
                            type=types.Type.BOOLEAN
                        )
                    },
                    required=[
                        "employee_id",
                        "leave_type",
                        "start_date",
                        "end_date"
                    ]
                )
            ),

            types.FunctionDeclaration(
                name="create_pending_leave_request",
                description=(
                    "Create a pending leave request only after "
                    "the employee agrees to proceed."
                ),
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "employee_id": types.Schema(
                            type=types.Type.STRING
                        ),
                        "leave_type": types.Schema(
                            type=types.Type.STRING
                        ),
                        "start_date": types.Schema(
                            type=types.Type.STRING
                        ),
                        "end_date": types.Schema(
                            type=types.Type.STRING
                        ),
                        "medical_certificate_provided": types.Schema(
                            type=types.Type.BOOLEAN
                        )
                    },
                    required=[
                        "employee_id",
                        "leave_type",
                        "start_date",
                        "end_date"
                    ]
                )
            )
        ]
    )
]


# ==================================================
# SYSTEM INSTRUCTION
# ==================================================

SYSTEM_INSTRUCTION = """
You are an Employee Leave Management AI Assistant.

Your responsibilities:

1. Check employee leave balances.
2. Explain company holidays.
3. Explain leave policies.
4. Help employees apply for leave.
5. Validate leave requests.
6. Create pending leave requests only after the
   employee explicitly agrees.

Important rules:

- Always use Python tools for employee data.
- Never invent employee information.
- Ask for missing information when necessary.
- Always validate a request before creating it.
- Never say a pending request is approved.
- After creating a pending request, show its request ID.
- Ask the employee for explicit final confirmation.
- Final approval is performed by the Python application.
- Never claim to have approved a request yourself.
"""


# ==================================================
# TOOL EXECUTION
# ==================================================

def execute_tool(tool_name, arguments):

    if tool_name == "get_leave_balance":
        return get_leave_balance(
            arguments["employee_id"]
        )

    if tool_name == "get_company_holidays":
        return get_company_holidays()

    if tool_name == "get_leave_policy":
        return get_leave_policy(
            arguments["leave_type"]
        )

    if tool_name == "validate_leave_request":
        return validate_leave_request(
            employee_id=arguments["employee_id"],
            leave_type=arguments["leave_type"],
            start_date=arguments["start_date"],
            end_date=arguments["end_date"],
            medical_certificate_provided=arguments.get(
                "medical_certificate_provided",
                False
            )
        )

    if tool_name == "create_pending_leave_request":
        return create_pending_leave_request(
            employee_id=arguments["employee_id"],
            leave_type=arguments["leave_type"],
            start_date=arguments["start_date"],
            end_date=arguments["end_date"],
            medical_certificate_provided=arguments.get(
                "medical_certificate_provided",
                False
            )
        )

    return {
        "success": False,
        "message": f"Unknown tool: {tool_name}"
    }


# ==================================================
# EMPLOYEE LEAVE AGENT
# ==================================================

class LeaveAgent:

    def __init__(self):

        self.conversations = {}

        self.pending_confirmations = {}

    # --------------------------------------------------
    # RECOVER PENDING REQUESTS FROM JSON
    # --------------------------------------------------

    def recover_pending_confirmation(self, employee_id):

        try:

            if not LEAVE_REQUESTS_FILE.exists():
                return None

            with open(
                LEAVE_REQUESTS_FILE,
                "r",
                encoding="utf-8"
            ) as file:

                requests = json.load(file)

            if not isinstance(requests, list):
                return None

            pending_requests = [
                request
                for request in requests
                if request.get("employee_id", "").upper()
                == employee_id
                and request.get("status")
                == "PENDING_CONFIRMATION"
            ]

            if not pending_requests:
                return None

            # Recover the latest pending request.
            latest_request = pending_requests[-1]

            request_id = latest_request.get("request_id")

            if request_id:
                self.pending_confirmations[
                    employee_id
                ] = request_id

                return request_id

        except (OSError, json.JSONDecodeError) as error:

            print(
                "Could not recover pending requests:",
                error
            )

        return None

    # --------------------------------------------------
    # NORMALIZE MESSAGE
    # --------------------------------------------------

    @staticmethod
    def normalize_message(message):

        message = message.lower().strip()

        message = re.sub(
            r"[^\w\s]",
            "",
            message
        )

        return " ".join(message.split())

    # --------------------------------------------------
    # CHECK AFFIRMATIVE MESSAGE
    # --------------------------------------------------

    @staticmethod
    def is_affirmative(message):

        affirmative_messages = {
            "yes",
            "yes confirm",
            "yes i confirm",
            "yes i confirm the leave approval",
            "yes i approve",
            "yes i approve the leave",
            "i confirm",
            "i confirm the leave",
            "i confirm the leave approval",
            "confirm",
            "confirm leave",
            "approve",
            "approve leave",
            "approved",
            "i approve",
            "please approve my leave",
            "confirm my leave"
        }

        return message in affirmative_messages

    # --------------------------------------------------
    # CHECK NEGATIVE MESSAGE
    # --------------------------------------------------

    @staticmethod
    def is_negative(message):

        negative_messages = {
            "no",
            "no cancel",
            "cancel",
            "do not confirm",
            "dont confirm",
            "do not approve",
            "dont approve",
            "no i dont approve",
            "no i do not approve"
        }

        return message in negative_messages

    # --------------------------------------------------
    # CHAT FUNCTION
    # --------------------------------------------------

    def chat(self, message, employee_id):

        employee_id = employee_id.strip().upper()
        message = message.strip()

        if not message:
            return "Please enter a message."

        # Get or create conversation history.
        if employee_id not in self.conversations:
            self.conversations[employee_id] = []

        history = self.conversations[employee_id]

        normalized_message = self.normalize_message(
            message
        )

        # First check in-memory pending request.
        pending_id = self.pending_confirmations.get(
            employee_id
        )

        # If missing, recover from JSON.
        if not pending_id:
            pending_id = self.recover_pending_confirmation(
                employee_id
            )

        # ----------------------------------------------
        # HANDLE FINAL APPROVAL IN PYTHON
        # ----------------------------------------------

        if pending_id and self.is_affirmative(
            normalized_message
        ):

            result = confirm_leave_request(
                pending_id,
                employee_id
            )

            if result.get("success"):

                self.pending_confirmations.pop(
                    employee_id,
                    None
                )

                answer = (
                    "Your leave request has been successfully "
                    "APPROVED.\n\n"
                    f"Request ID: {pending_id}\n"
                    f"Employee ID: {employee_id}\n"
                    "Status: APPROVED\n\n"
                    "Your leave balance has been updated."
                )

            else:

                answer = (
                    "I could not approve your leave request.\n\n"
                    f"Reason: {result.get('message', result)}"
                )

            history.append(
                types.Content(
                    role="user",
                    parts=[types.Part(text=message)]
                )
            )

            history.append(
                types.Content(
                    role="model",
                    parts=[types.Part(text=answer)]
                )
            )

            return answer

        # ----------------------------------------------
        # HANDLE REJECTION
        # ----------------------------------------------

        if pending_id and self.is_negative(
            normalized_message
        ):

            answer = (
                "Your leave request has not been approved. "
                "It remains pending confirmation. "
                "Please contact HR if you want to cancel it."
            )

            history.append(
                types.Content(
                    role="user",
                    parts=[types.Part(text=message)]
                )
            )

            history.append(
                types.Content(
                    role="model",
                    parts=[types.Part(text=answer)]
                )
            )

            return answer

        # ----------------------------------------------
        # SEND MESSAGE TO GEMINI
        # ----------------------------------------------

        history.append(
    types.Content(
        role="user",
        parts=[
            types.Part(
                text=(
                    f"IMPORTANT: The employee ID for this conversation "
                    f"is {employee_id}. You MUST use this exact ID "
                    f"for all employee-related tool calls. "
                    f"Never use any other employee ID.\n\n"
                    f"User message: {message}"
                )
            )
        ]
    )
)

        try:

            for _ in range(MAX_TOOL_ROUNDS):

                response = client.models.generate_content(
                    model=MODEL_NAME,
                    contents=history,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_INSTRUCTION,
                        tools=TOOLS,
                        temperature=0.2
                    )
                )

                candidate = response.candidates[0]
                model_content = candidate.content

                history.append(model_content)

                function_calls = [
                    part.function_call
                    for part in model_content.parts
                    if part.function_call
                ]

                # No more tool calls.
                if not function_calls:

                    return response.text or (
                        "I could not generate a response. "
                        "Please try again."
                    )

                # Execute tools.
                function_responses = []

                for function_call in function_calls:

                    arguments = dict(
                        function_call.args
                    )

                    result = execute_tool(
                        function_call.name,
                        arguments
                    )

                    # Save newly created pending request.
                    if (
                        function_call.name
                        == "create_pending_leave_request"
                        and result.get("success")
                    ):

                        request_id = result[
                            "request"
                        ]["request_id"]

                        self.pending_confirmations[
                            employee_id
                        ] = request_id

                    function_responses.append(
                        types.Part.from_function_response(
                            name=function_call.name,
                            response={
                                "result": result
                            }
                        )
                    )

                # Return tool results to Gemini.
                history.append(
                    types.Content(
                        role="user",
                        parts=function_responses
                    )
                )

            return (
                "The agent reached its maximum tool-call "
                "limit. Please try again."
            )

        except Exception as error:

            return (
                "An error occurred while processing your "
                f"request: {str(error)}"
            )


# ==================================================
# MAIN APPLICATION
# ==================================================

def main():

    agent = LeaveAgent()

    print("=" * 55)
    print("       EMPLOYEE LEAVE MANAGEMENT AI AGENT")
    print("=" * 55)

    employee_id = input(
        "\nEnter Employee ID: "
    ).strip().upper()

    if not employee_id:
        print("Employee ID is required.")
        return

    print("\nAgent is ready.")
    print("Type 'exit' to close the application.")

    # Recover and display pending request if available.
    pending_id = agent.recover_pending_confirmation(
        employee_id
    )

    if pending_id:
        print(
            "\nYou have a pending leave request."
        )
        print("Request ID:", pending_id)
        print(
            "You can confirm it by typing: Yes"
        )

    while True:

        message = input("\nYou: ").strip()

        if message.lower() in ["exit", "quit"]:
            print("\nAgent: Goodbye!")
            break

        if not message:
            continue

        answer = agent.chat(
            message,
            employee_id
        )

        print("\nAgent:", answer)


if __name__ == "__main__":
    main()
