import base64
import binascii
import mimetypes
from datetime import datetime, timezone
from pathlib import PurePath
from typing import Literal
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select

from .common import (
    Actor,
    Applicant,
    DB,
    Member,
    User,
    add,
    audit,
    config,
    dump,
    find,
    notify,
    public_project,
    require,
    rows,
)
from .models import Attachment, ChatMessage, Consultation, Conversation, Project, WorkspaceMessage, now

router = APIRouter()


def as_utc(dt):
    return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt


def consultant_list(db):
    return [
        u
        for u in rows(db, User, role="consultant", status="active")
        if (u.profile or {}).get("verified")
    ]


@router.get("/consultants")
def consultants(db: DB, who: Applicant):
    fields = (
        "headline",
        "specialties",
        "bio",
        "servicePackage",
        "price",
        "responseHours",
        "rating",
        "serviceCount",
        "online",
    )
    return [
        {"id": u.id, "name": u.name, **{key: u.profile.get(key) for key in fields}}
        for u in consultant_list(db)
    ]


class OrderForm(BaseModel):
    projectId: int
    consultantId: int | None = None
    title: str = Field(min_length=4, max_length=255)
    description: str = Field(min_length=10, max_length=10000)
    budget: int = Field(ge=100, le=1000000)
    expectedAt: datetime


@router.post("/consultations")
def create(body: OrderForm, db: DB, who: Applicant):
    public_project(db, body.projectId)
    if body.consultantId:
        require(any(u.id == body.consultantId for u in consultant_list(db)), "所选顾问不可接单")
    require(as_utc(body.expectedAt) > now(), "期望交付时间须晚于当前时间")
    values = body.model_dump()
    values["expectedAt"] = as_utc(body.expectedAt)
    order = add(db, Consultation, userId=who.id, requirementNo="ZX" + uuid4().hex[:18], **values)
    audit(db, who, "发布咨询需求", f"consultation:{order.id}")
    return dump(order)


@router.get("/consultations")
def orders(db: DB, who: Member):
    criteria = Consultation.userId == who.id
    if who.role == "consultant":
        criteria = Consultation.consultantId == who.id
        if (who.profile or {}).get("verified"):
            criteria = or_(
                criteria, and_(Consultation.consultantId.is_(None), Consultation.status == "待接单")
            )
    results = db.execute(
        select(Consultation, Project.title)
        .join(Project)
        .where(criteria)
        .order_by(Consultation.updatedAt.desc())
    ).all()
    return [{**dump(r), "projectTitle": title} for r, title in results]


def participant(db, id, who):
    row = find(db, Consultation, id)
    require(who.id in (row.userId, row.consultantId), "仅咨询参与者可以访问", 403)
    return row


@router.get("/consultations/{id}")
def workspace(id: int, db: DB, who: Member):
    row = participant(db, id, who)
    person = db.get(User, row.userId)
    shared = (person.profile or {}).get("consultantAuthorized", True)
    profile = (
        {k: person.profile.get(k) for k in ("title", "domains", "skills", "qualifications", "bio")}
        if shared and person.profile
        else {}
    )
    return {
        "order": dump(row),
        "project": dump(db.get(Project, row.projectId)),
        "profile": profile,
        "messages": [dump(m) for m in reversed(rows(db, WorkspaceMessage, consultationId=id))],
        "files": [dump(m) for m in rows(db, Attachment, consultationId=id)],
    }


class OrderChange(BaseModel):
    progress: int = Field(0, ge=0, le=100)
    content: str = Field("", max_length=5000)
    rating: int = Field(5, ge=1, le=5)


def check_message(text):
    require(text.strip(), "消息不能为空")
    require(not any(w in text for w in ("代开发票", "绕过平台", "私下交易")), "消息含受限交易用语")


