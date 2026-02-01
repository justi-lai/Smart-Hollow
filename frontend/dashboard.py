import streamlit as st
import requests
import os
from dotenv import load_dotenv
import json

load_dotenv()

st.set_page_config(page_title="Smart Hollow Coding Agent", layout="wide")

# --- Configuration ---
API_KEY = os.getenv("WATSONX_ORCHESTRATE_API_KEY")
HOST_URL = os.getenv("WATSONX_ORCHESTRATE_HOST_URL")
INSTANCE_ID = os.getenv("WATSONX_ORCHESTRATE_INSTANCE_ID")
AGENT_ID = os.getenv("WATSONX_ORCHESTRATE_AGENT_ID")
AGENT_ENV_ID = os.getenv("WATSONX_ORCHESTRATE_AGENT_ENV_ID")
BACKEND_URL = "http://localhost:8000"

# --- IAM Token Cache ---
@st.cache_data(ttl=3500)
def get_iam_token(api_key: str) -> str:
    """Exchange API key for an IAM bearer token."""
    response = requests.post(
        "https://iam.cloud.ibm.com/identity/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data=f"grant_type=urn:ibm:params:oauth:grant-type:apikey&apikey={api_key}"
    )
    if response.status_code == 200:
        return response.json()["access_token"]
    else:
        st.error(f"Failed to get IAM token: {response.text}")
        return None

# --- Orchestrate API Call ---
def send_to_orchestrate(message: str, conversation_history: list, token: str) -> dict:
    """Send a message to Watsonx Orchestrate agent."""
    
    url = f"https://api.eu-gb.watson-orchestrate.cloud.ibm.com/instances/{INSTANCE_ID}/v1/orchestrate/{AGENT_ID}/chat/completions"
    
    messages = conversation_history + [{"role": "user", "content": message}]
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "messages": messages,
        "stream": False
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=120)
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"API Error {response.status_code}: {response.text}", "url_tried": url}
    except Exception as e:
        return {"error": str(e)}

def estimate_tokens(text: str) -> int:
    """Rough token estimation (4 chars per token average)."""
    return len(text) // 4

def extract_usage(result: dict) -> dict:
    """Extract usage info from API response, trying multiple formats."""
    # Try standard OpenAI format
    usage = result.get("usage", {})
    if usage and usage.get("total_tokens"):
        return usage
    
    # Try nested in choices
    choices = result.get("choices", [])
    if choices:
        choice_usage = choices[0].get("usage", {})
        if choice_usage:
            return choice_usage
    
    # Try alternative field names
    for key in ["token_usage", "tokens", "tokenUsage"]:
        if key in result:
            return result[key]
    
    # If no usage found, estimate from content
    prompt_tokens = 0
    completion_tokens = 0
    
    if choices:
        content = choices[0].get("message", {}).get("content", "")
        completion_tokens = estimate_tokens(content)
    
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "estimated": True
    }

# --- UI Layout ---
st.title("🤖 Smart Hollow Coding Agent")
st.markdown("*Powered by Watsonx Orchestrate + Semantic Code Expansion*")

# Sidebar
with st.sidebar:
    st.header("⚙️ Configuration")
    
    st.text_input("Backend URL", value=BACKEND_URL, disabled=True)
    st.text_input("Agent ID", value=AGENT_ID or "Not Set", disabled=True)
    
    st.divider()
    
    st.subheader("Quick Actions")
    project_dir = st.text_input("Project Directory", value="/home/justin/Projects/Hackathons/IBM_2026/example_project")
    
    if st.button("📁 Index Project"):
        try:
            resp = requests.post(f"{BACKEND_URL}/index_project", json={"directory_path": project_dir})
            if resp.status_code == 200:
                st.success(resp.json().get("message", "Indexed!"))
            else:
                st.error(resp.text)
        except Exception as e:
            st.error(str(e))
    
    st.divider()
    
    if st.button("🗑️ Clear Chat"):
        st.session_state.messages = []
        st.session_state.orchestrate_history = []
        st.session_state.tool_calls_history = []
        st.session_state.usage_history = []
        st.session_state.raw_responses = []
        st.rerun()
    

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "orchestrate_history" not in st.session_state:
    st.session_state.orchestrate_history = []
if "tool_calls_history" not in st.session_state:
    st.session_state.tool_calls_history = []
if "usage_history" not in st.session_state:
    st.session_state.usage_history = []
