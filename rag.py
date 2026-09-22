# rag.py
import os
import warnings
import logging
import json
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# --- CRITICAL FIX: Silence all stdio vomit that breaks the MCP JSON pipe ---
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
warnings.filterwarnings("ignore")
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
# -------------------------------------------------------------------------

import chromadb
from chromadb.utils import embedding_functions

try:
    import tree_sitter
    import tree_sitter_python
    HAS_TREE_SITTER = True
except ImportError:
    HAS_TREE_SITTER = False
    print("Warning: tree_sitter or tree_sitter_python not installed. Falling back to character chunking.")

# Use a free, local, lightweight embedding model
EMBED_MODEL = "all-MiniLM-L6-v2"
embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)

# Persistent local DB
chroma_client = None
collection = None

def get_collection():
    global chroma_client, collection
    if collection is None:
        chroma_client = chromadb.PersistentClient(path="./.chroma_db")
        collection = chroma_client.get_or_create_collection(name="codebase", embedding_function=embedding_fn)
    return collection

TIMESTAMPS_FILE = "./.chroma_db/file_timestamps.json"

def load_timestamps():
    if os.path.exists(TIMESTAMPS_FILE):
        with open(TIMESTAMPS_FILE, "r") as f:
            return json.load(f)
    return {}

def save_timestamps(timestamps):
    with open(TIMESTAMPS_FILE, "w") as f:
        json.dump(timestamps, f)

def index_single_file(file_path: str, timestamps: dict) -> bool:
    """Indexes a single file if it has changed. Returns True if updated."""
    try:
        current_mtime = os.path.getmtime(file_path)
    except FileNotFoundError:
        return False
        
    # Delta Check
    if file_path in timestamps and timestamps[file_path] == current_mtime:
        return False
        
    ext = os.path.splitext(file_path)[1]
    
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            
        # Delete old chunks to prevent ghost data
        col = get_collection()
        existing = col.get(where={"file_path": file_path})
        if existing and existing["ids"]:
            col.delete(ids=existing["ids"])
            
        chunks, extra_metas = get_semantic_chunks(content, ext)
        
        documents = []
        metadatas = []
        ids = []
        
        for idx, (chunk, extra_meta) in enumerate(zip(chunks, extra_metas)):
            documents.append(chunk)
            
            meta = {"file_path": file_path, "chunk": idx}
            meta.update(extra_meta)
            metadatas.append(meta)
            ids.append(f"{file_path}_{idx}")
            
        if documents:
            get_collection().upsert(documents=documents, metadatas=metadatas, ids=ids)
            
        timestamps[file_path] = current_mtime
        return True
    except Exception as e:
        print(f"Failed to read/index {file_path}: {e}")
        return False

def get_semantic_chunks(content: str, ext: str) -> tuple[list[str], list[dict]]:
    """Uses tree-sitter to semantically chunk code and extract chunk-level metadata."""
    if not HAS_TREE_SITTER or ext != ".py":
        chunks = [content[i:i+4000] for i in range(0, len(content), 4000)]
        return chunks, [{} for _ in chunks]
    
    try:
        # Initialize parser
        parser = tree_sitter.Parser()
        parser.language = tree_sitter.Language(tree_sitter_python.language())
        
        # Parse content
        tree = parser.parse(bytes(content, "utf8"))
        
        chunks = []
        chunk_metas = []
        
        def add_chunk(text, meta):
            chunks.append(text)
            chunk_metas.append(meta)
            
        # A simple AST traversal looking for major nodes (functions and classes)
        def traverse(node, current_class=None):
            if node.type == 'class_definition':
                # Extract class name for metadata
                class_name = "Unknown"
                for child in node.children:
                    if child.type == 'identifier':
                        class_name = content[child.start_byte:child.end_byte]
                        break
                
                node_text = content[node.start_byte:node.end_byte]
                if len(node_text) > 4000:
                    # Class is too big, traverse its children (methods)
                    for child in node.children:
                        if child.type == 'block':
                            for statement in child.children:
                                traverse(statement, current_class=class_name)
                else:
                    add_chunk(node_text, {"class_name": class_name} if class_name != "Unknown" else {})
            
            elif node.type == 'function_definition':
                node_text = content[node.start_byte:node.end_byte]
                meta = {"class_name": current_class} if current_class else {}
                
                if len(node_text) > 4000:
                    # Function is still too massive, fallback to blind chunking
                    sub_chunks = [node_text[i:i+4000] for i in range(0, len(node_text), 4000)]
                    for c in sub_chunks:
                        add_chunk(c, meta)
                else:
                    add_chunk(node_text, meta)
            else:
                for child in node.children:
                    traverse(child, current_class)
                    
        traverse(tree.root_node)
        
        # Fallback if no classes/functions found
        if not chunks:
            chunks = [content[i:i+4000] for i in range(0, len(content), 4000)]
            chunk_metas = [{} for _ in chunks]
            
        return chunks, chunk_metas
        
    except Exception as e:
        print(f"Tree-sitter parsing failed, falling back to character chunking: {e}")
        chunks = [content[i:i+4000] for i in range(0, len(content), 4000)]
        return chunks, [{} for _ in chunks]

