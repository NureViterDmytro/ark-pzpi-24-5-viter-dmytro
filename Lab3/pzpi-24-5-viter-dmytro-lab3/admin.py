import os
import shutil
from datetime import datetime, timezone
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

import models
from database import get_db

router = APIRouter(prefix="/api/v1/admin", tags=["Admin"])

DB_PATH = "syncbot.db"
BACKUP_DIR = "backups"


class RoleUpdate(BaseModel):
    role: str  # student | teacher | admin


class ExportPayload(BaseModel):
    skills: List[Dict[str, Any]]


@router.get("/stats")
def get_system_stats(db: Session = Depends(get_db)):
    return {
        "users_total": db.query(models.User).count(),
        "devices_total": db.query(models.Device).count(),
        "devices_online": db.query(models.Device).filter(models.Device.is_online == True).count(),
        "skills_total": db.query(models.Skill).count(),
        "drafts_pending": db.query(models.DraftCommand).filter(models.DraftCommand.status == "pending").count(),
        "runs_total": db.query(models.ExecutionRun).count(),
        "telemetry_events_total": db.query(models.TelemetryEvent).count(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.patch("/users/{user_id}/role")
def update_user_role(user_id: int, body: RoleUpdate, db: Session = Depends(get_db)):
    if body.role not in ("student", "teacher", "admin"):
        raise HTTPException(status_code=400, detail="Неприпустима роль. Дозволено: student, teacher, admin")
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Користувача не знайдено")
    user.role = body.role
    db.commit()
    db.refresh(user)
    return {"id": user.id, "email": user.email, "role": user.role}


@router.post("/backup", status_code=status.HTTP_201_CREATED)
def create_database_backup():
    if not os.path.exists(DB_PATH):
        raise HTTPException(status_code=404, detail="Файл бази даних не знайдено")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_file = os.path.join(BACKUP_DIR, f"syncbot_backup_{stamp}.db")
    try:
        shutil.copy2(DB_PATH, backup_file)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Помилка резервного копіювання: {exc}")
    return {
        "message": "Резервну копію успішно створено",
        "backup_file": backup_file,
        "size_bytes": os.path.getsize(backup_file),
    }


@router.get("/export/skills")
def export_skills(db: Session = Depends(get_db)):
    skills = db.query(models.Skill).all()
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "count": len(skills),
        "skills": [
            {
                "code": s.code,
                "name_uk": s.name_uk,
                "name_en": s.name_en,
                "description_uk": s.description_uk,
                "description_en": s.description_en,
                "target_state": s.target_state,
                "is_active": s.is_active,
            }
            for s in skills
        ],
    }


@router.post("/import/skills")
def import_skills(payload: ExportPayload, db: Session = Depends(get_db)):
    created, updated = 0, 0
    for item in payload.skills:
        code = item.get("code")
        if not code:
            continue
        existing = db.query(models.Skill).filter(models.Skill.code == code).first()
        if existing:
            existing.name_uk = item.get("name_uk", existing.name_uk)
            existing.name_en = item.get("name_en", existing.name_en)
            existing.target_state = item.get("target_state", existing.target_state)
            existing.is_active = item.get("is_active", existing.is_active)
            updated += 1
        else:
            db.add(models.Skill(
                code=code,
                name_uk=item.get("name_uk", code),
                name_en=item.get("name_en", code),
                description_uk=item.get("description_uk", ""),
                description_en=item.get("description_en", ""),
                target_state=item.get("target_state", "idle"),
                is_active=item.get("is_active", True),
            ))
            created += 1
    db.commit()
    return {"created": created, "updated": updated}