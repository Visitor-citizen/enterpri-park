from typing import Annotated
from uuid import uuid4

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import User, current_user, emit, get_db, require_roles
from .models import Config, Log, Notice, Project, Task, now

DB = Annotated[Session, Depends(get_db)]
Actor = Annotated[User, Depends(current_user)]
Applicant = Annotated[User, Depends(require_roles("user"))]
Member = Annotated[User, Depends(require_roles("user", "consultant"))]
Admin = Annotated[User, Depends(require_roles("admin"))]
Editor = Annotated[User, Depends(require_roles("admin", "content"))]
Auditor = Annotated[User, Depends(require_roles("admin", "auditor"))]
Staff = Annotated[User, Depends(require_roles("admin", "auditor", "content"))]


def require(condition, message, code=400):
    if not condition:
        raise HTTPException(code, message)


def find(db, model, id, *, lock=False, **conditions):
    query = select(model).filter_by(id=id, **conditions)
    if lock:
        query = query.with_for_update()
    record = db.scalar(query)
    require(record is not None, "记录不存在或无权访问", 404)
    return record


def rows(db, model, **conditions):
    return db.scalars(select(model).filter_by(**conditions).order_by(model.id.desc())).all()


def dump(record, exclude=()):
    return {
        c.name: getattr(record, c.name)
        for c in record.__table__.columns
        if c.name not in exclude and c.name not in ("data", "key")
    }


def add(db, model, **values):
    row = model(**values)
    db.add(row)
    db.flush()
    return row


def audit(db, actor, action, resource, details=None):
    trace = uuid4().hex
    db.add(
        Log(
            traceId=trace,
            actorId=actor.id,
            actorName=actor.name,
            action=action,
            resource=resource,
            source=actor.role,
            afterValue=details,
        )
    )
    emit(
        db,
        "enterprise.activity",
        {"trace": trace, "actorId": actor.id, "action": action, "resource": resource},
    )


def notify(db, uid, title, content, link, project_id=None, task=False):
    db.add(Notice(userId=uid, title=title, content=content, type="系统公告", link=link))
    if task:
        db.add(Task(userId=uid, title=title, projectId=project_id, link=link, type="业务跟进"))


def config(db, key, default):
    row = db.get(Config, key)
    return row.value if row else default


def public_project(db, id, *, open_only=False):
    project = find(db, Project, id, manageStatus="已上架")
    if open_only:
        require(project.deadline > now() and project.businessStatus == "可申报", "申报已截止", 409)
    return project
