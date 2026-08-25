# app.py
import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from google import genai
from google.genai import types
from fastmcp import Client as MCPClient
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

# 1. Initialize Google AI Studio Client
GEMINI_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_KEY:
    raise ValueError("❌ Missing GEMINI_API_KEY in .env file")

gemini_client = genai.Client(api_key=GEMINI_KEY)

class ChatRequest(BaseModel):
    prompt: str

@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    try:
        # 2. Connect to your running FastMCP Server (port 8000)
        async with MCPClient("http://127.0.0.1:8000/sse") as mcp_client:
            
            # 3. Read the 'fetch_rooms' tool from FastMCP
            tools_list = await mcp_client.list_tools()
            
            # Format MCP tools into Gemini declarations
            gemini_tools = []
            for tool in tools_list.tools:
                gemini_tools.append({
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.inputSchema
                })

            # 4. First call to Gemini AI Studio
            initial_response = gemini_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=request.prompt,
                config=types.GenerateContentConfig(
                    tools=[{"function_declarations": gemini_tools}]
                )
            )

            # 5. Handle Tool Call if Gemini wants to query Supabase
            if initial_response.function_calls:
                call = initial_response.function_calls[0]
                print(f"🤖 [Gemini Called MCP Tool]: {call.name} with args {call.args}")

                # Execute the 'fetch_rooms' tool on FastMCP
                mcp_result = await mcp_client.call_tool(
                    name=call.name,
                    arguments=call.args
                )

                # Send Supabase room results back to Gemini for final response synthesis
                final_response = gemini_client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=[
                        {"role": "user", "parts": [{"text": request.prompt}]},
                        {"role": "model", "parts": [{"function_call": call}]},
                        {
                            "role": "user",
                            "parts": [{
                                "function_response": {
                                    "name": call.name,
                                    "response": {"output": mcp_result.content}
                                }
                            }]
                        }
                    ]
                )
                return {"result": final_response.text}

            # Return plain response if no tool was invoked
            return {"result": initial_response.text}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=5000)
