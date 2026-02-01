# 🏹 Agentic Smart-Hollow Editing
### *High-Precision, Low-Cost Code Manipulation for AI Agents*

**Agentic Smart-Hollow Editing** is a novel engine designed to solve the two biggest problems in AI coding agents today: **Token Bloat** and **Code Hallucination**.

By combining static analysis (Tree-sitter) with semantic embedding, this system allows LLMs to "see" large codebases through a lightweight, hollowed-out scaffolding, expanding only the critical sections needed for a task. When editing, it enables surgical precision by offloading complex formatting rules (like Python indentation) to a deterministic backend engine.

---


## 🚀 The Core Concept: "Smart Hollowing"

Traditional agents dump entire files into the context window, which is expensive and distracting for the LLM. 

**Our Approach:**
1.  **Parse**: The engine uses Tree-sitter to break files into semantic blocks (classes, functions, methods).
2.  **Hollow**: Irrelevant blocks are collapsed into high-level XML-like tags, preserving structural context without the token weight.
3.  **Expand**: Only the specific blocks relevant to the user's query are "expanded" to reveal their inner code.

**Example View Presented to Agent:**
```python
class DataPipeline:
    """Manages data transformation workflows."""
    
    <hidden_scope id='block_1' type='func'>def __init__(self, config):</hidden_scope>

    # AGENT QUERY: "fix currency conversion bug"
    # ENGINE EXPANDS ONLY THE RELEVANT METHOD:
    def process_batch(self, records):
        """Process a batch of records."""
        results = []
        
        for record in records:
            <hidden_scope id='block_5' type='try'>try:</hidden_scope>
            
            # RELEVANT LOGIC IS REVEALED:
            if record.type == 'currency':
                for rate in self.rates:
                    # Nested scopes can be hidden too if irrelevant!
                    <hidden_scope id='block_8' type='if'>if rate.expired:</hidden_scope>
                    record.value *= rate.value
```

---

## ✨ Key Features

### 1. 📉 Massive Token Reduction
By hollowing out non-relevant code, we typically reduce prompt size by **70-90%** for large files. This allows smaller, faster, and cheaper models to reason effectively about massive codebases.

### 2. 🛡️ Hallucination-Proof Editing
LLMs often struggle with precise indentation (especially in Python) or accidentally deleting code they shouldn't touch.
*   **Auto-Indentation**: The agent sends code dedented at **Column 0**. The engine uses the parse tree to automatically re-indent it to the correct level (e.g., inside a nested class).
*   **Recursive Stitching**: If an agent needs to move a function but doesn't want to rewrite its contents, it can simply use a `<hidden_scope>` tag. The engine stitches the original code back in, ensuring zero risk of modification errors.

### 3. 🧠 Semantic Search & Navigation
Instead of keyword matching, the engine embeds every code block using **SentenceTransformers**. This allows the agent to find "where we calculate shipping" even if the function is named `compute_delivery_fees`.

### 4. ⚡ Batch Atomic Edits
The `edit_blocks` tool enables the agent to perform multiple edits across different files in a single turn. The backend applies them carefully in reverse-byte order to maintain file integrity.

### 5. 🔬 Dataflow-Aware Dependency Slicing
Going beyond semantic search, the engine can mathematically compute **dependency slices**. This ensures that if the agent needs to edit a variable, it sees:
*   **Backward Dependencies**: Where are the variables defined?
*   **Forward Dependencies**: Who uses these variables later?
*   **Hybrid Flow**: Combines semantic search (to find the target block) with AST analysis (to find dependency lines).

This guarantees that the agent has *all* necessary context to make a safe change while strictly hiding irrelevant code (even in the same function).

---

## 🏗️ Architecture

The system is composed of three layers:

1.  **The Brain (Watsonx Orchestrate)**:
    *   Holds the System Prompt and High-Level Logic.
    *   Decides which tools to call based on user intent.
    *   Maintains conversation history.

2.  **The Engine (FastAPI + Tree-sitter)**:
    *   **Indexer**: Scans the file system and builds the semantic block index.
    *   **Renderer**: Generates the "Smart Hollow" view of files based on relevance scores.
    *   **Editor**: Applies surgical patches, handles indentation normalization, and stitches code.

3.  **The Interface (Streamlit)**:
    *   Provides a chat UI for the user.
    *   Visualizes tool calls, token savings, and agent reasoning.

---

## 🛠️ Usage Flow

