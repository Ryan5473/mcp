# bot1.py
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

# 2. Add Root Route so visiting http://127.0.0.1:5000 in a browser won't show "Not Found"
@app.get("/")
def home():
    return {"status": "Online", "message": "Send a POST request to /api/chat"}

# 3. Main AI Chat Endpoint
@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    try:
        # Connect to your running FastMCP Server (port 8000)
        async with MCPClient("http://127.0.0.1:8000/sse") as mcp_client:
            
            # Read available tools from FastMCP
            tools_list = await mcp_client.list_tools()
            
            # Convert MCP tools to Gemini declarations
            gemini_tools = []
            for tool in tools_list.tools:
                gemini_tools.append({
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.inputSchema
                })

            # Call Google AI Studio (Gemini)
            initial_response = gemini_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=request.prompt,
                config=types.GenerateContentConfig(
                    tools=[{"function_declarations": gemini_tools}]
                )
            )

            # Check if Gemini wants to call an MCP tool
            if initial_response.function_calls:
                call = initial_response.function_calls[0]
                print(f"🤖 [Gemini Called Tool]: {call.name} with args {call.args}")

                # Execute tool via FastMCP
                mcp_result = await mcp_client.call_tool(
                    name=call.name,
                    arguments=call.args
                )

                # Send tool response back to Gemini for final output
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

            return {"result": initial_response.text}

    except Exception as e:
        print(f"❌ Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=5000)
