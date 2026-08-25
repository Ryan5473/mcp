# mcp_server.py
import os
from dotenv import load_dotenv
from fastmcp import FastMCP
from supabase import create_client, Client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("❌ Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in .env file")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
mcp = FastMCP("SupabaseRoomServer")


@mcp.tool()
def search_rooms(room_type: str, search_term: str, limit: int = 5) -> list:
    """
    Searches rooms table in Supabase.
    REQUIRES both room_type and search_term.
    """
    print(f"⚡ [MCP Tool]: Searching rooms (type='{room_type}', search='{search_term}')...")
    
    query = supabase.table("rooms").select("id, created_at, name, description, type, url")
    
    if room_type:
        query = query.ilike("type", f"%{room_type}%")
    if search_term:
        query = query.or_(f"name.ilike.%{search_term}%,description.ilike.%{search_term}%")

    response = query.limit(limit).execute()
    return response.data


@mcp.tool()
def create_room(name: str, description: str, room_type: str, url: str) -> dict:
    """
    Inserts a new record into the Supabase rooms table.
    REQUIRES all four parameters: name, description, room_type, url.
    """
    print(f"⚡ [MCP Tool]: Creating room '{name}'...")
    data = {
        "name": name,
        "description": description,
        "type": room_type,
        "url": url
    }
    response = supabase.table("rooms").insert(data).execute()
    return {"status": "success", "inserted": response.data}


if __name__ == "__main__":
    mcp.run(transport="sse", host="127.0.0.1", port=8000)