@router.post("/consultations/{id}/{action}")
def transition(
    id: int,
    action: Literal["pay", "cancel", "accept", "progress", "deliver", "complete", "message"],
    body: OrderChange,
    db: DB,
    who: Member,
):
    row = find(db, Consultation, id, lock=True)
    if action == "message":
        require(who.id in (row.userId, row.consultantId), "无权在该空间发言", 403)
        check_message(body.content)
        add(
            db,
            WorkspaceMessage,
            consultationId=id,
            senderId=who.id,
            senderName=who.name,
            content=body.content,
        )
        receiver = row.consultantId if who.id == row.userId else row.userId
        if receiver:
            target = "user" if receiver == row.userId else "consultant"
            notify(
                db,
                receiver,
                who.name + " 回复了项目协作",
                body.content[:120],
                f"/{target}/workspace/{id}",
                row.projectId,
                True,
            )
    else:
        required = {
            "pay": "待支付",
            "cancel": "待支付",
            "accept": "待接单",
            "progress": "进行中",
            "deliver": "进行中",
            "complete": "待验收",
        }
        if action in ("pay", "cancel", "complete"):
            require(who.role == "user" and row.userId == who.id, "仅需求方可以操作", 403)
        else:
            require(
                who.role == "consultant" and (who.profile or {}).get("verified"),
                "需要已认证的咨询师",
                403,
            )
            require(
                row.consultantId == who.id or (action == "accept" and row.consultantId is None),
                "订单未分配给您",
                403,
            )
        require(row.status == required[action], "订单状态已变更，请刷新", 409)
        if action == "pay":
            row.paymentStatus, row.status = "已支付", "待接单"
            for user in consultant_list(db):
                if row.consultantId in (None, user.id):
                    notify(
                        db,
                        user.id,
                        "有新的已演示支付需求",
                        row.title,
                        "/consultant/console",
                        row.projectId,
                        True,
                    )
        elif action == "cancel":
            row.status = "已取消"
        elif action == "accept":
            row.consultantId, row.status, row.progress = who.id, "进行中", 10
            add(
                db,
                WorkspaceMessage,
                consultationId=id,
                senderId=who.id,
                senderName=who.name,
                kind="system",
                content="已承接本次咨询。",
            )
            notify(
                db, row.userId, "咨询师已接单", row.title, f"/user/workspace/{id}", row.projectId, True
            )
        elif action == "progress":
            row.progress = body.progress
        elif action == "deliver":
            require(
                row.progress == 100 and len(body.content.strip()) >= 6,
                "请先更新进度至 100%，并填写至少 6 字交付说明",
            )
            require(
                db.scalar(select(Attachment.id).filter_by(consultationId=id, ownerId=who.id).limit(1)),
                "请先上传交付附件",
            )
            row.status, row.deliverable = "待验收", body.content
            add(
                db,
                WorkspaceMessage,
                consultationId=id,
                senderId=who.id,
                senderName=who.name,
                kind="file",
                content=body.content,
            )
            notify(
                db,
                row.userId,
                "咨询成果待验收",
                row.title,
                f"/user/workspace/{id}",
                row.projectId,
                True,
            )
        else:
            require(len(body.content.strip()) >= 2, "请填写验收评价")
            row.status, row.rating, row.review = "已完成", body.rating, body.content
            expert = find(db, User, row.consultantId, lock=True)
            profile = dict(expert.profile or {})
            count = profile.get("serviceCount", 0)
            profile.update(
                serviceCount=count + 1,
                rating=round((profile.get("rating", 50) * count + body.rating * 10) / (count + 1)),
            )
            expert.profile = profile
            notify(db, expert.id, "订单已验收", body.content, "/consultant/home")
    audit(db, who, action, f"consultation:{id}", {"status": row.status})
    return dump(row)


@router.get("/members")
def members(db: DB, who: Member):
    return [
        {"id": u.id, "name": u.name, "role": u.role}
        for u in rows(db, User, status="active")
        if u.role in ("user", "consultant") and u.id != who.id
    ]


