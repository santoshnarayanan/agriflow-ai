"""FastAPI application. Run with: uvicorn agriflow.api.main:app --reload

Interactive docs: http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from agriflow import __version__
from agriflow.api.routes.agent import router as agent_router
from agriflow.api.routes.chat import router as chat_router
from agriflow.api.routes.crops import crops_router, field_crops_router
from agriflow.api.routes.documents import router as documents_router
from agriflow.api.routes.farms import router as farms_router
from agriflow.api.routes.fields import farm_fields_router, fields_router
from agriflow.api.routes.knowledge import router as knowledge_router
from agriflow.api.routes.readings import router as readings_router
from agriflow.claude.client import ModelReplyError, ModelUnavailableError
from agriflow.services.errors import BusinessRuleError, NotFoundError


def create_app() -> FastAPI:
    app = FastAPI(
        title="AGRIFLOW-AI",
        version=__version__,
        description="Agricultural intelligence platform: farms, fields and crops.",
    )

    app.include_router(farms_router)
    app.include_router(farm_fields_router)
    app.include_router(fields_router)
    app.include_router(field_crops_router)
    app.include_router(crops_router)
    app.include_router(chat_router)
    app.include_router(agent_router)
    app.include_router(documents_router)
    app.include_router(knowledge_router)
    app.include_router(readings_router)

    @app.exception_handler(NotFoundError)
    async def not_found(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(BusinessRuleError)
    async def business_rule(_: Request, exc: BusinessRuleError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(ModelReplyError)
    async def model_reply(_: Request, exc: ModelReplyError) -> JSONResponse:
        # 502: the upstream model answered, but not usably. Ask the user to retry.
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    @app.exception_handler(ModelUnavailableError)
    async def model_unavailable(_: Request, exc: ModelUnavailableError) -> JSONResponse:
        # 503: Claude could not be reached or refused the call. Retrying later may work.
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    return app


app = create_app()