if "raw_responses" not in st.session_state:
    st.session_state.raw_responses = []
if "indexed" not in st.session_state:
    st.session_state.indexed = False

# Auto-index project on first load
if not st.session_state.indexed:
    try:
        resp = requests.post(f"{BACKEND_URL}/index_project", json={"directory_path": project_dir}, timeout=30)
        if resp.status_code == 200:
            st.session_state.indexed = True
            st.toast(f"✅ Auto-indexed: {project_dir}", icon="📁")
    except:
        pass  # Silent fail on auto-index

# Display chat history with tool calls
for i, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        
        # Show tool calls for assistant messages
        if msg["role"] == "assistant":
            msg_index = i // 2
            if msg_index < len(st.session_state.tool_calls_history):
                tool_calls = st.session_state.tool_calls_history[msg_index]
                usage = st.session_state.usage_history[msg_index] if msg_index < len(st.session_state.usage_history) else {}
                
                if tool_calls:
                    with st.expander(f"🔧 Tool Calls ({len(tool_calls)})", expanded=False):
                        for tc in tool_calls:
                            st.markdown(f"**{tc.get('function', {}).get('name', 'Unknown')}**")
                            args = tc.get('function', {}).get('arguments', '{}')
                            try:
                                args_parsed = json.loads(args) if isinstance(args, str) else args
                                st.json(args_parsed)
                            except:
                                st.code(args)
                

# Chat input
if prompt := st.chat_input("Ask the agent to modify your code..."):
    # Add user message to display
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Get IAM token
    token = get_iam_token(API_KEY)
    
    if token and AGENT_ID:
        with st.chat_message("assistant"):
            with st.spinner("Agent is thinking..."):
                # Inject project context into the message
                augmented_prompt = f"[Project Directory: {project_dir}]\n\n{prompt}"
                result = send_to_orchestrate(augmented_prompt, st.session_state.orchestrate_history, token)
                
                # Store raw response for debugging
                st.session_state.raw_responses.append(result)
        
                if "error" in result:
                    response_text = f"❌ Error: {result['error']}"
                    tool_calls = []
                    usage = {}
                else:
                    # Extract response components
                    choices = result.get("choices", [])
                    usage = extract_usage(result)
                    
                    if choices:
                        message_obj = choices[0].get("message", {})
                        response_text = message_obj.get("content", "")
                        tool_calls = message_obj.get("tool_calls", [])
                        
                        # If there's reasoning/thinking, extract it
                        reasoning = message_obj.get("reasoning", message_obj.get("thinking", ""))
                        
                        if not response_text and tool_calls:
                            response_text = "*(Agent executed tools - see details below)*"
                    else:
                        response_text = f"Unexpected response: {json.dumps(result, indent=2)}"
                        tool_calls = []
                
                # Display the response
                st.markdown(response_text)
                
                # Display reasoning if available
                if 'reasoning' in locals() and reasoning:
                    with st.expander("💭 Agent Reasoning", expanded=True):
                        st.markdown(reasoning)
                
                # Display tool calls
                if tool_calls:
                    with st.expander(f"🔧 Tool Calls ({len(tool_calls)})", expanded=True):
                        for tc in tool_calls:
                            func_name = tc.get('function', {}).get('name', 'Unknown')
                            st.markdown(f"**`{func_name}`**")
                            args = tc.get('function', {}).get('arguments', '{}')
                            try:
                                args_parsed = json.loads(args) if isinstance(args, str) else args
                                st.json(args_parsed)
                            except:
                                st.code(args)
                            st.divider()
                
        
        # Save to history
        st.session_state.messages.append({"role": "assistant", "content": response_text})
        st.session_state.orchestrate_history.append({"role": "user", "content": prompt})
        st.session_state.orchestrate_history.append({"role": "assistant", "content": response_text})
        st.session_state.tool_calls_history.append(tool_calls if 'tool_calls' in locals() else [])
        st.session_state.usage_history.append(usage if 'usage' in locals() else {})
        
    else:
        with st.chat_message("assistant"):
            if not token:
                st.error("Failed to authenticate with IBM Cloud. Check your API key.")
            else:
                st.warning("Please set the WATSONX_ORCHESTRATE_AGENT_ID in your .env file.")

# Footer
st.divider()
st.caption("Smart Hollow Context | IBM Watsonx Orchestrate Hackathon 2026")
