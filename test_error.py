import asyncio
from agent import run_agent_query
import rag

def dummy_callback(status):
    pass

async def main():
    try:
        print("Simulating app.py locking the database...")
        # Force initialization in the main process (like Streamlit does)
        rag.get_collection()
        print("Database locked by main process. Now spawning MCP server...")
        
        response = await run_agent_query([{"role": "user", "content": "How does the SimpleCalculator handle division by zero?"}], yield_callback=dummy_callback)
        print("SUCCESS! No crash.")
    except Exception as e:
        print(f"ERROR CAUGHT:")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())