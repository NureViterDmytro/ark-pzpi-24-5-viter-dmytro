from typing import List, Optional
from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import crud
import models
import schemas
import admin
import business_logic
from database import engine, get_db

models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="SyncBot Web API",
    description="Серверна частина програмно-апаратної системи керування навчальним робототехнічним стендом SyncBot",
    version="1.0.0",
)
app.include_router(admin.router)


@app.post("/api/v1/logic/suggest-skill", tags=["Business Logic"])
def suggest_skill(text: str = Query(..., description="Текстовий або голосовий запит користувача")):
    code, confidence = business_logic.analyze_text_for_skill(text)
    if not code:
        return {"suggested_skill": None, "confidence": 0.0, "message": "Навичку не розпізнано"}
    return {"suggested_skill": code, "confidence": confidence}


@app.get("/api/v1/logic/devices/{device_id}/metrics", tags=["Business Logic"])
def device_metrics(device_id: int, db: Session = Depends(get_db)):
    device = crud.get_device(db, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Пристрій не знайдено")
    return business_logic.calculate_device_metrics(db, device_id)


@app.post("/api/v1/logic/validate-transition", tags=["Business Logic"])
def check_transition(current_state: str, target_state: str):
    is_valid, message = business_logic.validate_state_transition(current_state, target_state)
    return {"is_valid": is_valid, "message": message}


@app.get("/", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "SyncBot API"}


@app.post("/api/v1/users/", response_model=schemas.UserOut, status_code=status.HTTP_201_CREATED, tags=["Users"])
def register_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    try:
        return crud.create_user(db, user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Користувач з таким email вже існує")


@app.get("/api/v1/users/", response_model=List[schemas.UserOut], tags=["Users"])
def list_users(
    role: Optional[str] = Query(default=None),
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    return crud.get_users(db, role=role, skip=skip, limit=limit)


@app.post("/api/v1/devices/", response_model=schemas.DeviceOut, status_code=status.HTTP_201_CREATED, tags=["Devices"])
def register_device(device: schemas.DeviceCreate, db: Session = Depends(get_db)):
    try:
        return crud.create_device(db, device)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Пристрій з таким серійним номером вже зареєстровано")


@app.get("/api/v1/devices/{device_id}", response_model=schemas.DeviceOut, tags=["Devices"])
def read_device(device_id: int, db: Session = Depends(get_db)):
    device = crud.get_device(db, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Пристрій не знайдено")
    return device


@app.patch("/api/v1/devices/{device_id}/state", response_model=schemas.DeviceOut, tags=["Devices"])
def change_device_state(
    device_id: int,
    state_data: schemas.DeviceStateUpdate,
    db: Session = Depends(get_db),
):
    device = crud.get_device(db, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Пристрій не знайдено")
    return crud.update_device_state(db, device, state_data)


@app.get("/api/v1/skills/", response_model=List[schemas.SkillOut], tags=["Skills"])
def list_skills(active_only: bool = True, db: Session = Depends(get_db)):
    return crud.get_skills(db, active_only=active_only)


@app.post("/api/v1/skills/", response_model=schemas.SkillOut, status_code=status.HTTP_201_CREATED, tags=["Skills"])
def add_skill(skill: schemas.SkillCreate, db: Session = Depends(get_db)):
    try:
        return crud.create_skill(db, skill)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Навичка з таким кодом вже існує")


@app.post("/api/v1/drafts/", response_model=schemas.DraftOut, status_code=status.HTTP_201_CREATED, tags=["Drafts"])
def create_draft_command(draft: schemas.DraftCreate, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == draft.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Користувача не знайдено")
    skill = db.query(models.Skill).filter(models.Skill.id == draft.skill_id).first()
    if not skill:
        raise HTTPException(status_code=404, detail="Навичку не знайдено")
    return crud.create_draft(db, draft)


@app.post("/api/v1/drafts/{draft_id}/confirm", response_model=schemas.ExecutionRunOut, tags=["Drafts"])
def confirm_draft(
    draft_id: int,
    payload: schemas.DraftConfirmRequest,
    db: Session = Depends(get_db),
):
    draft = db.query(models.DraftCommand).filter(models.DraftCommand.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Чернетку команди не знайдено")
    if draft.status != "pending":
        raise HTTPException(status_code=409, detail=f"Чернетка вже має статус '{draft.status}'")

    device = crud.get_device(db, payload.device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Пристрій не знайдено")

    preconditions = (
        db.query(models.SkillPrecondition)
        .filter(models.SkillPrecondition.skill_id == draft.skill_id)
        .all()
    )
    for pre in preconditions:
        if device.current_state != pre.required_state:
            raise HTTPException(
                status_code=409,
                detail=f"Порушено передумову: {pre.error_message_uk} (поточний стан: {device.current_state})",
            )

    return crud.confirm_draft_and_create_run(db, draft, device)


@app.get("/api/v1/runs/", response_model=List[schemas.ExecutionRunOut], tags=["Runs"])
def list_runs(
    device_id: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = 50,
    db: Session = Depends(get_db),
):
    return crud.get_runs(db, device_id=device_id, status=status_filter, limit=limit)


@app.post("/api/v1/telemetry/", response_model=schemas.TelemetryOut, status_code=status.HTTP_201_CREATED, tags=["Telemetry"])
def receive_telemetry(telemetry: schemas.TelemetryCreate, db: Session = Depends(get_db)):
    device = crud.get_device(db, telemetry.device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Пристрій не знайдено")
    return crud.create_telemetry(db, telemetry)