"""Load the source archive's sample records using database-assigned references."""

import json
import os
import re
from datetime import timedelta
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy.orm import Session

from ..core import Outbox, ensure_user
from . import models as m


def sample_pdf(title, lines):
    text = "BT /F1 14 Tf 72 740 Td (" + title + ") Tj "
    for line in lines:
        text += "0 -24 Td /F1 10 Tf (" + line.replace("(", r"\(").replace(")", r"\)") + ") Tj "
    stream = (text + "ET").encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{i} 0 obj\n".encode() + obj + b"\nendobj\n")
    start = len(output)
    output.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF".encode())
    return bytes(output)


def seed(db: Session):
    if db.get(m.Config, "seed.enterprise.v1"):
        return
    fixture = json.loads(Path(__file__).with_name("demo.json").read_text(encoding="utf-8"))
    refs = {}
    password = os.environ["DEMO_PASSWORD"]
    for account in fixture["accountRows"] + [
        dict(username="content", name="内容运营", role="content", verified=True),
        dict(username="auditor", name="审计员", role="auditor", verified=True),
    ]:
        fields = dict(account)
        status = fields.pop("status", "active")
        username, name, role = (fields.pop(k) for k in ("username", "name", "role"))
        old = db.query(m.User).filter_by(username=username).first()
        if old:
            raise ValueError(f"演示账号名 {username} 已存在，不能将样例数据关联到现有账号")
        user = ensure_user(db, username, password, name, role, **fields)
        user.status = status
        refs["@u:" + username] = user.id

    def resolve(value):
        if isinstance(value, dict) and "days" in value:
            return (m.now() + timedelta(days=value["days"])).replace(
                hour=value["h"], minute=0, second=0, microsecond=0
            )
        if isinstance(value, dict):
            return {k: resolve(v) for k, v in value.items()}
        if isinstance(value, list):
            return [resolve(v) for v in value]
        if isinstance(value, str):
            if value in refs:
                return refs[value]
            return re.sub(r"@[pcg]:\d+", lambda token: str(refs[token[0]]), value)
        return value

    for key, idkey in (("profileRows", "userId"), ("consultantRows", "accountId")):
        for raw in fixture[key]:
            fields = resolve(raw)
            user = db.get(m.User, fields.pop(idkey))
            user.profile = {**(user.profile or {}), **fields}

    for key, model, prefix in [
        ("projectRows", m.Project, "p"),
        ("consultationRows", m.Consultation, "c"),
        ("conversationRows", m.Conversation, "g"),
        ("relations", m.Plan, None),
        ("achievementRows", m.Achievement, None),
        ("draftRows", m.Draft, None),
        ("chatRows", m.ChatMessage, None),
        ("taskRows", m.Task, None),
        ("notificationRows", m.Notice, None),
        ("policyRows", m.Policy, None),
        ("knowledgeRows", m.Knowledge, None),
        ("configRows", m.Config, None),
        ("logRows", m.Log, None),
    ]:
        for index, raw in enumerate(fixture[key], 1):
            record = model(**resolve(raw))
            if model is m.Plan:
                record.planned = True
            db.add(record)
            if prefix:
                db.flush()
                refs[f"@{prefix}:{index}"] = record.id

    for group in resolve(fixture["workspaceRows"]):
        for msg in group["rows"]:
            db.add(m.WorkspaceMessage(consultationId=group["id"], **msg))
    for fields in resolve(fixture["agentRows"]):
        messages = fields.pop("messages")
        session = m.AgentSession(**fields)
        db.add(session)
        db.flush()
        for msg in messages:
            msg["citations"] = msg.get("citations") or []
            db.add(m.AgentMessage(sessionId=session.id, **msg))
    for fields in resolve(fixture["attachmentRows"]):
        data = sample_pdf(fields.pop("title"), fields.pop("lines"))
        db.add(
            m.Attachment(
                **fields,
                key="demo/" + fields["name"],
                size=len(data),
                data=data,
                contentType="application/pdf",
            )
        )
    for event_id, topic, payload in resolve(fixture["eventRows"]):
        db.add(
            Outbox(id=uuid5(NAMESPACE_URL, "enterprise:" + event_id).hex, topic=topic, payload=payload)
        )
    db.add(m.Plan(userId=refs["@u:user"], projectId=refs["@p:10"], feedback="ignored"))
    for draft in db.query(m.Draft).filter_by(locked=True):
        plan = db.query(m.Plan).filter_by(projectId=draft.projectId, userId=draft.userId).one()
        plan.status = "已提交"
    db.add(m.Config(key="seed.enterprise.v1", value=True))
    db.flush()
