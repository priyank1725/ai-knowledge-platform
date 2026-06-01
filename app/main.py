from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.api.auth import router as auth_router
from app.api.category import router as category_router
from app.api.document import router as document_router
from app.api.job import router as job_router
from app.api.rule import router as rule_router
from app.api.search import router as search_router
from app.api.tag import router as tag_router
from app.api.tenant import router as tenant_router
from app.api.responses import success_response

app = FastAPI()

app.include_router(auth_router)
app.include_router(category_router)
app.include_router(document_router)
app.include_router(job_router)
app.include_router(rule_router)
app.include_router(search_router)
app.include_router(tag_router)
app.include_router(tenant_router)


@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "data": None,
            "meta": {
                "error": {
                    "detail": exc.detail,
                    "status_code": exc.status_code,
                }
            },
        },
    )


@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "data": None,
            "meta": {
                "error": {
                    "detail": exc.errors(),
                    "status_code": 422,
                }
            },
        },
    )


@app.get("/")
def root():
    return success_response({"message": "AI Knowledge Platform API"})
