import io
import zipfile
from xml.etree import ElementTree

from fastapi import APIRouter
from pydantic import BaseModel, Field
from typing import Literal

from . import ai
from .common import DB, Member, User, add, audit, config, dump, find, require, rows
from .collaboration import consultant_list
from .models import (
    Achievement,
    AgentMessage,
    AgentSession,
    Attachment,
    Conversation,
    Knowledge,
    Policy,
    Project,
)

router = APIRouter()


class SessionForm(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    mode: Literal["快速", "咨询师", "实战"] = "快速"


@router.get("/agent")
def sessions(db: DB, who: Member):
    return [dump(s) for s in rows(db, AgentSession, userId=who.id)]


@router.post("/agent")
def new_session(body: SessionForm, db: DB, who: Member):
    require(
        body.mode in config(db, "agentConfig", {}).get("modes", ["快速", "咨询师", "实战"]),
        "管理员未启用此问答模式",
    )
    return dump(add(db, AgentSession, userId=who.id, **body.model_dump()))


@router.get("/agent/{id}")
def history(id: int, db: DB, who: Member):
    find(db, AgentSession, id, userId=who.id)
    return [dump(r) for r in reversed(rows(db, AgentMessage, sessionId=id))]


class Question(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
    fileIds: list[int] = Field(default_factory=list, max_length=3)


def extract_text(file):
    try:
        if file.name.lower().endswith(".pdf"):
            from pypdf import PdfReader

            return "\n".join(
                (p.extract_text() or "")[:3000] for p in PdfReader(io.BytesIO(file.data)).pages[:15]
            )[:12000]
        if file.name.lower().endswith(".docx"):
            with zipfile.ZipFile(io.BytesIO(file.data)) as archive:
                info = archive.getinfo("word/document.xml")
                if info.file_size <= 2_000_000:
                    raw = archive.read(info)
                    if b"<!DOCTYPE" not in raw.upper():
                        return "".join(ElementTree.fromstring(raw).itertext())[:12000]
    except Exception:
        # Binary files can be encrypted or malformed; still retain the attachment citation.
        pass
    return "附件未提取到正文，请结合原件人工核对。"


@router.post("/agent/{id}/ask")
def ask(id: int, body: Question, db: DB, who: Member):
    session = find(db, AgentSession, id, userId=who.id, lock=True)
    docs = []
    for model, title, conditions, fields in [
        (Policy, "政策库", {"status": "已发布"}, ("content",)),
        (Knowledge, "知识库", {"status": "已入库"}, ("content",)),
        (Project, "项目库", {"manageStatus": "已上架"}, ("requirements", "qualifications")),
        (Achievement, "本人成果库", {"userId": who.id, "status": "active"}, ("description",)),
    ]:
        for row in rows(db, model, **conditions):
            docs.append(
                {
                    "title": row.title,
                    "source": title,
                    "id": row.id,
                    "text": "\n".join(getattr(row, k) for k in fields)[:1800],
                }
            )
    grams = {body.content[i : i + 2] for i in range(len(body.content) - 1)}

    def relevance(doc):
        return sum((2 if g in doc["title"] else 0) + (g in doc["text"]) for g in grams)

    selected = sorted((d for d in docs if relevance(d)), key=relevance, reverse=True)[:6]
    settings = config(db, "agentConfig", {})
    for fid in body.fileIds:
        file = find(db, Attachment, fid, ownerId=who.id)
        content = (
            extract_text(file) if settings.get("attachmentParsing", True) else "管理员已关闭附件解析"
        )
        selected.append({"id": file.id, "title": file.name, "source": "本人附件", "text": content})
    reply = ai.complete(
        "作为校企服务平台申报顾问，根据提供的材料解答问题，引用资料标题。",
        {
            "mode": session.mode,
            "history": [
                {"role": r.role, "content": r.content[:3000]}
                for r in reversed(rows(db, AgentMessage, sessionId=id)[:6])
            ],
            "question": body.content,
            "sources": selected,
        },
        temperature=settings.get("temperature", 0.3),
    )
    add(db, AgentMessage, sessionId=id, role="user", content=body.content, citations=[])
    result = add(
        db,
        AgentMessage,
        sessionId=id,
        role="assistant",
        content=reply,
        citations=[{key: d[key] for key in ("title", "source", "id")} for d in selected],
    )
    audit(db, who, "智能问答", f"agent:{id}")
    return dump(result)


@router.post("/agent/{id}/feedback/{message}/{value}")
def feedback(id: int, message: int, value: Literal["up", "down", "favorite"], db: DB, who: Member):
    find(db, AgentSession, id, userId=who.id)
    find(db, AgentMessage, message, sessionId=id, role="assistant").feedback = value
    return {"ok": True}


@router.post("/agent/{id}/handoff")
def handoff(id: int, db: DB, who: Member):
    session = find(db, AgentSession, id, userId=who.id)
    expert = next(
        (u for u in consultant_list(db) if u.id != who.id and u.profile.get("online", True)), None
    )
    require(expert is not None, "暂时没有在线顾问", 409)
    row = add(
        db,
        Conversation,
        createdBy=who.id,
        type="single",
        title=expert.name + " · 项目咨询",
        memberIds=[who.id, expert.id],
        announcement="",
        source="来自智能问答：" + session.title,
    )
    audit(db, who, "转人工咨询", f"conversation:{row.id}")
    return dump(row)


class Contribution(BaseModel):
    title: str = Field(min_length=4, max_length=255)
    content: str = Field(min_length=10, max_length=15000)
    source: str = Field(min_length=2, max_length=255)


@router.post("/knowledge")
def contribute(body: Contribution, db: DB, who: Member):
    require(
        who.role == "consultant" and (who.profile or {}).get("verified"), "仅认证顾问可贡献知识", 403
    )
    row = add(db, Knowledge, createdBy=who.id, **body.model_dump())
    audit(db, who, "提交知识审核", f"knowledge:{row.id}")
    return dump(row)
