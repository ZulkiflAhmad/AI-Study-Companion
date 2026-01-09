"""
FastAPI Main Application
Core backend server
"""
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend import config
from backend.routes import upload, query, chat

# Configure logging
logging.basicConfig(
    level=config.LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title=config.API_TITLE,
    description=config.API_DESCRIPTION,
    version=config.API_VERSION
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(upload.router)
app.include_router(query.router)
app.include_router(chat.router)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": config.API_TITLE,
        "version": config.API_VERSION,
        "status": "running"
    }


@app.get("/status")
async def status():
    """API status endpoint"""
    return {
        "status": "operational",
        "embedding_model": config.EMBEDDING_MODEL,
        "llm_model": config.OLLAMA_MODEL,
        "llm_base_url": config.OLLAMA_BASE_URL,
        "chunk_size": config.CHUNK_SIZE,
        "top_k": config.TOP_K
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app:app",
        host=config.FASTAPI_HOST,
        port=config.FASTAPI_PORT,
        reload=True
    )
