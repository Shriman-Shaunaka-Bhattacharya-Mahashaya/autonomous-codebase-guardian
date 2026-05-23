# rag.py
import os
import warnings
import logging

# --- CRITICAL FIX: Silence all stdio vomit that breaks the MCP JSON pipe ---
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
warnings.filterwarnings("ignore")
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
# -------------------------------------------------------------------------

import chromadb
from chromadb.utils import embedding_functions

# Use a free, local, lightweight embedding model
EMBED_MODEL = "all-MiniLM-L6-v2"
embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)

# Persistent local DB
chroma_client = chromadb.PersistentClient(path="./.chroma_db")
collection = chroma_client.get_or_create_collection(name="codebase", embedding_function=embedding_fn)

def index_codebase(directory_path: str):
    """Scans the directory, chunks code files, and saves them to the vector database."""
    print(f"Indexing codebase at {directory_path}...")
    valid_extensions = {".py", ".js", ".ts", ".md", ".json"}
    
    documents = []
    metadatas = []
    ids = []
    
    for root, _, files in os.walk(directory_path):
        # Ignore common heavy/irrelevant folders
        if any(ignored in root for ignored in ["venv", ".git", "__pycache__", "node_modules"]):
            continue
            
        for file in files:
            ext = os.path.splitext(file)[1]
            if ext in valid_extensions:
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        content = f.read()
                        
                    # Simple chunking by file (For production, you'd chunk by functions/classes)
                    # We restrict to first 4000 chars to avoid memory blowing up
                    chunks = [content[i:i+4000] for i in range(0, len(content), 4000)]
                    
                    for idx, chunk in enumerate(chunks):
                        documents.append(chunk)
                        metadatas.append({"file_path": file_path, "chunk": idx})
                        ids.append(f"{file_path}_{idx}")
                        
                except Exception as e:
                    print(f"Failed to read {file_path}: {e}")

    if documents:
        collection.upsert(documents=documents, metadatas=metadatas, ids=ids)
        print(f"Successfully indexed {len(documents)} chunks.")
    else:
        print("No valid files found.")

def search_codebase(query: str, n_results: int = 3) -> str:
    """Queries the local vector DB to find relevant code snippets."""
    results = collection.query(query_texts=[query], n_results=n_results)
    
    if not results["documents"][0]:
        return "No relevant code found in the indexed codebase."
        
    context = ""
    for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
        context += f"\n--- File: {meta['file_path']} ---\n{doc}\n"
        
    return context

if __name__ == "__main__":
    # Run this once manually to index your current folder
    index_codebase(".")