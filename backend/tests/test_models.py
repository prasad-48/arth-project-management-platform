from datetime import UTC
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.models import Project, ProjectMember, Task, TaskPriority, TaskStatus, User


@pytest.fixture()
def db_session(tmp_path: Path) -> Session:
    """Create a fresh SQLite database via Alembic for constraint and model tests."""
    db_file = tmp_path / "test_phase2.db"
    db_url = f"sqlite:///{db_file}"

    alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = testing_session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_alembic_upgrade_and_downgrade(tmp_path: Path) -> None:
    """Initial Alembic migration creates all expected tables and downgrades cleanly."""
    db_file = tmp_path / "migration_check.db"
    db_url = f"sqlite:///{db_file}"

    alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    assert {"users", "projects", "project_members", "tasks", "alembic_version"}.issubset(tables)

    project_columns = {col["name"] for col in inspect(engine).get_columns("projects")}
    assert "status" not in project_columns
    engine.dispose()

    command.downgrade(alembic_cfg, "base")
    engine = create_engine(db_url)
    tables_after = set(inspect(engine).get_table_names())
    assert "users" not in tables_after
    assert "tasks" not in tables_after
    engine.dispose()


def test_models_defaults_and_utc_timestamps(db_session: Session) -> None:
    """Models populate defaults and timezone-aware UTC timestamps."""
    user = User(name="Alice", email="alice@example.com", password_hash="hashed")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    assert user.created_at.tzinfo is not None
    assert user.created_at.utcoffset() == UTC.utcoffset(None)

    project = Project(name="ARTH", description="Platform", owner_id=user.id)
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    member = ProjectMember(project_id=project.id, user_id=user.id)
    db_session.add(member)
    db_session.commit()
    db_session.refresh(member)

    assert member.joined_at.tzinfo is not None

    task = Task(
        project_id=project.id,
        creator_id=user.id,
        title="Setup DB",
        description="Configure PostgreSQL",
    )
    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)

    assert task.status == TaskStatus.TODO.value
    assert task.priority == TaskPriority.MEDIUM.value
    assert task.due_date is None


def test_unique_email_and_membership_constraints(db_session: Session) -> None:
    """Duplicate user email and duplicate project membership are rejected."""
    u1 = User(name="Bob", email="bob@example.com", password_hash="h1")
    db_session.add(u1)
    db_session.commit()

    u_dup = User(name="Bob2", email="bob@example.com", password_hash="h2")
    db_session.add(u_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    project = Project(name="Demo", owner_id=u1.id)
    db_session.add(project)
    db_session.commit()

    m1 = ProjectMember(project_id=project.id, user_id=u1.id)
    db_session.add(m1)
    db_session.commit()

    m_dup = ProjectMember(project_id=project.id, user_id=u1.id)
    db_session.add(m_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_task_status_and_priority_check_constraints(db_session: Session) -> None:
    """Invalid task status or priority violates DB check constraints."""
    user = User(name="Carol", email="carol@example.com", password_hash="h")
    db_session.add(user)
    db_session.commit()

    project = Project(name="Checks", owner_id=user.id)
    db_session.add(project)
    db_session.commit()

    bad_status = Task(
        project_id=project.id,
        creator_id=user.id,
        title="Bad status",
        status="Done",
    )
    db_session.add(bad_status)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    bad_priority = Task(
        project_id=project.id,
        creator_id=user.id,
        title="Bad priority",
        priority="Urgent",
    )
    db_session.add(bad_priority)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
