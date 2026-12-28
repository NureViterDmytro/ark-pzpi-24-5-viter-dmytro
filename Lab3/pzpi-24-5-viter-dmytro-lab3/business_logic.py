from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
import models

# Дозволені переходи між станами навчального стенда ESP32 (скінченний автомат)
ALLOWED_TRANSITIONS: Dict[str, List[str]] = {
    "idle": ["pointing", "dispensing", "paused", "error"],
    "pointing": ["idle", "paused", "error"],
    "dispensing": ["idle", "paused", "error"],
    "paused": ["idle", "pointing", "dispensing", "error"],
    "error": ["idle"],
}

# Ключові слова для попереднього розпізнавання команди (імітація LLM-чернетки)
SKILL_KEYWORDS: Dict[str, List[str]] = {
    "point_cell": ["покажи", "покажчик", "комірка", "комірку", "point", "cell", "show"],
    "dispense_item": ["подай", "видай", "предмет", "dispense", "give", "item"],
}


def validate_state_transition(current_state: str, target_state: str) -> Tuple[bool, str]:

    allowed = ALLOWED_TRANSITIONS.get(current_state, [])
    if target_state not in allowed:
        return (
            False,
            f"Недозволений перехід автомата станів: '{current_state}' -> '{target_state}'. "
            f"Дозволені стани: {', '.join(allowed) if allowed else 'немає'}.",
        )
    return True, "Перехід дозволено."


def analyze_text_for_skill(raw_text: str) -> Tuple[Optional[str], float]:
    if not raw_text or not raw_text.strip():
        return None, 0.0

    normalized = raw_text.lower()
    best_code: Optional[str] = None
    best_score = 0.0

    for skill_code, keywords in SKILL_KEYWORDS.items():
        matches = sum(1 for kw in keywords if kw in normalized)
        if matches > 0:
            # Нормалізована оцінка впевненості
            score = min(1.0, round(0.5 + 0.25 * matches, 2))
            if score > best_score:
                best_score = score
                best_code = skill_code

    return best_code, best_score


def calculate_device_metrics(db: Session, device_id: int) -> Dict:
    runs = db.query(models.ExecutionRun).filter(models.ExecutionRun.device_id == device_id).all()
    total = len(runs)
    if total == 0:
        return {
            "device_id": device_id,
            "total_runs": 0,
            "completed_runs": 0,
            "failed_runs": 0,
            "paused_runs": 0,
            "queued_or_running": 0,
            "success_rate_percent": 0.0,
            "failure_rate_percent": 0.0,
            "calculated_at": datetime.now(timezone.utc).isoformat(),
        }

    completed = sum(1 for r in runs if r.status == "completed")
    failed = sum(1 for r in runs if r.status == "failed")
    paused = sum(1 for r in runs if r.status == "paused")
    active = sum(1 for r in runs if r.status in ("queued", "running"))

    return {
        "device_id": device_id,
        "total_runs": total,
        "completed_runs": completed,
        "failed_runs": failed,
        "paused_runs": paused,
        "queued_or_running": active,
        "success_rate_percent": round((completed / total) * 100, 2),
        "failure_rate_percent": round((failed / total) * 100, 2),
        "calculated_at": datetime.now(timezone.utc).isoformat(),
    }