"""
Chat API — exposes the LangGraph agent as an HTTP endpoint.

POST /chat/{user_id}
  Body:  { "message": "What should my child eat today?" }
  Reply: { "reply": "Here are some great options for Arjun..." }

This is the single entry point a frontend (mobile app, web app)
would call to have a conversation with the agent.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.database import get_db
from app.db.models import UserDB
from app.agent.agent import run_agent
from app.agent.memory import load_history, save_history, clear_history

router = APIRouter(prefix="/chat", tags=["Chat"])


class ChatRequest(BaseModel):
    message: str

    class Config:
        json_schema_extra = {
            "example": {"message": "What should my child eat for lunch today?"}
        }


class ChatResponse(BaseModel):
    user_id: str
    child_name: str
    message: str
    reply: str
    history_length: int  # how many total turns in the conversation so far


@router.post("/{user_id}", response_model=ChatResponse)
async def chat(
    user_id: str,
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Send a message to the ChoiceLunch agent and get a reply.

    Memory flow on every call:
      1. Load past messages from DB         (load_history)
      2. Pass history + new message to agent
      3. Append new message + reply to history
      4. Save updated history back to DB    (save_history)

    Next call automatically has the full context of all previous turns.
    """
    # 1. Verify user exists
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    # 2. Load this user's past conversation from DB
    history = await load_history(user_id, db)

    # 3. Run agent with full history — it sees the whole conversation
    reply = await run_agent(request.message, db, user_id, history=history)

    # 4. Append this turn (user message + agent reply) to history and save
    updated_history = history + [
        {"role": "user",      "content": request.message},
        {"role": "assistant", "content": reply},
    ]
    await save_history(user_id, updated_history, db)

    return ChatResponse(
        user_id=user_id,
        child_name=user.child_name,
        message=request.message,
        reply=reply,
        history_length=len(updated_history) // 2,  # number of full turns
    )


@router.get("/{user_id}/history", tags=["Chat"])
async def get_conversation_history(user_id: str, db: AsyncSession = Depends(get_db)):
    """
    Return the full conversation history for a user.
    Messages are in chronological order: [{role, content}, ...]
    """
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    messages = await load_history(user_id, db)
    return {"user_id": user_id, "messages": messages, "count": len(messages)}


@router.delete("/{user_id}/history", tags=["Chat"])
async def reset_conversation(user_id: str, db: AsyncSession = Depends(get_db)):
    """
    Clear the conversation history for a user — start fresh.
    Useful when a parent wants to begin a new session.
    """
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    await clear_history(user_id, db)
    return {"message": "Conversation history cleared."}
