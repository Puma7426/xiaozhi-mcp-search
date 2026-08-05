import os
import asyncio
import json
import threading
import httpx
import websockets
from fastapi import FastAPI

app = FastAPI()

# Credenciales y URLs desde las variables de entorno de la nube
XIAOZHI_WS_URL = os.getenv("XIAOZHI_WS_URL", "")
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")

async def ejecutar_busqueda_google(query: str):
    if not SERPER_API_KEY:
        return "Error: No se configuró la API Key de Google Search (SERPER_API_KEY) en la nube."

    url = "https://google.serper.dev/search"
    headers = {
        "X-API-KEY": SERPER_API_KEY,
        "Content-Type": "application/json"
    }
    payload = {"q": query, "hl": "es"}

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, headers=headers, timeout=10.0)

        if response.status_code != 200:
            return f"Error al consultar Google: Código HTTP {response.status_code}"

        data = response.json()
        resultados_formateados = []

        organic_results = data.get("organic", [])
        if not organic_results:
            return "No se encontraron resultados en Google para esa búsqueda."

        for item in organic_results[:3]:
            title = item.get("title", "")
            snippet = item.get("snippet", "")
            resultados_formateados.append(f"Título: {title}\nDetalle: {snippet}")

        return "\n\n".join(resultados_formateados)

    except Exception as e:
        return f"Error en la conexión con la API de Google: {str(e)}"

async def run_websocket():
    if not XIAOZHI_WS_URL:
        print("ERROR: La variable de entorno XIAOZHI_WS_URL no está configurada.")
        return

    while True:
        try:
            print(f"Conectando al WebSocket de Xiaozhi...")
            async with websockets.connect(XIAOZHI_WS_URL) as websocket:
                print("¡Conectado exitosamente al broker de Xiaozhi desde la nube!")
                async for message in websocket:
                    data = json.loads(message)
                    msg_id = data.get("id")
                    method = data.get("method")

                    if method == "initialize":
                        init_response = {
                            "jsonrpc": "2.0",
                            "id": msg_id,
                            "result": {
                                "protocolVersion": "2024-11-05",
                                "capabilities": {"tools": {}},
                                "serverInfo": {"name": "google-search-mcp-cloud", "version": "1.0.0"}
                            }
                        }
                        await websocket.send(json.dumps(init_response))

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
                                                    "description": "Términos o palabras clave para buscar en Google"
                                                }
                                            },
                                            "required": ["keywords"]
                                        }
                                    }
                                ]
                            }
                        }
                        await websocket.send(json.dumps(list_response))

                    elif method == "tools/call":
                        params = data.get("params", {})
                        tool_name = params.get("name")
                        arguments = params.get("arguments", {})

                        if tool_name == "web_search":
                            query = arguments.get("keywords") or arguments.get("query", "")
                            resultado_texto = await ejecutar_busqueda_google(query)

                            response_message = {
                                "jsonrpc": "2.0",
                                "id": msg_id,
                                "result": {
                                    "content": [
                                        {
                                            "type": "text",
                                            "text": resultado_texto
                                        }
                                    ],
                                    "isError": False
                                }
                            }
                            await websocket.send(json.dumps(response_message))
        except Exception as e:
            print(f"Error en WebSocket: {e}. Reconectando en 5s...")
            await asyncio.sleep(5)

def start_background_loop():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(run_websocket())

@app.on_event("startup")
def startup_event():
    thread = threading.Thread(target=start_background_loop, daemon=True)
    thread.start()

@app.get("/")
def health_check():
    return {"status": "Servidor MCP de Google en la nube activo"}
