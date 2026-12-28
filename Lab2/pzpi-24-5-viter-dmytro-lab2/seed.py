from database import SessionLocal, engine
import models
from crud import _hash_password

models.Base.metadata.create_all(bind=engine)


def run_seed():
    db = SessionLocal()
    try:
        if not db.query(models.User).filter(models.User.email == "student@nure.ua").first():
            db.add(models.User(
                email="student@nure.ua",
                password_hash=_hash_password("student123"),
                full_name="Вітер Дмитро",
                role="student",
                locale="uk",
            ))

        if not db.query(models.Device).filter(models.Device.serial_number == "ESP32-SYNC-001").first():
            db.add(models.Device(
                serial_number="ESP32-SYNC-001",
                name="Навчальний стенд SyncBot №1",
                api_token="syncbot-demo-token-001",
                current_state="idle",
                is_online=True,
            ))

        if not db.query(models.Skill).filter(models.Skill.code == "point_cell").first():
            s1 = models.Skill(
                code="point_cell",
                name_uk="Покажчик потрібної комірки",
                name_en="Point to target cell",
                description_uk="Наведення покажчика на обрану комірку навчального стенда",
                description_en="Points the indicator to the selected cell on the training stand",
                target_state="pointing",
            )
            s2 = models.Skill(
                code="dispense_item",
                name_uk="Подавання легкого предмета",
                name_en="Dispense lightweight item",
                description_uk="Видача легкого навчального предмета з комірки",
                description_en="Dispenses a lightweight educational item from the cell",
                target_state="dispensing",
            )
            db.add_all([s1, s2])
            db.flush()

            db.add_all([
                models.SkillPrecondition(
                    skill_id=s1.id,
                    required_state="idle",
                    requires_presence_sensor=False,
                    conflict_skill_code="dispense_item",
                    error_message_uk="Стенд має бути у стані очікування (idle)",
                    error_message_en="Device must be in idle state",
                ),
                models.SkillPrecondition(
                    skill_id=s2.id,
                    required_state="idle",
                    requires_presence_sensor=True,
                    conflict_skill_code="point_cell",
                    error_message_uk="Стенд зайнятий або предмет відсутній",
                    error_message_en="Device is busy or item is missing",
                ),
            ])

        db.commit()
        print("Базу даних успішно заповнено тестовими даними.")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()