# 🛡️ Autonomous Codebase Guardian

An autonomous, full-stack AI agent that acts as a local system administrator and senior developer. It doesn't just chat about your code; it possesses full contextual memory, semantically understands your file structure, natively edits files, and executes terminal commands to test its own fixes within a secure sandbox.

Built by marrying local **Retrieval-Augmented Generation (RAG)** for memory with the **Model Context Protocol (MCP)** for execution.

---

## ✨ Key Features

- **Semantic AST Chunking:** Uses `tree-sitter` to parse Python files by logical boundaries (Classes & Methods) rather than arbitrary character limits, tagging each chunk with rich metadata.
- **Lightning-Fast Delta Indexing:** Tracks file modification timestamps. When re-indexing, it instantly skips unchanged files and surgically purges old "ghost" chunks from ChromaDB before upserting new ones.
- **Real-Time Watchdog Sync:** A background daemon silently monitors your selected workspace. If you (or the agent) edit a file, the vector database is instantly updated in real-time.
- **Conversational Memory:** The ReAct agent retains full chronological context of your conversation across multiple prompts and tool calls.
- **Directory Sandboxing:** Features a native UI folder picker. The backend MCP server strictly enforces file access boundaries, preventing the LLM from reading, writing, or executing commands outside of the approved sandbox directory.
- **Self-Healing LLM Loop:** If the LLM hallucinates a bad tool call or encounters an error, the agent catches the crash and feeds the error back to the LLM so it can learn and correct its mistake.

---

## 🧠 System Architecture

> **For a deep dive into the system's design, Mermaid diagrams, and feature implementation mechanics, please see the [Architecture & Implementation Guide](architecture.md).**

The project strictly decouples infrastructure into distinct layers to maintain security and prevent LLM context-window exhaustion:

* **LLM Orchestrator:** Groq API (`llama-3.3-70b-versatile` or `llama3-70b-8192`) running an asynchronous ReAct (Reason + Act) loop with full conversational memory.
* **Vector Memory (RAG):** Local ChromaDB utilizing Hugging Face's `all-MiniLM-L6-v2` for zero-cost, localized semantic code chunking.
* **Tooling Layer (MCP v2.x):** MCPServer exposing controlled OS-level capabilities (file reading, file writing, codebase search, terminal execution).
* **Observability & UI:** Streamlit interface for real-time monitoring of agent reasoning, tool usage, and sandbox selection.

---

## ⚙️ Prerequisites

* **Python 3.10+**
* A free [Groq API Key](https://console.groq.com/) for fast inference.

## 🚀 Installation & Setup

1. **Clone the repository:**
```bash
git clone https://github.com/YourUsername/autonomous-codebase-guardian.git
cd autonomous-codebase-guardian
```

2. **Create and activate a virtual environment:**
```bash
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate
```

3. **Install the required dependencies:**
```bash
pip install "mcp[cli]" chromadb sentence-transformers openai streamlit python-dotenv watchdog tree-sitter tree-sitter-python
```

4. **Configure the environment:**
Create a `.env` file in the root directory and add your Groq API key.
```env
GROQ_API_KEY=gsk_your_api_key_here
```

---

## 🛠️ Usage

1. **Launch the Guardian UI**
Start the Streamlit interface, which concurrently boots the UI and background watcher.
```bash
streamlit run app.py
```

2. **Select your Sandbox (The Memory)**
In the Streamlit sidebar, click **"Browse Folder"** to select a specific project directory to sandbox and index. The background Watchdog will immediately index the folder into a hidden `.chroma_db` database and listen for real-time changes.

3. **Interact with the Agent (The Brain & Hands)**
Do not treat this like a standard ChatGPT prompt. Give it actionable tasks! 

**Example Tasks:**
- *"How does the `SimpleCalculator` class handle division errors? Can you rewrite the method to return 0 instead of raising an error?"*
- *"Search the codebase for the RAG indexing logic. Read the file, change the chunk size from 4000 to 2500, save it, and then run `python rag.py` to test your changes."*
- *"Create a new file called `test_script.py` in my sample folder that prints 'Hello World', then run it."*

---

## ⚠️ Security Notice

This agent has access to a terminal execution tool (`run_command`) and file overwrite tools (`write_file`). 
While it features path-based sandboxing to restrict access to the directory you explicitly select in the UI, it is still executing terminal commands on your local OS. **Do not select root directories or critical system folders as your sandbox.** Use it strictly within isolated project workspaces.
