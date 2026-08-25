# mcp_server.py
import os
from dotenv import load_dotenv
from fastmcp import FastMCP
from supabase import create_client, Client

# 1. Load environment variables from .env file
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("❌ Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in .env file")

# 2. Initialize the Supabase Client
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# 3. Initialize the FastMCP Server
mcp = FastMCP("SupabaseRoomServer")


# 4. Define the Tool exposed to Gemini AI Studio
@mcp.tool()
def fetch_rooms(room_type: str = "", search_term: str = "", limit: int = 5) -> list:
    """
    Fetches room streams from the Supabase 'rooms' table filtered by type or name/description.

    Args:
        room_type: Filter by specific room type (e.g., 'lofi', 'gaming', 'study', 'audio', 'video')
        search_term: Keyword search matching room name or description
        limit: Max number of room records to return (default 5)
    """
    print(f"⚡ [MCP Tool Executing]: Searching 'rooms' table (type='{room_type}', search='{search_term}')...")

    # Target your 'rooms' table and select your specific columns
    query = supabase.table("rooms").select("id, created_at, name, description, type, url")

    # Filter by 'type' if provided
    if room_type:
        query = query.ilike("type", f"%{room_type}%")

    # Filter by 'name' or 'description' keyword if provided
    if search_term:
        query = query.or_(f"name.ilike.%{search_term}%,description.ilike.%{search_term}%")

    # Execute query with limit
    response = query.limit(limit).execute()

    return response.data


# 5. Run the MCP Server over Server-Sent Events (SSE)
if __name__ == "__main__":
    print("🚀 Starting FastMCP Server for 'rooms' table on http://127.0.0.1:8000/sse ...")
    mcp.run(transport="sse", host="127.0.0.1", port=8000)
