import streamlit as st
import requests
import json

# The single endpoint for our agent server, which runs on port 8000
AGENT_SERVER_URL = "http://127.0.0.1:8000/agent/invoke"

st.set_page_config(layout="wide")
st.title("🤖 True MCP Agent: Email Automator")
st.markdown("This interface takes your rough draft, sends it as a goal to an AI agent, which will then refine the content and orchestrate sending the final email.")

# --- Step 1: User Input Fields ---
st.subheader("1. Compose Your Rough Draft")
col1, col2 = st.columns(2)
with col1:
    recipient = st.text_input("Recipient's Email Address:", "test@example.com")
with col2:
    subject = st.text_input("Rough Subject:", "meeting today")

body = st.text_area("Rough Body:", "hey, thx for the chat. was good. talk soon.", height=150)

# --- Step 2: The Button to Execute the Agent ---
st.subheader("2. Execute the Agent")
if st.button("Refine and Send Email"):
    if not recipient or not subject or not body:
        st.error("Please fill in all the fields before executing.")
    else:
        # --- Step 3: Dynamically Create the Goal ---
        # This creates a clear, high-level goal for the agent using the user's input.
        goal = (
            f"First, refine the grammar and tone of the following email draft to make it professional. "
            f"Then, send the refined email to '{recipient}'.\n\n"
            f"DRAFT SUBJECT: {subject}\n"
            f"DRAFT BODY: {body}"
        )

        st.info(f"**Generated Goal for Agent:**\n\n> {goal}")

        with st.spinner("Agent is thinking and orchestrating the plan..."):
            try:
                # --- Step 4: Send the Dynamic Goal to the Agent ---
                payload = {"goal": goal}
                response = requests.post(AGENT_SERVER_URL, json=payload)

                if response.status_code == 200:
                    result = response.json()
                    st.success("Agent finished its run successfully!")

                    st.subheader("Agent's Final Response (from the Tool Server):")
                    st.code(json.dumps(result.get("final_answer", {}), indent=2), language="json")

                    st.subheader("Full Agent Trace (The 'MCP Orchestration'):")
                    trace = result.get("trace", {})
                    st.code(json.dumps(trace, indent=2), language="json")

                    # Display the refined email body from the trace for the user to see
                    if trace and 'agent_decision' in trace and 'arguments' in trace['agent_decision']:
                        st.subheader("✅ Refined Email Body:")
                        st.markdown(f"> {trace['agent_decision']['arguments'].get('body', 'Not available.')}")

                else:
                    st.error(f"Agent server returned an error: {response.status_code}")
                    st.json(response.json())

            except requests.exceptions.RequestException as e:
                st.error(f"Failed to connect to the Agent Server on Port 8000. Is it running? Details: {e}")

