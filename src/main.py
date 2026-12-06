
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.agent.leave_agent import LeaveAgent


# ==================================================
# FASTAPI APPLICATION
# ==================================================

app = FastAPI(
    title="Employee Leave Management AI Agent",
    description="AI-powered employee leave management API",
    version="1.0.0"
)


# ==================================================
# CORS CONFIGURATION
# ==================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================================================
# AGENT INSTANCE
# ==================================================

agent = LeaveAgent()


# ==================================================
# REQUEST MODEL
# ==================================================

class ChatRequest(BaseModel):
    employee_id: str = Field(min_length=1)
    message: str = Field(min_length=1)


# ==================================================
# HEALTH CHECK
# ==================================================

@app.get("/api/health")
def health_check():
    return {
        "success": True,
        "message": "Employee Leave AI Agent API is running."
    }


# ==================================================
# CHAT ENDPOINT
# ==================================================

@app.post("/api/chat")
def chat(request: ChatRequest):

    employee_id = request.employee_id.strip().upper()
    message = request.message.strip()

    if not employee_id:
        raise HTTPException(
            status_code=400,
            detail="Employee ID is required."
        )

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message is required."
        )

    try:
        response = agent.chat(
            message=message,
            employee_id=employee_id
        )

        return {
            "success": True,
            "employee_id": employee_id,
            "message": message,
            "response": response
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )
