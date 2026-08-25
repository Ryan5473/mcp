# bot2.py
import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from google import genai
from google.genai import types
from fastmcp import Client as MCPClient
from dotenv import load_dotenv

from mcp_server import mcp

load_dotenv()

app = FastAPI()

GEMINI_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_KEY:
    raise ValueError("❌ Missing GEMINI_API_KEY in .env file")

gemini_client = genai.Client(api_key=GEMINI_KEY)

class ChatRequest(BaseModel):
    prompt: str

# System instruction defining required columns for the rooms table
SYSTEM_INSTRUCTION = """
You are a Database Assistant for managing the 'rooms' table in Supabase.

Table Schema columns for 'rooms':
- name (Text)
- description (Text)
- type (Text, e.g. 'public', 'private', 'lofi')
- url (Text)

STRICT OPERATIONAL RULES:
1. To SEARCH rooms, you MUST have both:
   - room_type
   - search_term (keyword for name/description)

2. To CREATE a room, you MUST have ALL 4 required fields from the user:
   - name
   - description
   - type
   - url

3. IF ANY REQUIRED FIELD IS MISSING from the user's prompt:
   - DO NOT call any function/tool.
   - Respond directly to the user, listing clearly which specific columns/fields are still needed.
   - Keep asking questions until the user provides all necessary missing information.

4. ONLY execute a tool call when you have received all required values.
"""

def sanitize_schema(schema: dict) -> dict:
    if not isinstance(schema, dict):
        return schema
    cleaned = {}
    for k, v in schema.items():
        if k in ("additionalProperties", "additional_properties"):
            continue
        if isinstance(v, dict):
            cleaned[k] = sanitize_schema(v)
        elif isinstance(v, list):
            cleaned[k] = [sanitize_schema(item) if isinstance(item, dict) else item for item in v]
        else:
            cleaned[k] = v
    return cleaned

@app.get("/")
def home():
    return {"status": "Online", "message": "Send a POST request to /api/chat"}

@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    try:
        async with MCPClient(mcp) as mcp_client:
            tools_list = await mcp_client.list_tools()
            
            gemini_tools = [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": sanitize_schema(tool.inputSchema)
                }
                for tool in tools_list
            ]

            initial_response = gemini_client.models.generate_content(
                model="gemini-3.6-flash",
                contents=request.prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    tools=[{"function_declarations": gemini_tools}]
                )
            )

            if initial_response.function_calls:
                call = initial_response.function_calls[0]
                print(f"🤖 [Gemini Executing Tool Call]: {call.name} with args {call.args}")

                mcp_result = await mcp_client.call_tool(
                    name=call.name,
                    arguments=call.args
                )

                model_parts = initial_response.candidates[0].content.parts

                final_response = gemini_client.models.generate_content(
                    model="gemini-3.6-flash",
                    contents=[
                        types.Content(role="user", parts=[types.Part.from_text(text=request.prompt)]),
                        types.Content(role="model", parts=model_parts),
                        types.Content(
                            role="user",
                            parts=[
                                types.Part.from_function_response(
                                    name=call.name,
                                    response={"output": mcp_result.content}
                                )
                            ]
                        )
                    ]
                )
                return {"result": final_response.text}

            return {"result": initial_response.text}

    except Exception as e:
        print(f"❌ Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=5000)
