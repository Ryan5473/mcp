# mcp_server.py
import os
from dotenv import load_dotenv
from fastmcp import FastMCP
from supabase import create_client, Client

# 1. Load credentials from .env
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("❌ Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in .env file")

# 2. Connect to Supabase
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# 3. Create FastMCP instance
mcp = FastMCP("SupabaseRoomServer")


# 4. Define the tool for your 'rooms' table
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

    # Select fields matching your exact schema: id, created_at, name, description, type, url
    query = supabase.table("rooms").select("id, created_at, name, description, type, url")

    if room_type:
        query = query.ilike("type", f"%{room_type}%")

    if search_term:
        query = query.or_(f"name.ilike.%{search_term}%,description.ilike.%{search_term}%")

    response = query.limit(limit).execute()
    return response.data


# 5. Run as standalone SSE server if executed directly
if __name__ == "__main__":
    print("🚀 Starting FastMCP Server on http://127.0.0.1:8000/sse ...")
    mcp.run(transport="sse", host="127.0.0.1", port=8000)
