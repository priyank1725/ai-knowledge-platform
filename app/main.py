from fastapi import FastAPI
from app.api.category import router as category_router
from app.api.document import router as document_router
from app.api.rule import router as rule_router
from app.api.search import router as search_router
from app.api.tag import router as tag_router
from app.api.tenant import router as tenant_router

app = FastAPI()

app.include_router(category_router)
app.include_router(document_router)
app.include_router(rule_router)
app.include_router(search_router)
app.include_router(tag_router)
app.include_router(tenant_router)

@app.get("/")
def root():
    return {
        "success": True,
        "data": {
            "message": "AI Knowledge Platform API"
        }
    }
