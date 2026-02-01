#!/usr/bin/env python3
"""
Test script to inspect Watsonx Orchestrate API responses.
Run this to see the full response structure including token usage.
"""

import os
import json
import requests
from dotenv import load_dotenv

load_dotenv()

# Configuration
API_KEY = os.getenv("WATSONX_ORCHESTRATE_API_KEY")
INSTANCE_ID = os.getenv("WATSONX_ORCHESTRATE_INSTANCE_ID")
AGENT_ID = os.getenv("WATSONX_ORCHESTRATE_AGENT_ID")

def get_iam_token(api_key: str) -> str:
    """Exchange API key for an IAM bearer token."""
    print("🔑 Getting IAM token...")
    response = requests.post(
        "https://iam.cloud.ibm.com/identity/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data=f"grant_type=urn:ibm:params:oauth:grant-type:apikey&apikey={api_key}"
    )
    if response.status_code == 200:
        print("✅ Token acquired")
        return response.json()["access_token"]
    else:
        print(f"❌ Failed to get token: {response.text}")
        return None

def send_message(message: str, token: str) -> dict:
    """Send a message to the Orchestrate agent."""
    url = f"https://api.eu-gb.watson-orchestrate.cloud.ibm.com/instances/{INSTANCE_ID}/v1/orchestrate/{AGENT_ID}/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "messages": [{"role": "user", "content": message}],
        "stream": False
    }
    
    print(f"\n📤 Sending message to agent...")
    print(f"   URL: {url}")
    print(f"   Message: {message[:100]}...")
    
    response = requests.post(url, headers=headers, json=payload, timeout=120)
    return response.json()

def analyze_response(result: dict):
    """Analyze and print the response structure."""
    print("\n" + "=" * 60)
    print("📊 FULL API RESPONSE ANALYSIS")
    print("=" * 60)
    
    # Print all top-level keys
    print("\n🔑 Top-level keys:")
    for key in result.keys():
        value = result[key]
        if isinstance(value, dict):
            print(f"   {key}: <dict with {len(value)} keys>")
        elif isinstance(value, list):
            print(f"   {key}: <list with {len(value)} items>")
        else:
            print(f"   {key}: {value}")
    
    # Check for usage data in multiple locations
    print("\n📈 USAGE DATA SEARCH:")
    
    # Check top-level usage
    if "usage" in result:
        print("\n   ✅ Found top-level 'usage':")
        print(json.dumps(result["usage"], indent=6))
    else:
        print("   ❌ No top-level 'usage' field")
    
    # Check for alternative usage fields
    for key in ["token_usage", "tokens", "tokenUsage", "meta", "metadata"]:
        if key in result:
            print(f"\n   ✅ Found '{key}':")
            print(json.dumps(result[key], indent=6))
    
    # Check inside choices
    choices = result.get("choices", [])
    if choices:
        print(f"\n📝 CHOICES ({len(choices)} items):")
        for i, choice in enumerate(choices):
            print(f"\n   Choice {i} keys: {list(choice.keys())}")
            
            # Check for usage in choice
            if "usage" in choice:
                print(f"   ✅ Found usage in choice {i}:")
                print(json.dumps(choice["usage"], indent=6))
            
            # Check message structure
            message = choice.get("message", {})
            print(f"\n   Message keys: {list(message.keys())}")
            
            # Check for reasoning/thinking
            if "reasoning" in message:
                print(f"   ✅ Found 'reasoning' in message (length: {len(message['reasoning'])} chars)")
            if "thinking" in message:
                print(f"   ✅ Found 'thinking' in message (length: {len(message['thinking'])} chars)")
            
            # Check for tool calls
            tool_calls = message.get("tool_calls", [])
            if tool_calls:
                print(f"\n   🔧 Tool Calls ({len(tool_calls)}):")
                for tc in tool_calls:
                    func = tc.get("function", {})
                    print(f"      - {func.get('name', 'unknown')}")
            
            # Content preview
            content = message.get("content", "")
            if content:
                print(f"\n   💬 Content preview ({len(content)} chars):")
                print(f"      {content[:200]}...")
    
    # Print full response for manual inspection
    print("\n" + "=" * 60)
    print("📄 FULL RAW RESPONSE (JSON)")
    print("=" * 60)
    print(json.dumps(result, indent=2))

def main():
    print("🚀 Watsonx Orchestrate API Response Analyzer")
    print("=" * 60)
    
    # Check config
    if not all([API_KEY, INSTANCE_ID, AGENT_ID]):
        print("❌ Missing environment variables. Check your .env file.")
        print(f"   API_KEY: {'✅' if API_KEY else '❌'}")
        print(f"   INSTANCE_ID: {'✅' if INSTANCE_ID else '❌'}")
        print(f"   AGENT_ID: {'✅' if AGENT_ID else '❌'}")
        return
    
    # Get token
    token = get_iam_token(API_KEY)
    if not token:
        return
    
    # Test message
    test_message = "Index the project at /home/justin/Projects/Hackathons/IBM_2026/example_project and tell me what files you found."
    
    # Send and analyze
    result = send_message(test_message, token)
    analyze_response(result)
    
    print("\n✅ Analysis complete!")

if __name__ == "__main__":
    main()
