import hashlib
import secrets
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.orm import Session
import models
import schemas


def _hash_password(password: str) -> str:
    """Просте хешування пароля для прототипу."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def create_user(db: Session, user: schemas.UserCreate) -> models.User:
    db_user = models.User(
        email=user.email,
        password_hash=_hash_password(user.password),
        full_name=user.full_name,
        role=user.role,
        locale=user.locale,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def get_users(db: Session, role: Optional[str] = None, skip: int = 0, limit: int = 50) -> List[models.User]:
    query = db.query(models.User)
    if role:
        query = query.filter(models.User.role == role)
    return query.offset(skip).limit(limit).all()

def create_device(db: Session, device: schemas.DeviceCreate) -> models.Device:
    db_device = models.Device(
        serial_number=device.serial_number,
        name=device.name,
        api_token=secrets.token_hex(16),
        current_state="idle",
        is_online=True,
    )
    db.add(db_device)
    db.commit()
    db.refresh(db_device)
    return db_device


def get_device(db: Session, device_id: int) -> Optional[models.Device]:
    return db.query(models.Device).filter(models.Device.id == device_id).first()


def update_device_state(
    db: Session, device: models.Device, state_data: schemas.DeviceStateUpdate
) -> models.Device:
    device.current_state = state_data.current_state
    device.is_online = state_data.is_online
    device.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(device)
    return device

def get_skills(db: Session, active_only: bool = True) -> List[models.Skill]:
    query = db.query(models.Skill)
    if active_only:
        query = query.filter(models.Skill.is_active == True)
    return query.all()


def create_skill(db: Session, skill: schemas.SkillCreate) -> models.Skill:
    db_skill = models.Skill(**skill.model_dump())
    db.add(db_skill)
    db.commit()
    db.refresh(db_skill)
    return db_skill

def create_draft(db: Session, draft: schemas.DraftCreate) -> models.DraftCommand:
    db_draft = models.DraftCommand(**draft.model_dump())
    db.add(db_draft)
    db.commit()
    db.refresh(db_draft)
    return db_draft


def confirm_draft_and_create_run(
    db: Session, draft: models.DraftCommand, device: models.Device
) -> models.ExecutionRun:
    """Підтверджує чернетку команди та створює запис про запуск на стенді."""
    draft.status = "confirmed"
    draft.confirmed_at = datetime.now(timezone.utc)

    skill = db.query(models.Skill).filter(models.Skill.id == draft.skill_id).first()
    run = models.ExecutionRun(
        draft_id=draft.id,
        user_id=draft.user_id,
        device_id=device.id,
        skill_id=draft.skill_id,
        status="queued",
        result_message=f"Команду '{skill.code}' поставлено в чергу для {device.serial_number}",
    )
    device.current_state = skill.target_state
    device.last_seen_at = datetime.now(timezone.utc)

    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def get_runs(
    db: Session,
    device_id: Optional[int] = None,
    status: Optional[str] = None,
    limit: int = 50,
) -> List[models.ExecutionRun]:
    query = db.query(models.ExecutionRun)
    if device_id:
        query = query.filter(models.ExecutionRun.device_id == device_id)
    if status:
        query = query.filter(models.ExecutionRun.status == status)
    return query.order_by(models.ExecutionRun.started_at.desc()).limit(limit).all()


# --- Telemetry ---
def create_telemetry(db: Session, telemetry: schemas.TelemetryCreate) -> models.TelemetryEvent:
    event = models.TelemetryEvent(**telemetry.model_dump())
    db.add(event)
    db.commit()
    db.refresh(event)
    return event