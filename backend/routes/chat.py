"""
Chat Routes - Multi-chat management API
"""
import logging
from typing import Optional, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.core.chat_manager import ChatManager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])

# Global chat manager (singleton)
_chat_manager = None

def get_chat_manager() -> ChatManager:
    """Get or create chat manager instance"""
    global _chat_manager
    if _chat_manager is None:
        logger.info("Initializing ChatManager...")
        _chat_manager = ChatManager()
    return _chat_manager


# Request/Response Models

class CreateChatRequest(BaseModel):
    user_id: str = "default"
    first_message: Optional[str] = ""


class CreateChatResponse(BaseModel):
    success: bool
    chat_id: str
    title: str


class AddMessageRequest(BaseModel):
    chat_id: str
    role: str  # "user", "assistant", "system"
    content: str
    sources: Optional[List[dict]] = None


class ChatHistoryResponse(BaseModel):
    success: bool
    chat_id: str
    messages: List[dict]


class ListChatsResponse(BaseModel):
    success: bool
    chats: List[dict]


class UpdateTitleRequest(BaseModel):
    chat_id: str
    title: str


# API Endpoints

@router.post("/create", response_model=CreateChatResponse)
async def create_chat(request: CreateChatRequest):
    """
    Create a new chat with auto-generated title
    
    Title generated from first_message (if provided)
    Otherwise uses default "New Chat"
    """
    try:
        chat_manager = get_chat_manager()
        chat_id = chat_manager.create_chat(
            user_id=request.user_id,
            first_message=request.first_message
        )
        
        # Get chat info to return title
        chat_info = chat_manager.get_chat_info(chat_id)
        
        return CreateChatResponse(
            success=True,
            chat_id=chat_id,
            title=chat_info["title"]
        )
        
    except Exception as e:
        logger.error(f"Failed to create chat: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/message")
async def add_message(request: AddMessageRequest):
    """
    Add a message to an existing chat
    
    Does NOT affect RAG retrieval (history never embedded)
    """
    try:
        chat_manager = get_chat_manager()
        
        # Verify chat exists
        chat_info = chat_manager.get_chat_info(request.chat_id)
        if not chat_info:
            raise HTTPException(status_code=404, detail=f"Chat {request.chat_id} not found")
        
        success = chat_manager.add_message(
            chat_id=request.chat_id,
            role=request.role,
            content=request.content,
            sources=request.sources
        )
        
        if success:
            return {"success": True, "message": "Message added"}
        else:
            raise HTTPException(status_code=500, detail="Failed to add message")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to add message: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history/{chat_id}", response_model=ChatHistoryResponse)
async def get_chat_history(chat_id: str):
    """
    Get all messages for a chat
    
    Returns messages in chronological order
    """
    try:
        chat_manager = get_chat_manager()
        
        # Verify chat exists
        chat_info = chat_manager.get_chat_info(chat_id)
        if not chat_info:
            raise HTTPException(status_code=404, detail=f"Chat {chat_id} not found")
        
        messages = chat_manager.get_chat_history(chat_id)
        
        return ChatHistoryResponse(
            success=True,
            chat_id=chat_id,
            messages=messages
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get chat history: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/list", response_model=ListChatsResponse)
async def list_chats(user_id: str = "default", limit: int = 50):
    """
    List all chats for a user
    
    Sorted by most recently updated
    """
    try:
        chat_manager = get_chat_manager()
        chats = chat_manager.list_chats(user_id=user_id, limit=limit)
        
        return ListChatsResponse(
            success=True,
            chats=chats
        )
        
    except Exception as e:
        logger.error(f"Failed to list chats: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{chat_id}")
async def delete_chat(chat_id: str):
    """
    Delete a chat and all its messages
    
    Permanent deletion - cannot be undone
    """
    try:
        chat_manager = get_chat_manager()
        
        # Verify chat exists
        chat_info = chat_manager.get_chat_info(chat_id)
        if not chat_info:
            raise HTTPException(status_code=404, detail=f"Chat {chat_id} not found")
        
        success = chat_manager.delete_chat(chat_id)
        
        if success:
            return {"success": True, "message": f"Chat {chat_id} deleted"}
        else:
            raise HTTPException(status_code=500, detail="Failed to delete chat")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete chat: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/title")
async def update_title(request: UpdateTitleRequest):
    """
    Manually update chat title (optional)
    
    Normally titles are auto-generated once and never changed
    """
    try:
        chat_manager = get_chat_manager()
        
        # Verify chat exists
        chat_info = chat_manager.get_chat_info(request.chat_id)
        if not chat_info:
            raise HTTPException(status_code=404, detail=f"Chat {request.chat_id} not found")
        
        success = chat_manager.update_title(request.chat_id, request.title)
        
        if success:
            return {"success": True, "message": "Title updated"}
        else:
            raise HTTPException(status_code=500, detail="Failed to update title")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update title: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/info/{chat_id}")
async def get_chat_info(chat_id: str):
    """
    Get metadata for a specific chat
    """
    try:
        chat_manager = get_chat_manager()
        chat_info = chat_manager.get_chat_info(chat_id)
        
        if not chat_info:
            raise HTTPException(status_code=404, detail=f"Chat {chat_id} not found")
        
        return {"success": True, "chat": chat_info}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get chat info: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