def index_codebase(directory_path: str):
    """Scans the directory, chunks code files, and saves them to the vector database."""
    print(f"Indexing codebase at {directory_path}...")
    valid_extensions = {".py", ".js", ".ts", ".md", ".json"}
    
    timestamps = load_timestamps()
    updated_count = 0
    
    for root, _, files in os.walk(directory_path):
        # Ignore common heavy/irrelevant folders
        if any(ignored in root for ignored in ["venv", ".git", "__pycache__", "node_modules", ".chroma_db"]):
            continue
            
        for file in files:
            ext = os.path.splitext(file)[1]
            if ext in valid_extensions:
                file_path = os.path.join(root, file)
                if index_single_file(file_path, timestamps):
                    updated_count += 1

    save_timestamps(timestamps)
    print(f"Successfully processed {updated_count} updated files.")

class CodebaseEventHandler(FileSystemEventHandler):
    def __init__(self, directory_path):
        self.directory_path = directory_path
        self.valid_extensions = {".py", ".js", ".ts", ".md", ".json"}
        
    def _is_valid(self, path):
        if any(ignored in path for ignored in ["venv", ".git", "__pycache__", "node_modules", ".chroma_db"]):
            return False
        return os.path.splitext(path)[1] in self.valid_extensions

    def on_modified(self, event):
        if not event.is_directory and self._is_valid(event.src_path):
            print(f"Watchdog: Modified {event.src_path}")
            timestamps = load_timestamps()
            if index_single_file(event.src_path, timestamps):
                save_timestamps(timestamps)
                
    def on_created(self, event):
        if not event.is_directory and self._is_valid(event.src_path):
            print(f"Watchdog: Created {event.src_path}")
            timestamps = load_timestamps()
            if index_single_file(event.src_path, timestamps):
                save_timestamps(timestamps)
                
    def on_deleted(self, event):
        if not event.is_directory and self._is_valid(event.src_path):
            print(f"Watchdog: Deleted {event.src_path}")
            timestamps = load_timestamps()
            col = get_collection()
            existing = col.get(where={"file_path": event.src_path})
            if existing and existing["ids"]:
                col.delete(ids=existing["ids"])
            if event.src_path in timestamps:
                del timestamps[event.src_path]
                save_timestamps(timestamps)

watcher_observer = None

def start_watcher(directory_path: str):
    global watcher_observer
    if watcher_observer is not None:
        return
        
    event_handler = CodebaseEventHandler(directory_path)
    watcher_observer = Observer()
    watcher_observer.schedule(event_handler, directory_path, recursive=True)
    watcher_observer.daemon = True
    watcher_observer.start()
    print(f"Started real-time watchdog on {directory_path}")

def search_codebase(query: str, n_results: int = 3) -> str:
    """Queries the local vector DB to find relevant code snippets."""
    col = get_collection()
    results = col.query(query_texts=[query], n_results=n_results)
    
    if not results["documents"][0]:
        return "No relevant code found in the indexed codebase."
        
    context = ""
    for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
        context += f"\n--- File: {meta['file_path']} ---\n{doc}\n"
        
    return context

if __name__ == "__main__":
    # Run this once manually to index your current folder
    index_codebase(".")