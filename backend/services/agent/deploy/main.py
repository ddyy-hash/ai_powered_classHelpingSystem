from fastapi import APIRouter
from pydantic import BaseModel, Field
from common.models.response import ResponseModel
from services.agent.deploy.state import deploy_agent_state, get_agent_status

router = APIRouter(prefix="/agent/deploy", tags=["Agent Deploy"])


class DeployRequest(BaseModel):
    agent_id: str = Field(..., description="Agent ID")
    config: dict = Field(default_factory=dict, description="Deploy config")


@router.post("", response_model=ResponseModel)
async def deploy_agent(payload: DeployRequest):
    result = deploy_agent_state(payload.agent_id, payload.config)
    return ResponseModel(code=200, message="部署成功", data=result)


@router.get("/{agent_id}/status", response_model=ResponseModel)
async def get_deploy_status(agent_id: str):
    return ResponseModel(code=200, message="success", data=get_agent_status(agent_id))
