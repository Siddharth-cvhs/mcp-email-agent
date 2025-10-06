import os
import json
import requests
from dotenv import load_dotenv
from typing import Dict, Type

from fastapi import FastAPI, HTTPException
# This is the Pydantic V2 BaseModel for FastAPI
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.utils.function_calling import convert_to_openai_function
from langchain_core.tools import Tool
# Import the Pydantic V1 BaseModel and Field that LangChain uses internally
from langchain_core.pydantic_v1 import BaseModel as LangchainBaseModel, Field as LangchainField


# --- Configuration ---
load_dotenv()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GEMINI_MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-pro")

if not GOOGLE_API_KEY:
    raise ValueError("FATAL ERROR: GOOGLE_API_KEY not found in .env file.")

TOOL_SERVER_URL = "http://127.0.0.1:8001"


class MCPClient:
    def __init__(self, tool_server_map: Dict[str, str]):
        self.tool_map = tool_server_map
        print(f"MCP Client initialized. Known tools: {list(self.tool_map.keys())}")

    def execute_tool(self, tool_name: str, tool_args: Dict) -> Dict:
        if tool_name not in self.tool_map:
            raise HTTPException(status_code=400, detail=f"Agent chose an unknown tool: {tool_name}")

        target_endpoint = self.tool_map[tool_name]
        target_url = f"{TOOL_SERVER_URL}{target_endpoint}"

        print(f"MCP Client routing '{tool_name}' to MCP Server at {target_url}...")
        try:
            response = requests.post(target_url, json=tool_args)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            error_msg = f"MCP Client Error: Could not connect to Tool Server for '{tool_name}'. Details: {e}"
            raise HTTPException(status_code=503, detail=error_msg)

TOOL_SERVER_MAP = {
    "send_final_email": "/tools/send-email",
    "get_current_time": "/tools/get-time"
}

# --- Tool Schemas for the Agent ---
# These classes inherit from LangChain's V1 BaseModel to resolve the Pydantic conflict.
class SendEmailInput(LangchainBaseModel):
    recipient: str = LangchainField(description="The email address of the recipient.")
    subject: str = LangchainField(description="The subject line of the email.")
    body: str = LangchainField(description="The main content of the email.")

class GetTimeInput(LangchainBaseModel):
    timezone: str = LangchainField(description="The timezone, e.g., 'America/New_York' or 'Asia/Kolkata'.")

# Define the tools using the official LangChain 'Tool' class.
send_email_tool = Tool(
    name="send_final_email",
    description="Use this to send a completed email.",
    args_schema=SendEmailInput,
    func=None
)
get_time_tool = Tool(
    name="get_current_time",
    description="Use this to get the current time.",
    args_schema=GetTimeInput,
    func=None
)

# --- Global Instances ---
app = FastAPI(title="MCP Agent Server (The Brain)")
mcp_client = MCPClient(tool_server_map=TOOL_SERVER_MAP)

# --- Agent Initialization ---
llm = ChatGoogleGenerativeAI(model=GEMINI_MODEL_NAME, temperature=0, convert_system_message_to_human=True)
tools_for_llm = [convert_to_openai_function(t) for t in [send_email_tool, get_time_tool]]
# ✅ FINAL FIX: Use the '.bind()' method, which is correct for the installed LangChain version.
agent = llm.bind(functions=tools_for_llm)

# --- FastAPI Setup ---
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

# This class uses the main Pydantic V2 BaseModel, so FastAPI is happy.
class AgentRequest(BaseModel):
    goal: str

@app.post("/agent/invoke")
async def invoke_agent(request: AgentRequest):
    print(f"\n--- Agent Brain received new goal: '{request.goal}' ---")

    agent_decision = agent.invoke(request.goal)

    if not agent_decision.additional_kwargs.get("function_call"):
        print("Agent Brain: Decided no tool was necessary.")
        return {"final_answer": agent_decision.content, "trace": {"decision": "No tool needed."}}

    tool_call = agent_decision.additional_kwargs["function_call"]
    tool_name = tool_call["name"]
    tool_args = json.loads(tool_call["arguments"])

    print(f"Agent Brain: Decided to use tool '{tool_name}' with arguments: {tool_args}")

    tool_result = mcp_client.execute_tool(tool_name=tool_name, tool_args=tool_args)
    
    print(f"Agent Brain: MCP Client returned result: {tool_result}")

    return {
        "final_answer": tool_result,
        "trace": {
            "agent_decision": {"tool_name": tool_name, "arguments": tool_args},
            "mcp_client_routing_result": tool_result,
        }
    }

