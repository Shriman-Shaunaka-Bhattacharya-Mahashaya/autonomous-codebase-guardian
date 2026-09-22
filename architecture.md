# System Architecture & Implementation Details

This document details the architectural decisions, core components, and advanced features implemented in the **Autonomous Codebase Guardian**.

---

## 1. High-Level Architecture

The system is built on a strictly decoupled architecture that separates the UI, the LLM reasoning loop, the tooling/execution environment, and the vector memory. 

```mermaid
graph TD
    A[Streamlit UI app.py] -->|chat_history & allowed_dir| B(ReAct Agent agent.py)
    A -->|Directory Path| C(Watchdog Daemon rag.py)
    B <-->|Groq API| D{LLM: Llama-3-70B}
    B -->|stdio_client| E(MCP Server server.py)
    E -->|rag_search| F(Vector Memory rag.py)
    C -->|File modifications| F
    F <-->|SQLite/ChromaDB| G[(.chroma_db)]
```

---

## 2. Core Components

### `app.py` (UI & Process Orchestration)
The front-end built with Streamlit. It handles the interactive chat session, renders the UI, and initializes the background daemon. 
- **State Management:** Maintains `st.session_state.messages` to track the chronological conversation history.
- **Folder Picker:** Integrates `tkinter` natively to allow the user to select an absolute directory path via an OS dialog.
- **Exception Parsing:** Intercepts `ExceptionGroup` errors thrown by `anyio` TaskGroups and unpacks them to display the true underlying crash reason to the user.

### `agent.py` (LLM Reasoning & Orchestration)
The "Brain" of the operation. It manages the asynchronous ReAct (Reason + Act) loop using the Groq API.
- **MCP Client:** Dynamically spawns `server.py` as a subprocess for every user query, initializing an MCP `ClientSession` over standard input/output.
- **Dynamic Tool Schema:** Automatically requests the tool list from the MCP server and parses the `input_schema` into OpenAI-compatible JSON function definitions for the LLM.

### `server.py` (MCP Tooling & Sandboxing)
The "Hands" of the operation. It exposes local OS capabilities to the LLM via the Model Context Protocol (MCP v2).
- **Tools Exposed:** `read_file`, `write_file`, `run_command`, and `rag_search`.
- **Argparse Initialization:** Accepts `--allowed-dir` upon boot to establish the security boundaries for the current session.

### `rag.py` (Vector Memory & File System Sync)
The "Memory" of the operation. It handles parsing codebase files, chunking them, embedding them, and storing them in a persistent ChromaDB instance.

---

## 3. Key Features & Implementation Mechanics

### 1. AST-Aware Semantic Chunking
Instead of blindly splitting files by character count (which breaks code logic), the system uses `tree-sitter` and `tree-sitter-python` to parse the Abstract Syntax Tree (AST) of the files.
- **Implementation:** The parser traverses the AST looking for `class_definition` and `function_definition` nodes.
- **Metadata Tagging:** When chunking a method inside a large class, the chunk is tagged with `{"class_name": "Calculator"}`. This allows the LLM to understand that a floating function chunk belongs to a specific parent class, drastically improving RAG accuracy on large files.

### 2. Delta Indexing & Ghost Data Purging
To achieve lightning-fast re-indexing, the system avoids processing unchanged files.
- **Implementation:** `os.path.getmtime` is used to track file modification timestamps, which are saved in a local `.chroma_db/file_timestamps.json` state file. 
- **Purging:** If a file has changed, `rag.py` queries ChromaDB for all existing chunks belonging to that `file_path` and actively `.delete()`s them before inserting the new AST chunks. This prevents "ghost chunks" (old, deleted code) from polluting the vector space.

### 3. Real-Time Watchdog Daemon
The vector database syncs with the filesystem in real-time.
- **Implementation:** `app.py` spawns a background `watchdog.Observer` daemon thread upon boot.
- **Event Handling:** The `CodebaseEventHandler` listens for file creation, modification, and deletion events, instantly triggering the Delta Indexing pipeline in the background while the user codes.

### 4. Lazy Database Initialization (SQLite Lock Prevention)
ChromaDB uses SQLite under the hood. SQLite allows concurrent reads but locks the file during initialization or writes.
- **Implementation:** Because `app.py` (the UI) and `server.py` (the MCP subprocess) are two different OS processes, having `app.py` globally initialize ChromaDB caused a permanent file lock, which instantly crashed `server.py` when it booted.
- **Fix:** ChromaDB instantiation was refactored into a `get_collection()` lazy getter. `app.py` no longer locks the database on boot, allowing the ephemeral `server.py` processes to cleanly acquire locks when executing a search.

### 5. Conversational Memory
The agent remembers previous questions and tool outputs across the session.
- **Implementation:** Instead of passing a single string to `agent.py`, `app.py` passes the entire `st.session_state.messages` list. The agent prepends the System Prompt and sends the complete chronological history (including previously generated Pydantic `ChatCompletionMessage` objects) directly to Groq. 

### 6. Directory Sandboxing
The system strictly prevents the LLM from making unauthorized modifications outside the specified project folder.
- **Implementation:** 
  1. `app.py` passes the user's selected path down to `agent.py`.
  2. `agent.py` spawns `server.py --allowed-dir <path>`.
  3. `server.py` uses `os.path.abspath` to resolve all incoming `read_file` and `write_file` requests, verifying that the target path `startswith(ALLOWED_DIR)`. 
  4. The `run_command` tool forces the `subprocess.run` execution to use `cwd=ALLOWED_DIR`, restricting relative execution.

### 7. Robust Tool Execution (TaskGroup Crash Prevention)
LLMs occasionally hallucinate malformed JSON arguments, or a tool might fail (e.g. querying an empty database).
- **Implementation:** Unhandled tool exceptions in MCP sever the JSON-RPC pipe, which brutally crashes the `asyncio.TaskGroup` orchestrating the agent. To prevent this, tool execution inside `agent.py` is wrapped in a strict `try...except` block.
- **Self-Healing:** When an exception is caught, the agent converts the Python traceback into a string and passes it *back* to the LLM as the tool's result. The LLM reads its own error and automatically regenerates a corrected tool call in the next iteration.
