
import streamlit as st
import requests

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Employee Leave AI Assistant",
    page_icon="🤖",
    layout="centered"
)

API_URL = "http://127.0.0.1:8000/api/chat"
HEALTH_URL = "http://127.0.0.1:8000/api/health"

# ==========================================
# SESSION STATE
# ==========================================

if "messages" not in st.session_state:
    st.session_state.messages = []

if "employee_id" not in st.session_state:
    st.session_state.employee_id = "EMP001"

# ==========================================
# SIDEBAR
# ==========================================

st.sidebar.title("Employee Details")

employee_id = st.sidebar.text_input(
    "Employee ID",
    value=st.session_state.employee_id
).strip().upper()

st.session_state.employee_id = employee_id

if st.sidebar.button("Clear Chat"):
    st.session_state.messages = []
    st.rerun()

# ==========================================
# MAIN HEADER
# ==========================================

st.title("🤖 Employee Leave AI Assistant")

st.write(
    "Welcome! Ask me about your leave balance, "
    "company holidays, leave policies, or leave applications."
)

# ==========================================
# API STATUS
# ==========================================

try:
    health_response = requests.get(
        HEALTH_URL,
        timeout=5
    )

    if health_response.status_code == 200:
        st.success("Backend API Connected")
    else:
        st.error("Backend API is not responding correctly.")

except requests.exceptions.RequestException:
    st.error(
        "Backend API is not connected. "
        "Please start the FastAPI server."
    )

# ==========================================
# DISPLAY CHAT HISTORY
# ==========================================

for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# ==========================================
# CHAT INPUT
# ==========================================

user_message = st.chat_input(
    "Ask your leave-related question..."
)

if user_message:

    if not employee_id:
        st.error("Please enter your Employee ID.")
        st.stop()

    st.session_state.messages.append({
        "role": "user",
        "content": user_message
    })

    with st.chat_message("user"):
        st.markdown(user_message)

    with st.chat_message("assistant"):

        with st.spinner("AI Agent is thinking..."):

            try:
                payload = {
                    "employee_id": employee_id,
                    "message": user_message
                }

                response = requests.post(
                    API_URL,
                    json=payload,
                    timeout=120
                )

                response.raise_for_status()

                result = response.json()

                assistant_message = result.get(
                    "response",
                    "No response received from the AI Agent."
                )

            except requests.exceptions.RequestException as error:

                assistant_message = (
                    f"Unable to connect to the backend API: {error}"
                )

            except ValueError:

                assistant_message = (
                    "The backend returned an invalid response."
                )

            st.markdown(assistant_message)

    st.session_state.messages.append({
        "role": "assistant",
        "content": assistant_message
    })