1.  **Index**: The agent calls `index_project` to map the codebase.
2.  **Search**: `search_project` finds relevant functions/classes.
3.  **Read**: `read_file` returns the file with irrelevant parts hollowed out.
4.  **Edit**: `edit_blocks` allows the agent to send a Python list of changes.
    *   *Input*: Dedented code snippet.
    *   *Output*: Perfectly indented, integrated code.

---

## ⚡ Quick Start

### Prerequisites
*   Python 3.10+
*   IBM Watsonx Orchestrate API Key

### Setup
1.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

2.  **Configure Environment**:
    Create a `.env` file with your Orchestrate credentials:
    ```env
    WATSONX_ORCHESTRATE_API_KEY=your_api_key
    WATSONX_ORCHESTRATE_HOST_URL=your_host_url
    WATSONX_ORCHESTRATE_INSTANCE_ID=your_instance_id
    WATSONX_ORCHESTRATE_AGENT_ID=your_agent_id
    WATSONX_ORCHESTRATE_AGENT_ENV_ID=your_agent_env_id
    ```

3.  **Run the Stack**:
    *   Start the Backend:
        ```bash
        uvicorn backend.server:app --reload --port 8000
        ```
    *   Start the Frontend:
        ```bash
        streamlit run frontend/dashboard.py
        ```

4.  **Expose via Ngrok** (if connecting to cloud Orchestrate):
    ```bash
    ngrok http 8000
    ```


## 🏆 Why This Approach Wins

Most coding agents rely on the LLM to act as a **text editor**, which leads to indentation errors, extensive hallucinations, and massive token costs. **Smart-Hollow Code** shifts the paradigm:

### 1. Separation of Concerns
- **The LLM** acts as a **Logic Engine**. It focuses purely on *what* needs to change.
- **The Backend** acts as the **Text Editor**. It guarantees indentation, scope integrity, and syntax correctness.

### 2. Mathematical Context Hygiene
Traditional RAG can flood an agent with irrelevant code, leading to confusion. Our **Dependency Slicing**:
- **Eliminates Noise**: Hides 90%+ of the file that doesn't matter.
- **Proves Reachability**: Only shows variables that strictly affect or are affected by the target lines.
- **Prevents Hallucination**: The agent literally cannot "see" unrelated APIs, reducing the chance it invents them.

### 3. Enterprise-Grade Efficiency
- **Read/Write Symmetry**: Most tools require sending the original text back to find-and-replace. Smart-Hollow allows you to read a "compressed" (hollowed) version and only output the logical change.
- **97% Token Reduction**: Editing a 200-line class by only outputting 5 lines of changed code (and using placeholders for the rest) dramatically lowers latency and cost.
- **Snappy Orchestration**: In multi-agent systems (like IBM watsonx), this speed compounding allows for complex workflows that were previously too slow or expensive.

---

## 🤖 Meta Case Study: Why Logic Matters
During the development of this project, I observed a perfect example of why traditional editing fails. While updating this README, the AI agent attempted to append a section using standard **string-matching**. Because it "hallucinated" a single character difference in the expected padding, the entire edit failed.

**This is exactly why Smart-Hollow exists.**
*   **Traditional AI Tools**: Rely on fragile string matching. The AI must read the full string, store it in its limited memory, and output it perfectly for the replacement to match. One character off = total failure.
*   **Smart-Hollow Engine**: Decouples logic from text. The AI reads a hollow view and identifies changes by **ID only**. The agent never has to "re-write" the original string, making the process both safer and significantly more cost-effective.

---

## 🔮 Future Work

The current implementation serves as a robust proof-of-concept. Future iterations will focus on:

*   **Multi-Language Support**: Expanding beyond Python to include Java, TypeScript, and C++ using Tree-sitter's multi-language parsers.
*   **Rust Migration**: Rebuilding the core engine in Rust to achieve sub-millisecond AST processing and indexing.
*   **Enhanced Dependency Resolution**: Refining the Dataflow Analyzer to handle complex aliasing, cross-file imports, and type-aware dependency resolution to eliminate "same-name" collisions.
*   **Hierarchical Vector Indexing**: Implementing nested vector search (e.g., File-level -> Class-level -> Method-level) for even more precise semantic targeting in massive codebases.
*   **Dynamic Incremental Indexing**: Moving from full-project indexing to a hash-based incremental system that only updates changed blocks, potentially triggered via VS Code extensions or git hooks.

---

*Built for the IBM Dev Day AI Demystified Hackathon 2026.*
