from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

class UserCreate(BaseModel):
    email: str = Field(..., examples=["student@nure.ua"])
    password: str = Field(..., min_length=6)
    full_name: str
    role: str = Field(default="student", pattern="^(student|teacher|admin)$")
    locale: str = Field(default="uk", pattern="^(uk|en)$")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: str
    locale: str
    created_at: datetime

class DeviceCreate(BaseModel):
    serial_number: str = Field(..., examples=["ESP32-SYNC-001"])
    name: str = Field(..., examples=["Лабораторний стенд №1"])


class DeviceStateUpdate(BaseModel):
    current_state: str = Field(..., pattern="^(idle|pointing|dispensing|paused|error)$")
    is_online: bool = True


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    serial_number: str
    name: str
    api_token: str
    current_state: str
    is_online: bool
    last_seen_at: datetime

class SkillCreate(BaseModel):
    code: str
    name_uk: str
    name_en: str
    description_uk: str = ""
    description_en: str = ""
    target_state: str


class SkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name_uk: str
    name_en: str
    description_uk: str
    description_en: str
    target_state: str
    is_active: bool
    created_at: datetime

class DraftCreate(BaseModel):
    user_id: int
    skill_id: int
    source_type: str = Field(..., pattern="^(voice|text_llm|qr)$")
    raw_input: str = ""
    qr_context: Optional[str] = None


class DraftConfirmRequest(BaseModel):
    device_id: int


class DraftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    skill_id: int
    source_type: str
    raw_input: str
    qr_context: Optional[str]
    status: str
    created_at: datetime
    confirmed_at: Optional[datetime]

class ExecutionRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    draft_id: Optional[int]
    user_id: int
    device_id: int
    skill_id: int
    status: str
    started_at: datetime
    finished_at: Optional[datetime]
    result_message: str

class TelemetryCreate(BaseModel):
    device_id: int
    run_id: Optional[int] = None
    event_type: str
    payload_json: str = "{}"


class TelemetryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    device_id: int
    run_id: Optional[int]
    event_type: str
    payload_json: str
    recorded_at: datetime