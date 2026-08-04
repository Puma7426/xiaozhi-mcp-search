import os
import asyncio
import json
import httpx
import websockets
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GOOGLE_CSE_ID = os.getenv("GOOGLE_CSE_ID")
XIAOZHI_WS_URL = "wss://api.xiaozhi.me/mcp/?token=eyJhbGciOiJFUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOjEwMTA5ODcsImFnZW50SWQiOjIxNDY3MjYsImVuZHBvaW50SWQiOiJhZ2VudF8yMTQ2NzI2IiwicHVycG9zZSI6Im1jcC1lbmRwb2ludCIsImlhdCI6MTc4NTgwNzY5OCwiZXhwIjoxODE3MzY1Mjk4fQ.zrTgSSBfC1jv5apqgRsrVjyztGHLcxLYU-YyOsQy6-N4eYlPSlRy6WTisVI4NNq1AxKorImC6DlK42BwvUr5VQ"

class SearchRequest(BaseModel):
    keywords: str

async def ejecutar_busqueda_google(query: str):
    if not GOOGLE_API_KEY or not GOOGLE_CSE_ID:
        return {"error": "Credenciales de Google no configuradas en el servidor."}
    
    url = "https://www.googleapis.com/customsearch/v1"
    params = {
        "key": GOOGLE_API_KEY,
        "cx": GOOGLE_CSE_ID,
        "q": query,
        "num": 3
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params)
            
        if response.status_code != 200:
            return {"error": f"Error en Google API: {response.text}"}
            
        search_data = response.json()
        items = search_data.get("items", [])
        
        results = []
        for item in items:
            results.append({
                "title": item.get("title"),
                "snippet": item.get("snippet"),
                "link": item.get("link")
            })
        return {"success": True, "results": results}
    except Exception as e:
        return {"error": str(e)}

async def xiaozhi_websocket_worker():
    while True:
        try:
            print(f"Conectando a Xiaozhi WebSocket...")
            async with websockets.connect(XIAOZHI_WS_URL) as websocket:
                print("¡Conectado exitosamente a Xiaozhi!")
                async for message in websocket:
                    print(f"Mensaje recibido de Xiaozhi: {message}")
                    data = json.loads(message)
                    msg_id = data.get("id")
                    method = data.get("method")
                    
                    # 1. Responder al protocolo de inicialización de MCP
                    if method == "initialize":
                        init_response = {
                            "jsonrpc": "2.0",
                            "id": msg_id,
                            "result": {
                                "protocolVersion": "2024-11-05",
                                "capabilities": {
                                    "tools": {}
                                },
                                "serverInfo": {
                                    "name": "google-search-mcp",
                                    "version": "1.0.0"
                                }
                            }
                        }
                        await websocket.send(json.dumps(init_response))
                    
                    # 2. Responder a la solicitud de listar herramientas disponibles
                    elif method == "tools/list":
                        list_response = {
                            "jsonrpc": "2.0",
                            "id": msg_id,
                            "result": {
                                "tools": [
                                    {
                                        "name": "web_search",
                                        "description": "Busca información actualizada en Google",
                                        "inputSchema": {
                                            "type": "object",
                                            "properties": {
                                                "keywords": {
                                                    "type": "string",
                                                    "description": "Términos de búsqueda"
                                                }
                                            },
                                            "required": ["keywords"]
                                        }
                                    }
                                ]
                            }
                        }
                        await websocket.send(json.dumps(list_response))
                        print(f"Herramientas enviadas a Xiaozhi con ID {msg_id}")

                    # 3. Ejecutar la herramienta cuando el agente la llame
                    elif method == "tools/call":
                        params = data.get("params", {})
                        tool_name = params.get("name")
                        arguments = params.get("arguments", {})
                        
                        print(f"Herramienta solicitada: {tool_name} con argumentos: {arguments}")
                        
                        if tool_name in ["web_search", "search", "google_search"]:
                            query = arguments.get("keywords") or arguments.get("query", "")
                            resultado = await ejecutar_busqueda_google(query)
                            
                            response_message = {
                                "jsonrpc": "2.0",
                                "id": msg_id,
                                "result": {
                                    "content": [
                                        {
                                            "type": "text",
                                            "text": json.dumps(resultado)
                                        }
                                    ]
                                }
                            }
                            await websocket.send(json.dumps(response_message))
        except Exception as e:
            print(f"Desconexión en WebSocket de Xiaozhi: {e}. Reintentando en 10 segundos...")
            await asyncio.sleep(10)

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(xiaozhi_websocket_worker())

@app.post("/search")
async def web_search(data: SearchRequest):
    return await ejecutar_busqueda_google(data.keywords)

@app.get("/")
def health_check():
    return {"status": "Servidor MCP de Google Search y WebSocket en la nube funcionando correctamente"}
