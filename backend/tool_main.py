import os
import base64
from email.message import EmailMessage
from datetime import datetime
import pytz

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, EmailStr, Field

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# --- Pydantic Models for Tool Inputs ---
class EmailPayload(BaseModel):
    recipient: EmailStr
    subject: str
    body: str

class TimePayload(BaseModel):
    timezone: str = Field(default="UTC")

# --- FastAPI Server Initialization ---
app = FastAPI(title="MCP Tool Server (Specialist)")

# --- Tool Endpoint 1: Email ---
@app.post("/tools/send-email")
async def send_email_action(payload: EmailPayload):
    """Executes the specific action of sending an email."""
    print("Tool Server: Received request for 'send-email' tool.")

    # Paths are relative to this file's location inside the 'backend' folder
    TOKEN_PATH = os.path.join(os.path.dirname(__file__), "token.json")
    CREDS_PATH = os.path.join(os.path.dirname(__file__), "credentials.json")

    if not os.path.exists(CREDS_PATH):
        raise HTTPException(status_code=500, detail="credentials.json not found in the 'backend' folder.")

    creds = None
    SCOPES = ["https://www.googleapis.com/auth/gmail.send"]
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w") as token:
            token.write(creds.to_json())

    try:
        service = build("gmail", "v1", credentials=creds)
        message = EmailMessage()
        message.set_content(payload.body)
        message["To"] = payload.recipient
        message["Subject"] = payload.subject
        encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()

        sent_message = service.users().messages().send(userId="me", body={"raw": encoded_message}).execute()
        print(f"Tool Server: Email sent. Message ID: {sent_message['id']}")
        return {"status": "success", "message": f"Email sent to {payload.recipient}"}
    except Exception as e:
        print(f"Tool Server Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# --- Tool Endpoint 2: Time (Dummy Tool) ---
@app.post("/tools/get-time")
async def get_time_action(payload: TimePayload):
    """Executes the specific action of getting the current time."""
    print(f"Tool Server: Received request for 'get-time' tool in timezone {payload.timezone}")
    try:
        tz = pytz.timezone(payload.timezone)
        current_time = datetime.now(tz).strftime('%Y-%m-%d %H:%M:%S %Z')
        return {"status": "success", "current_time": current_time}
    except Exception as e:
        print(f"Tool Server Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))