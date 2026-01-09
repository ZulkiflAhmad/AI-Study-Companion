"""
Configuration for AI Study Companion
"""
import os
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
VECTORS_DIR = DATA_DIR / "vectors"

# Ensure directories exist
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
VECTORS_DIR.mkdir(parents=True, exist_ok=True)

# Model Configuration
EMBEDDING_MODEL = "all-MiniLM-L6-v2"  # sentence-transformers model
EMBEDDING_DIM = 384  # Dimension of MiniLM embeddings
EMBEDDING_DIMENSION = 384  # Alias for compatibility

# LLM Configuration (Ollama)
OLLAMA_MODEL = "gemma:2b"  # Exact model name from Ollama
OLLAMA_BASE_URL = "http://localhost:11434"  # Default Ollama port

# RAG Configuration
CHUNK_SIZE = 500  # Characters per chunk
CHUNK_OVERLAP = 50  # Overlap between chunks
TOP_K = 5  # Number of chunks to retrieve for answering

# API Configuration
API_TITLE = "AI Study Companion API"
API_VERSION = "0.1.0"
API_DESCRIPTION = "RAG-based AI tutor for exam preparation"

# FastAPI
FASTAPI_HOST = "0.0.0.0"
FASTAPI_PORT = 8000

# CORS
CORS_ORIGINS = ["http://localhost:8501", "*"]  # Streamlit default port + all

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
