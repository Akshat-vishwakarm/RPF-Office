"""System operational policy settings endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, get_current_user_context, require_permissions
from app.core.database import get_db
from app.middleware.rate_limit import client_ip_from_request
from app.models.system import SystemSetting
from app.schemas.system import SystemSettingOut, SystemSettingUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/settings", tags=["System Settings"])


@router.get("", response_model=List[SystemSettingOut])
def list_system_settings(
    _: CurrentUserContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> List[SystemSettingOut]:
    rows = db.scalars(select(SystemSetting).order_by(SystemSetting.key.asc())).all()
    return [
        SystemSettingOut(
            key=r.key,
            value_json=r.value_json,
            description=r.description,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


@router.put("/{key}", response_model=SystemSettingOut)
def update_system_setting(
    key: str,
    payload: SystemSettingUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("settings:manage")),
    db: Session = Depends(get_db),
) -> SystemSettingOut:
    setting = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
    if not setting:
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found")

    setting.value_json = payload.value_json
    if payload.description is not None:
        setting.description = payload.description
    setting.updated_by = ctx.id

    record_audit_log(
        db,
        action="settings.updated",
        entity_type="system_setting",
        entity_id=key,
        user_id=ctx.id,
        metadata={"key": key, "value": payload.value_json},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(setting)
    return SystemSettingOut(
        key=setting.key,
        value_json=setting.value_json,
        description=setting.description,
        updated_at=setting.updated_at,
    )
