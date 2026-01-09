"""
Query Route
Handles question answering
"""
import logging
from typing import Any, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend import config

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/query", tags=["query"])

# Global RAG pipeline (lazy initialized on first use)
_rag_pipeline = None

def get_rag_pipeline():
    """Get or create RAG pipeline instance"""
    global _rag_pipeline
    if _rag_pipeline is None:
        logger.info("Initializing RAG pipeline for query...")
        try:
            from backend.core.rag_pipeline import RAGPipeline
            _rag_pipeline = RAGPipeline()
            logger.info("RAG pipeline initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize RAG pipeline: {str(e)}", exc_info=True)
            raise
    return _rag_pipeline


class QuestionRequest(BaseModel):
    question: str
    top_k: int = config.TOP_K


@router.post("/ask")
async def ask_question(request: QuestionRequest):
    """
    Answer a question based on uploaded PDFs
    
    Args:
        request: Question request with 'question' field
        
    Returns:
        Answer with sources
    """
    try:
        if not request.question.strip():
            raise HTTPException(status_code=400, detail="Question cannot be empty")
        
        print(f"[DEBUG] Processing question: {request.question}")
        logger.info(f"Processing question: {request.question}")
        
        rag_pipeline = get_rag_pipeline()
        print(f"[DEBUG] Got RAG pipeline, calling answer_question...")
        logger.info("Got RAG pipeline, processing question...")
        
        result = rag_pipeline.answer_question(
            question=request.question,
            top_k=request.top_k
        )
        
        print(f"[DEBUG] Result: success={result.get('success')}, has_answer={bool(result.get('answer'))}")
        logger.info(f"Question answer result success: {result.get('success')}")
        logger.debug(f"Raw result: {result}")
        
        if result.get("success", False):
            logger.info(f"Returning successful response with {len(result.get('sources', []))} sources")
            return {
                "success": True,
                "question": result.get("question", request.question),
                "answer": result.get("answer", ""),
                "sources": result.get("sources", [])
            }
        else:
            error_msg = result.get("error", "Failed to answer question")
            print(f"[DEBUG] Error: {error_msg}")
            logger.error(f"Question answering failed: {error_msg}")
            raise HTTPException(status_code=500, detail=error_msg)
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"[DEBUG] Exception: {type(e).__name__}: {str(e)}")
        logger.error(f"Query processing failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to answer question")


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        rag_pipeline = get_rag_pipeline()
        return {
            "status": "healthy",
            "vectors_count": rag_pipeline.vector_store.index.ntotal
        }
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}", exc_info=True)
        return {
            "status": "error",
            "error": str(e)
        }


class MCQRequest(BaseModel):
    num_questions: int = 5
    difficulty: Optional[str] = "medium"


@router.post("/generate-mcqs")
async def generate_mcqs(request: MCQRequest):
    """Generate MCQs from uploaded study material"""
    try:
        logger.info(f"Generating {request.num_questions} MCQs...")
        rag_pipeline = get_rag_pipeline()
        
        # Check if material is uploaded
        if rag_pipeline.vector_store.index.ntotal == 0:
            raise HTTPException(status_code=400, detail="No study material uploaded. Please upload PDF first.")
        
        result = rag_pipeline.generate_mcqs(num_questions=request.num_questions, difficulty=request.difficulty)
        
        if result["success"]:
            logger.info(f"Generated {len(result.get('mcqs', []))} MCQs successfully")
            return result
        else:
            error_msg = result.get("message", "Failed to generate MCQs")
            logger.error(f"MCQ generation failed: {error_msg}")
            raise HTTPException(status_code=500, detail=error_msg)
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"MCQ generation failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")
