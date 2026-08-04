import os
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

# Recuperamos las credenciales de Google configuradas en Render
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GOOGLE_CSE_ID = os.getenv("GOOGLE_CSE_ID")

class SearchRequest(BaseModel):
    keywords: str  # Cambiamos a 'keywords' como sugería la documentación oficial de Xiaozhi

@app.post("/search")
async def web_search(data: SearchRequest):
    """
    Busca información en internet utilizando Google Custom Search.
    Utiliza esta herramienta cuando necesites consultar datos actualizados, noticias o información web.
    """
    if not GOOGLE_API_KEY or not GOOGLE_CSE_ID:
        raise HTTPException(
            status_code=500, 
            detail="Las credenciales de Google (GOOGLE_API_KEY o GOOGLE_CSE_ID) no están configuradas en el servidor."
        )
    
    url = "https://www.googleapis.com/customsearch/v1"
    params = {
        "key": GOOGLE_API_KEY,
        "cx": GOOGLE_CSE_ID,
        "q": data.keywords,
        "num": 3  # Traemos los 3 resultados principales
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params)
            
        if response.status_code != 200:
            raise HTTPException(
                status_code=response.status_code, 
                detail=f"Error en la API de Google: {response.text}"
            )
            
        search_data = response.json()
        items = search_data.get("items", [])
        
        # Extraemos los títulos y fragmentos relevantes de los resultados
        results = []
        for item in items:
            results.append({
                "title": item.get("title"),
                "snippet": item.get("snippet"),
                "link": item.get("link")
            })
            
        return {"success": True, "results": results}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
def health_check():
    return {"status": "Servidor MCP de Google Search en la nube funcionando correctamente"}
