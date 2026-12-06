# Employee Leave Management AI Agent

An AI-powered Employee Leave Management Assistant built using Python, Google Gemini, FastAPI, and Streamlit.

The application allows employees to interact with an AI agent to check leave balances, view company holidays, understand leave policies, validate leave requests, and submit leave applications.

## Features

- **Leave Balance:** Check casual, sick, and earned leave balances.
- **Company Holidays:** Retrieve company holidays.
- **Leave Policies:** Understand leave limits, notice periods, and medical certificate requirements.
- **Leave Validation:** Validate leave requests against company policies.
- **Leave Application:** Create pending leave requests.
- **Confirmation Workflow:** Require explicit employee confirmation before approving a leave request.
- **Balance Management:** Automatically deduct leave balance after successful approval.
- **AI Tool Calling:** Gemini selects and executes Python functions based on employee questions.
- **Chat Interface:** Streamlit-based interactive chat application.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.11 |
| AI Model | Google Gemini |
| AI Integration | Google GenAI SDK |
| Backend | FastAPI |
| Frontend | Streamlit |
| API Server | Uvicorn |
| Data Storage | JSON |
| Testing | Pytest |

## Project Architecture

```mermaid
flowchart TD
    A[Employee] --> B[Streamlit Chat UI]
    B --> C[FastAPI Backend]
    C --> D[Gemini AI Agent]
    D --> E[Tool Selection]
    E --> F[Python Leave Services]
    F --> G[Employee Data JSON]
    F --> H[Leave Policies JSON]
    F --> I[Company Holidays JSON]
    F --> J[Leave Requests JSON]
    F --> D
    D --> C
    C --> B
    B --> A
```

## Project Structure

```text
employee-leave-ai-agent-python/
│
├── data/
│   ├── employees.json
│   ├── holidays.json
│   ├── leave_policies.json
│   └── leave_requests.json
│
├── docs/
│
├── src/
│   ├── agent/
│   │   ├── __init__.py
│   │   └── leave_agent.py
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   └── leave_service.py
│   │
│   ├── __init__.py
│   └── main.py
│
├── tests/
│   └── test_leave_service.py
│
├── ui/
│   └── app.py
│
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd employee-leave-ai-agent-python
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the virtual environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create a `.env` file