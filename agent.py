# agent.py
import os
import json
import asyncio
import sys
from dotenv import load_dotenv
from openai import AsyncOpenAI

from mcp.client.stdio import stdio_client, StdioServerParameters
from mcp import ClientSession

load_dotenv()

# We are using Groq for fast, free inference (Llama 3 70B is excellent at tool use)
llm_client = AsyncOpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1"
)
MODEL = "openai/gpt-oss-120b"

async def run_agent_query(chat_history: list, allowed_dir: str, yield_callback=None):
    """
    Connects to the MCP server, initializes tools, and loops the LLM 
    until the problem is solved.
    """
    # 1. Define how to start the MCP server
    server_params = StdioServerParameters(
        command=sys.executable,  # <--- CHANGED: Forces the venv Python
        args=["server.py", "--allowed-dir", allowed_dir]
    )
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            mcp_tools = await session.list_tools()
            
            # 2. Convert MCP tools to OpenAI Tool Schema
            openai_tools = []
            for t in mcp_tools.tools:
                openai_tools.append({
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.input_schema
                    }
                })
            
            messages = [
                {
                    "role": "system", 
                    "content": "You are a senior developer assistant with access to local codebase tools. Use the tools available to you to gather context and answer user queries accurately. CRITICAL: Once you have enough information to answer the user's request, provide your final response directly and DO NOT call any more tools. If you cannot find the answer after a few searches, just tell the user what you found and stop."
                }
            ]
            
            # Append the conversational memory
            messages.extend(chat_history)
            
            # 3. The ReAct Execution Loop
            max_iterations = 50
            for i in range(max_iterations):
                if yield_callback:
                    yield_callback(f"🧠 Thinking... (Iteration {i+1})")
                
                response = await llm_client.chat.completions.create(
                    model=MODEL,
                    messages=messages,
                    tools=openai_tools,
                    tool_choice="auto"
                )
                
                msg = response.choices[0].message
                messages.append(msg) # Save LLM response to history
                
                # If LLM didn't call a tool, it's done. Return the final answer.
                if not msg.tool_calls:
                    return msg.content
                
                # 4. Execute the requested tools
                for tool_call in msg.tool_calls:
                    tool_name = tool_call.function.name
                    args = json.loads(tool_call.function.arguments)
                    
                    if yield_callback:
                        yield_callback(f"🛠️ Executing: `{tool_name}` with args: {args}")
                        
                    try:
                        # Call the actual MCP tool on the server
                        tool_result = await session.call_tool(tool_name, arguments=args)
                        
                        # Tool results come back as a list of content blocks
                        result_text = tool_result.content[0].text if tool_result.content else "No output."
                    except Exception as e:
                        result_text = f"Error executing tool {tool_name}: {e}"
                    
                    # Pass the result back to the LLM
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": tool_name,
                        "content": result_text
                    })
            
            return "Error: Agent reached maximum iterations without completing the task."