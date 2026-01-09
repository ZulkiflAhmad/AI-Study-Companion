"""
PDF Upload Route
Handles file uploads and processing
"""
import logging
import shutil
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException
from backend import config

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/upload", tags=["upload"])

# Global RAG pipeline (lazy initialized on first use)
_rag_pipeline = None

def get_rag_pipeline():
    """Get or create RAG pipeline instance"""
    global _rag_pipeline
    if _rag_pipeline is None:
        logger.info("Initializing RAG pipeline...")
        try:
            from backend.core.rag_pipeline import RAGPipeline
            _rag_pipeline = RAGPipeline()
            logger.info("RAG pipeline initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize RAG pipeline: {str(e)}", exc_info=True)
            raise
    return _rag_pipeline


@router.post("/pdf")
async def upload_pdf(file: UploadFile = File(...)):
    """
    Upload and process a PDF file
    
    Args:
        file: PDF file to upload
        
    Returns:
        Processing status
    """
    try:
        # Validate file type
        if not file.filename.endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are allowed")
        
        # Save uploaded file
        file_path = config.UPLOADS_DIR / file.filename
        with open(file_path, 'wb') as f:
            shutil.copyfileobj(file.file, f)
        
        logger.info(f"Uploaded file: {file.filename}")
        
        # Process PDF through RAG pipeline
        pdf_name = file.filename.replace('.pdf', '')
        rag_pipeline = get_rag_pipeline()
        result = rag_pipeline.process_pdf(str(file_path), pdf_name=pdf_name)
        
        if result["success"]:
            return {
                "success": True,
                "message": result["message"],
                "pdf_name": result.get("pdf_name", pdf_name),
                "chunks_created": result.get("chunks_count", 0)
            }
        else:
            raise HTTPException(status_code=500, detail=result.get("error", "Processing failed"))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/demo")
async def load_demo():
    """
    Load demo content for testing without uploading PDFs
    
    Returns:
        Loading status
    """
    try:
        logger.info("Loading demo content...")
        rag_pipeline = get_rag_pipeline()
        logger.info("Got RAG pipeline, calling load_demo_content...")
        result = rag_pipeline.load_demo_content()
        logger.info(f"Demo content result: {result}")
        
        if result["success"]:
            return {
                "success": True,
                "message": result["message"],
                "chunks_created": result.get("chunks_count", 0)
            }
        else:
            logger.error(f"Demo loading failed: {result.get('error')}")
            raise HTTPException(status_code=500, detail=result.get("error", "Loading failed"))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Demo load failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
