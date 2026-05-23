# test_error.py
import asyncio
import traceback
from agent import run_agent_query

async def test_run():
    print("Starting agent connection...")
    try:
        def callback(msg):
            print(msg)
            
        result = await run_agent_query("Find the file responsible for RAG indexing. Read it, and tell me exactly what embedding model is being used. Then, explain how I could modify the chunk size.", yield_callback=callback)
        print("Final Output:", result)
        
    except ExceptionGroup as eg:
        print("\n--- THE HIDDEN MCP ERROR(S) ---")
        for exc in eg.exceptions:
            print(f"Error Type: {type(exc).__name__}")
            print(f"Message: {exc}")
            traceback.print_exception(type(exc), exc, exc.__traceback__)
            print("-------------------------------\n")
    except Exception as e:
        print(f"\nStandard Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_run())