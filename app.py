# app.py
import streamlit as st
import asyncio
import tkinter as tk
from tkinter import filedialog
from agent import run_agent_query
from rag import index_codebase, start_watcher

st.set_page_config(page_title="Autonomous Codebase Guardian", layout="wide")
st.title("🛡️ Autonomous Codebase Guardian")

# Sidebar for controls
with st.sidebar:
    st.header("Settings")
    
    if "index_path" not in st.session_state:
        st.session_state.index_path = "."
        
    def select_folder():
        root = tk.Tk()
        root.withdraw()
        root.wm_attributes('-topmost', 1)
        folder = filedialog.askdirectory(master=root)
        root.destroy()
        if folder:
            st.session_state.index_path = folder

    st.button("Browse Folder", on_click=select_folder)
    st.text_input("Directory to Index (RAG)", key="index_path")
    
    # Start the background watcher daemon
    start_watcher(st.session_state.index_path)
    
    if st.button("Re-Index Codebase"):
        with st.spinner("Indexing code into ChromaDB..."):
            index_codebase(st.session_state.index_path)
            st.success("Indexing complete!")

# Chat interface
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

user_input = st.chat_input("Ask the Guardian to investigate or fix a bug...")

if user_input:
    # Render user prompt
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)
        
    # Render assistant response
    with st.chat_message("assistant"):
        status_box = st.empty()
        
        # Callback to update the UI with what the agent is doing
        def update_status(status_text):
            status_box.info(status_text)
            
        # Run the async agent loop in Streamlit
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            final_answer = loop.run_until_complete(
                run_agent_query(st.session_state.messages, allowed_dir=st.session_state.index_path, yield_callback=update_status)
            )
            status_box.empty() # Clear the status box once done
            st.markdown(final_answer)
            st.session_state.messages.append({"role": "assistant", "content": final_answer})
        except Exception as e:
            # Extract underlying exceptions from ExceptionGroup if present
            if hasattr(e, 'exceptions'):
                err_msg = ", ".join(str(sub_e) for sub_e in e.exceptions)
                st.error(f"Agent crashed (TaskGroup error): {err_msg}")
            else:
                st.error(f"Agent crashed: {e}")