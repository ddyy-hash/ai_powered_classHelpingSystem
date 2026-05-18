"""AGENT - Template management service."""
from typing import Dict, Any
from fastapi import APIRouter
from common.models.response import ResponseModel
from services.agent.template.store import create_template_record, load_templates

router = APIRouter(prefix="/agent/template", tags=["Agent Template"])

@router.get("", response_model=ResponseModel)
async def list_templates():
    return ResponseModel(code=200, message="success", data={"templates": load_templates()})

@router.get("/{template_id}", response_model=ResponseModel)
async def get_template(template_id: str):
    for t in load_templates():
        if t["id"] == template_id:
            return ResponseModel(code=200, message="success", data=t)
    return ResponseModel(code=404, message="Template not found")

@router.post("", response_model=ResponseModel)
async def create_template(data: Dict[str, Any]):
    template = create_template_record(data)
    return ResponseModel(code=201, message="success", data=template)