class GroupForm(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    memberIds: list[int] = Field(min_length=1, max_length=100)
    announcement: str = Field("", max_length=2000)


@router.get("/chats")
def conversations(db: DB, who: Member):
    return [dump(row) for row in rows(db, Conversation) if who.id in row.memberIds]


@router.post("/chats")
def group(body: GroupForm, db: DB, who: Member):
    available = {u["id"] for u in members(db, who)}
    selected = set(body.memberIds) - {who.id}
    require(selected and selected <= available, "请选择有效成员")
    row = add(
        db,
        Conversation,
        title=body.title,
        type="group",
        createdBy=who.id,
        memberIds=sorted(selected | {who.id}),
        announcement=body.announcement,
        source="成员创建",
    )
    audit(db, who, "创建群聊", f"conversation:{row.id}")
    return dump(row)


def chat_access(db, id, who):
    chat = find(db, Conversation, id)
    require(who.id in chat.memberIds, "仅群组成员可以访问", 403)
    return chat


@router.get("/chats/{id}")
def chat_messages(id: int, db: DB, who: Member):
    chat_access(db, id, who)
    return [
        {**dump(r), "content": "该消息已撤回" if r.recalled else r.content}
        for r in reversed(rows(db, ChatMessage, conversationId=id))
    ]


class TextForm(BaseModel):
    content: str = Field(min_length=1, max_length=5000)


@router.post("/chats/{id}")
def send(id: int, body: TextForm, db: DB, who: Member):
    chat_access(db, id, who)
    check_message(body.content)
    row = add(
        db, ChatMessage, conversationId=id, senderId=who.id, senderName=who.name, content=body.content
    )
    audit(db, who, "发送聊天消息", f"conversation:{id}")
    return dump(row)


@router.post("/chats/{id}/recall/{message}")
def recall(id: int, message: int, db: DB, who: Member):
    chat_access(db, id, who)
    msg = find(db, ChatMessage, message, conversationId=id, senderId=who.id, lock=True)
    require((now() - msg.createdAt).total_seconds() <= 120, "消息发送已超过两分钟")
    msg.recalled = True
    return {"ok": True}


class FileForm(BaseModel):
    name: str = Field(min_length=1, max_length=240)
    base64: str = Field(min_length=1, max_length=27962028)
    projectId: int | None = None
    consultationId: int | None = None


@router.post("/files")
def upload(body: FileForm, db: DB, who: Member):
    filename = body.name
    require(
        filename == PurePath(filename).name and not any(c in filename for c in "\\\r\n\0"), "无效文件名"
    )
    settings = config(db, "systemConfig", {})
    ext = filename.rsplit(".", 1)[-1].lower().replace("jpeg", "jpg")
    allowed = {t.lower() for t in settings.get("allowedTypes", ["pdf", "doc", "docx", "jpg", "png"])}
    require(ext in allowed & {"pdf", "doc", "docx", "jpg", "png"}, "不支持该附件格式", 415)
    try:
        data = base64.b64decode(body.base64, validate=True)
    except (ValueError, binascii.Error):
        require(False, "附件编码无效")
    require(
        0 < len(data) <= min(20, settings.get("attachmentMaxMb", 20)) * 1024**2,
        "附件为空或超过大小限制",
        413,
    )
    project_id = body.projectId
    if body.consultationId:
        order = participant(db, body.consultationId, who)
        require(project_id in (None, order.projectId), "附件项目与咨询项目不一致")
        project_id = order.projectId
    elif project_id is not None:
        public_project(db, project_id)
    row = add(
        db,
        Attachment,
        ownerId=who.id,
        name=filename,
        data=data,
        size=len(data),
        key=uuid4().hex,
        contentType=mimetypes.guess_type(filename)[0] or "application/octet-stream",
        projectId=project_id,
        consultationId=body.consultationId,
    )
    audit(db, who, "上传附件", f"file:{row.id}")
    return dump(row)


@router.get("/files")
def files(db: DB, who: Member):
    return [dump(r) for r in rows(db, Attachment, ownerId=who.id)]


@router.get("/files/{id}")
def download(id: int, db: DB, who: Actor):
    file = find(db, Attachment, id)
    if who.id != file.ownerId and who.role not in ("admin", "auditor"):
        require(file.consultationId is not None, "无权下载附件", 403)
        participant(db, file.consultationId, who)
    return Response(
        content=file.data,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(file.name, safe=""),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/files/{id}")
def remove(id: int, db: DB, who: Member):
    file = find(db, Attachment, id, ownerId=who.id)
    db.delete(file)
    audit(db, who, "删除附件", f"file:{id}")
    return {"ok": True}
