#!/usr/bin/env python3
"""
Demo script to show dependency slicing efficiency.
Run: python3 demo_dependency_slice.py
"""

import requests
import sys

BACKEND_URL = "http://localhost:8000"
DEFAULT_FILE = "/home/justin/Projects/Hackathons/IBM_2026/example_project/complex_demo.py"

def demo_slice(query: str, filepath: str = DEFAULT_FILE):
    print("=" * 60)
    print("🔬 SMART-HOLLOW DEPENDENCY SLICING DEMO")
    print("=" * 60)
    print(f"\n📁 File: {filepath}")
    print(f"🔍 Query: \"{query}\"")
    print("\n⏳ Computing dependency slice...")
    
    response = requests.post(
        f"{BACKEND_URL}/dependency_view",
        json={"filepath": filepath, "query": query}
    )
    
    if response.status_code != 200:
        print(f"❌ Error: {response.text}")
        return
    
    data = response.json()
    eff = data.get("efficiency", {})
    
    # Print efficiency stats
    print("\n" + "=" * 60)
    print("📊 EFFICIENCY REPORT")
    print("=" * 60)
    print(f"  Original File Size:    {eff.get('original_chars', 0):,} chars")
    print(f"  Dependency Slice Size: {eff.get('sliced_chars', 0):,} chars")
    print(f"  📉 Reduction:          {eff.get('reduction_percent', 0)}%")
    print(f"  📍 Visible Lines:      {len(data.get('visible_lines', []))} of ~220")
    
    # Print the sliced code
    print("\n" + "=" * 60)
    print("📄 SLICED CODE (What the Agent Sees)")
    print("=" * 60)
    print(data.get("sliced_content", "No content"))
    
    print("\n" + "=" * 60)
    print("✅ Demo complete!")
    print("=" * 60)

if __name__ == "__main__":
    # Default queries to demonstrate
    queries = [
        "currency rate multiplication",
        "error handling in process_batch",
        "timestamp parsing validation"
    ]
    
    if len(sys.argv) > 1:
        # Use command line argument as query
        demo_slice(" ".join(sys.argv[1:]))
    else:
        # Interactive mode
        print("🚀 Smart-Hollow Dependency Slice Demo\n")
        print("Available demo queries:")
        for i, q in enumerate(queries, 1):
            print(f"  {i}. {q}")
        print(f"  {len(queries)+1}. Enter custom query")
        
        choice = input("\nSelect option (1-4): ").strip()
        
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(queries):
                demo_slice(queries[idx])
            else:
                custom = input("Enter your query: ").strip()
                demo_slice(custom)
        except ValueError:
            demo_slice(queries[0])
