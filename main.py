from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.router import api_router
from config import settings


app = FastAPI(
    title=settings.app_name,
    description="Policy-grounded RAG and answer verification API",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin,http://localhost:5173],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(api_router)


@app.get("/")
async def read_root() -> dict[str, str]:
    return {"message": "Health status 200"}
