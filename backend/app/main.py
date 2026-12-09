
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings

app=FastAPI(
    title="Document Copilot")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True, 
    allow_methods=["*"],
    allow_headers=["*"],
)
@app.get("/")
async def root() -> dict:
    return {
        "message": "Welcome to Document Copilot API",
        "status": "running",
        "docs": "/docs",
        "health": "/health",
    }

@app.get("/health")
async def health() -> dict: 
    return {"status": "ok"}








