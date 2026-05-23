# 🛡️ Autonomous Codebase Guardian

An autonomous, full-stack AI agent that acts as a local system administrator and senior developer. It does not just chat about your code; it reads the files, rewrites them, and executes terminal commands to test its own fixes.

Built by marrying local **Retrieval-Augmented Generation (RAG)** for memory with the **Model Context Protocol (MCP)** for execution.

## 🧠 System Architecture

The project strictly decouples infrastructure into distinct layers to maintain security and prevent LLM context-window exhaustion:

* **LLM Orchestrator:** Groq API (`openai/gpt-oss-120b`) running an asynchronous ReAct (Reason + Act) loop.
* **Vector Memory (RAG):** Local ChromaDB utilizing Hugging Face's `all-MiniLM-L6-v2` for zero-cost, localized semantic code chunking.
* **Tooling Layer (MCP):** FastMCP server exposing controlled OS-level capabilities (file reading, file writing, codebase search, terminal execution).
* **Observability & UI:** Streamlit interface for real-time monitoring of agent reasoning and tool usage.

## ⚙️ Prerequisites

* **Python 3.10+** (Developed on Python 3.14.x)
* A free [Groq API Key](https://console.groq.com/) for fast inference.

## 🚀 Installation & Setup

1. **Clone the repository:**

```bash
   git clone [https://github.com/YourUsername/autonomous-codebase-guardian.git](https://github.com/YourUsername/autonomous-codebase-guardian.git)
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
   pip install "mcp[cli]" chromadb sentence-transformers openai streamlit python-dotenv torchvision
```

4. **Configure the environment:**

Create a .env file in the root directory and add your Groq API key. (Note: This file is gitignored for security).

```Code snippet
   GROQ_API_KEY=gsk_your_api_key_here
```

## 🛠️ Usage

1. **Index the Codebase (The Memory)**

Before the agent can help you, it needs to map your local files into its vector database.
You can do this directly via the Streamlit UI sidebar, or manually by running:

```bash
python rag.py
```

This will create a hidden .chroma_db folder containing your local embeddings.

---

2. **Launch the Guardian (The Brain & Hands)**

Start the Streamlit interface, which concurrently boots the MCP Server and the Agent execution loop.

```bash
streamlit run app.py
```

---

3. **Example Tasks**

Do not treat this like ChatGPT. Give it actionable tasks. Paste these into the Streamlit UI:

*"Search the codebase for the RAG indexing logic. Read the file, change the chunk size from 4000 to 2500, save it, and then run python rag.py to test your changes."*

*"Find where the Groq LLM model is defined. Read that file and tell me the exact model string being used."*

*"Create a new file called test_script.py that prints 'Hello World', then run it."*

## ⚠️ Safety Warning

This agent has access to a terminal execution tool (run_command) and file overwrite tools (write_file). It operates inside the directory you launch it from. Do not run this tool in root directories or critical system folders. Use it strictly within isolated project workspaces.

