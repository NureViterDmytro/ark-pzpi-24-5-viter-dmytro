from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from database import Base


def utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(50), default="student", nullable=False)  # student | teacher | admin
    locale = Column(String(10), default="uk", nullable=False)     # uk | en
    created_at = Column(DateTime, default=utc_now, nullable=False)

    drafts = relationship("DraftCommand", back_populates="user")
    runs = relationship("ExecutionRun", back_populates="user")


class Device(Base):
    __tablename__ = "devices"

    id = Column(Integer, primary_key=True, index=True)
    serial_number = Column(String(100), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    api_token = Column(String(255), unique=True, nullable=False)
    current_state = Column(String(50), default="idle", nullable=False)  # idle | pointing | dispensing | paused | error
    is_online = Column(Boolean, default=False, nullable=False)
    last_seen_at = Column(DateTime, default=utc_now, nullable=False)

    runs = relationship("ExecutionRun", back_populates="device")
    telemetry_events = relationship("TelemetryEvent", back_populates="device")


class Skill(Base):
    __tablename__ = "skills"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(100), unique=True, index=True, nullable=False)
    name_uk = Column(String(255), nullable=False)
    name_en = Column(String(255), nullable=False)
    description_uk = Column(Text, default="", nullable=False)
    description_en = Column(Text, default="", nullable=False)
    target_state = Column(String(50), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    preconditions = relationship("SkillPrecondition", back_populates="skill", cascade="all, delete-orphan")
    drafts = relationship("DraftCommand", back_populates="skill")
    runs = relationship("ExecutionRun", back_populates="skill")


class SkillPrecondition(Base):
    __tablename__ = "skill_preconditions"

    id = Column(Integer, primary_key=True, index=True)
    skill_id = Column(Integer, ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    required_state = Column(String(50), default="idle", nullable=False)
    requires_presence_sensor = Column(Boolean, default=False, nullable=False)
    conflict_skill_code = Column(String(100), nullable=True)
    error_message_uk = Column(String(255), nullable=False)
    error_message_en = Column(String(255), nullable=False)

    skill = relationship("Skill", back_populates="preconditions")


class DraftCommand(Base):
    __tablename__ = "draft_commands"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    skill_id = Column(Integer, ForeignKey("skills.id"), nullable=False)
    source_type = Column(String(50), nullable=False)  # voice | text_llm | qr
    raw_input = Column(Text, default="", nullable=False)
    qr_context = Column(String(255), nullable=True)
    status = Column(String(50), default="pending", nullable=False)  # pending | confirmed | rejected
    created_at = Column(DateTime, default=utc_now, nullable=False)
    confirmed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="drafts")
    skill = relationship("Skill", back_populates="drafts")
    execution_run = relationship("ExecutionRun", back_populates="draft", uselist=False)


class ExecutionRun(Base):
    __tablename__ = "execution_runs"

    id = Column(Integer, primary_key=True, index=True)
    draft_id = Column(Integer, ForeignKey("draft_commands.id"), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    skill_id = Column(Integer, ForeignKey("skills.id"), nullable=False)
    status = Column(String(50), default="queued", nullable=False)  # queued | running | paused | completed | failed
    started_at = Column(DateTime, default=utc_now, nullable=False)
    finished_at = Column(DateTime, nullable=True)
    result_message = Column(Text, default="", nullable=False)

    draft = relationship("DraftCommand", back_populates="execution_run")
    user = relationship("User", back_populates="runs")
    device = relationship("Device", back_populates="runs")
    skill = relationship("Skill", back_populates="runs")
    telemetry_events = relationship("TelemetryEvent", back_populates="run")


class TelemetryEvent(Base):
    __tablename__ = "telemetry_events"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    run_id = Column(Integer, ForeignKey("execution_runs.id"), nullable=True)
    event_type = Column(String(100), nullable=False)  # skill_selected | position_update | completed | error
    payload_json = Column(Text, default="{}", nullable=False)
    recorded_at = Column(DateTime, default=utc_now, nullable=False)

    device = relationship("Device", back_populates="telemetry_events")
    run = relationship("ExecutionRun", back_populates="telemetry_events")