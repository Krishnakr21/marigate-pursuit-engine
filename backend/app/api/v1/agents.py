from fastapi import APIRouter, Depends

from app.agents.registry import agent_registry
from app.core.security import get_current_user
from app.integrations.llm.provider import llm_status

router = APIRouter(prefix="/agents", tags=["Agent Registry"], dependencies=[Depends(get_current_user)])


@router.get("")
async def list_registered_agents():
    return agent_registry.list_agents()


@router.get("/mode")
async def get_ai_mode():
    """Whether a language model is connected, so the UI can say how text was produced."""
    return llm_status()
