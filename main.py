from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from duckduckgo_search import DDGS

app = FastAPI()

class SearchRequest(BaseModel):
    query: str

@app.post("/search")
async def web_search(data: SearchRequest):
    try:
        with DDGS() as ddgs:
            results = [r for r in ddgs.text(data.query, max_results=3)]
        return {"results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
def health_check():
    return {"status": "Servidor MCP en la nube funcionando correctamente"}
