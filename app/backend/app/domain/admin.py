import os
import re

import pika
from redis.exceptions import RedisError
from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from .. import core
from ..core import Activity, Outbox, hash_password
from . import ai
from .common import (
    Admin,
    Auditor,
    DB,
    Editor,
    Staff,
    User,
    add,
    audit,
    config,
    dump,
    find,
    notify,
    require,
    rows,
)
from .collaboration import as_utc
from .models import (
    AgentMessage,
    Attachment,
    Plan,
    Config,
    Consultation,
    Knowledge,
    Log,
    Policy,
    Project,
    now,
)
from .projects import WEIGHTS, score

router = APIRouter(prefix="/admin")


@router.get("/dashboard")
def dashboard(db: DB, who: Auditor):
    def count(table, **where):
        return db.scalar(select(func.count()).select_from(table).filter_by(**where))

    paid = db.scalar(
        select(func.coalesce(func.sum(Consultation.budget), 0)).filter_by(paymentStatus="已支付")
    )
    return {
        "metrics": {
            "申报用户": count(User, role="user"),
            "咨询师": count(User, role="consultant"),
            "已上架项目": count(Project, manageStatus="已上架"),
            "待核验项目": count(Project, manageStatus="待核验"),
            "咨询订单": count(Consultation),
            "已演示支付（元）": paid,
            "智能助手答复": count(AgentMessage, role="assistant"),
            "业务事件": count(Outbox),
        },
        "distribution": dict(
            db.execute(select(Project.type, func.count()).group_by(Project.type)).all()
        ),
        "funnel": {
            "已收藏项目": count(Plan, collected=True),
            "已加入计划": count(Plan, planned=True),
            "发起咨询": count(Consultation),
            "完成协作": count(Consultation, status="已完成"),
        },
        "trend": config(db, "dashboardTrend", []),
        "pending": [dump(r) for r in rows(db, Project, manageStatus="待核验")],
        "reviews": [
            {"name": u.name, "role": u.role}
            for u in rows(db, User, status="active")
            if u.role in ("user", "consultant") and not (u.profile or {}).get("verified")
        ],
        "knowledge": [r.title for r in rows(db, Knowledge, status="待审核")],
        "logs": logs(db, who)[:8],
    }


@router.get("/models")
def model_list(db: DB, who: Admin):
    index = ai.request("/models")
    models = [
        {"id": row["id"], "name": row.get("display_name") or row["id"]}
        for row in index.get("data", [])
        if isinstance(row.get("id"), str)
    ]
    return {
        "models": models,
        "default": os.getenv("AI_MODEL")
        or index.get("default_model_id")
        or (models[0]["id"] if models else None),
    }


@router.get("/health")
def service_health(db: DB, who: Auditor):
    # Passive inspection never creates queues. Counters distinguish broker reachability
    # from the last confirmed delivery to the application consumer.
    checks = {
        "API": "正常",
        "数据库": db.get_bind().dialect.name,
        "附件数": db.scalar(select(func.count()).select_from(Attachment)),
        "待发布事件": db.scalar(
            select(func.count()).select_from(Outbox).where(Outbox.published_at.is_(None))
        ),
        "已消费事件": db.scalar(select(func.count()).select_from(Activity)),
    }
    try:
        checks["Redis"] = "可连接" if core.cache().ping() else "未响应"
    except (RedisError, OSError, RuntimeError):
        checks["Redis"] = "无法连接或未配置"
    connection = None
    try:
        params = pika.URLParameters(core.setting("RABBITMQ_URL"))
        params.connection_attempts, params.socket_timeout, params.stack_timeout = 1, 2, 4
        connection = pika.BlockingConnection(params)
        from ..worker import QUEUE

        queue = connection.channel().queue_declare(queue=QUEUE, passive=True)
        checks["RabbitMQ"] = f"可连接，{queue.method.message_count} 条待消费消息"
    except (pika.exceptions.AMQPError, OSError, RuntimeError, ValueError):
        checks["RabbitMQ"] = "无法连接、未配置或队列待初始化"
    finally:
        if connection and connection.is_open:
            connection.close()
    return checks


@router.get("/accounts")
def accounts(db: DB, who: Admin):
    data = []
    for u in rows(db, User):
        profile = u.profile or {}
        phone, email = profile.get("phone", ""), profile.get("email", "")
        data.append(
            {
                "id": u.id,
                "name": u.name,
                "username": u.username,
                "role": u.role,
                "status": u.status,
                "organization": profile.get("organization", ""),
                "verified": profile.get("verified", False),
                "phone": phone[:3] + "****" + phone[-4:]
                if re.fullmatch(r"1\d{10}", phone or "")
                else "已脱敏",
                "email": email[:2] + "***@" + email.split("@")[-1]
                if email and "@" in email
                else "已脱敏",
            }
        )
    return data


class AccountChange(BaseModel):
    approved: bool = False
    status: Literal["active", "disabled", "pending", "locked"] = "active"
    role: Literal["admin", "content", "auditor"] = "auditor"
    password: str = Field("", max_length=128)
    note: str = Field("", max_length=1000)


@router.post("/accounts/{id}/{action}")
def account_change(
    id: int,
    action: Literal["verify", "status", "role", "password"],
    body: AccountChange,
    db: DB,
    who: Admin,
):
    target = find(db, User, id, lock=True)
    require(target.id != who.id and target.username != "admin", "不能修改本人或主管理员")
    if action == "verify":
        target.profile = {**(target.profile or {}), "verified": body.approved, "reviewNote": body.note}
        notify(
            db,
            id,
            "账号审核结果",
            "通过" if body.approved else body.note or "未通过",
            "/auth/role-redirect",
        )
    elif action == "status":
        target.status = body.status
    elif action == "role":
        target.role = body.role
    else:
        require(len(body.password) >= 8, "密码至少 8 位")
        target.password_hash = hash_password(body.password)
    audit(db, who, "账号" + action, f"user:{id}")
    return {"ok": True}


class ProjectForm(BaseModel):
    code: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=4, max_length=255)
    type: Literal["招投标", "技术攻关", "其他项目"]
    industry: str = Field(min_length=1, max_length=120)
    agency: str = Field(min_length=1, max_length=255)
    budget: str = Field(min_length=1, max_length=120)
    deadline: datetime
    source: str = Field(min_length=1, max_length=500, pattern=r"^https?://")
    summary: str = Field(min_length=4, max_length=8000)
    requirements: str = Field(min_length=2, max_length=8000)
    qualifications: str = Field(min_length=2, max_length=8000)


@router.get("/projects")
def project_list(db: DB, who: Admin):
    return [dump(p) for p in rows(db, Project)]


@router.post("/projects")
def import_project(body: ProjectForm, db: DB, who: Admin):
    require(not db.scalar(select(Project.id).filter_by(code=body.code)), "项目编号重复", 409)
    row = add(db, Project, **{**body.model_dump(), "deadline": as_utc(body.deadline)})
    audit(db, who, "导入待核验项目", f"project:{row.id}")
    return dump(row)


class Review(BaseModel):
    note: str = Field("", max_length=2000)


@router.post("/projects/{id}/{action}")
def update_project(
    id: int,
    action: Literal["publish", "reject", "unpublish", "archive"],
    body: Review,
    db: DB,
    who: Admin,
):
    row = find(db, Project, id, lock=True)
    if action in ("publish", "reject"):
        require(row.manageStatus in ("待核验", "已下架"), "当前状态不能重新核验", 409)
        require(len(body.note.strip()) >= 2, "请填写核验说明")
    if action == "unpublish":
        require(row.manageStatus == "已上架", "仅已上架项目可下架", 409)
    row.manageStatus = {
        "publish": "已上架",
        "reject": "已下架",
        "unpublish": "已下架",
        "archive": "已归档",
    }[action]
    row.reviewNote = body.note
    audit(db, who, action, f"project:{id}")
    return dump(row)


class PolicyForm(BaseModel):
    title: str = Field(min_length=4, max_length=255)
    category: str = Field(min_length=2, max_length=80)
    summary: str = Field(min_length=4, max_length=5000)
    content: str = Field(min_length=4, max_length=25000)
    aiInterpretation: str | None = Field(None, max_length=10000)


@router.get("/policies")
def policy_list(db: DB, who: Editor):
    return [dump(r) for r in rows(db, Policy) if r.status != "已删除"]


@router.post("/policies")
def policy_add(body: PolicyForm, db: DB, who: Editor):
    row = add(db, Policy, **body.model_dump())
    audit(db, who, "创建政策", f"policy:{row.id}")
    return dump(row)


@router.put("/policies/{id}")
def edit_policy(id: int, body: PolicyForm, db: DB, who: Editor):
    row = find(db, Policy, id, lock=True)
    for k, v in body.model_dump().items():
        setattr(row, k, v)
    audit(db, who, "更新政策", f"policy:{id}")
    return dump(row)


@router.post("/policies/{id}/{action}")
def policy_action(
    id: int, action: Literal["publish", "unpublish", "delete", "interpret"], db: DB, who: Editor
):
    row = find(db, Policy, id, lock=True)
    require(row.status != "已删除", "政策已删除", 409)
    if action == "interpret":
        proposal = ai.complete(
            "给编辑拟写 150 字以内的政策解读草稿，说明适用对象、申报条件和材料要求。", row.content
        )
        audit(db, who, "生成待审核政策解读", f"policy:{id}")
        return {"proposal": proposal}
    else:
        previous = row.status
        row.status = {"publish": "已发布", "unpublish": "已下架", "delete": "已删除"}[action]
        if action == "publish" and previous != "已发布":
            row.publishedAt = now()
            for user in rows(db, User, role="user", status="active"):
                notify(db, user.id, "政策发布", row.title, "/portal/policies")
    audit(db, who, action, f"policy:{id}")
    return dump(row)


@router.get("/knowledge")
def knowledge(db: DB, who: Staff):
    return [dump(r) for r in rows(db, Knowledge)]


@router.post("/knowledge/{id}/{action}")
def review_knowledge(id: int, action: Literal["accept", "reject"], db: DB, who: Editor):
    row = find(db, Knowledge, id, lock=True)
    row.status = "已入库" if action == "accept" else "已驳回"
    notify(db, row.createdBy, "知识审核结果", row.title + " · " + row.status, "/consultant/agent")
    audit(db, who, "知识审核", f"knowledge:{id}")
    return dump(row)


class RuleForm(BaseModel):
    profileWeight: int = Field(ge=0, le=100)
    achievementWeight: int = Field(ge=0, le=100)
    behaviorWeight: int = Field(ge=0, le=100)
    typeWeight: int = Field(ge=0, le=100)
    threshold: int = Field(ge=0, le=100)


@router.post("/rules/preview")
def preview(body: RuleForm, db: DB, who: Admin):
    rules = body.model_dump()
    require(sum(rules[k] for k in WEIGHTS if k != "threshold") == 100, "四项权重合计须为 100")
    return [
        {"name": name, "score": score(100, domain, evidence, preferred, feedback, rules)}
        for name, domain, evidence, preferred, feedback in [
            ("领域与成果双匹配", 2, 2, True, "interested"),
            ("仅成果可引用", 0, 1, False, "none"),
            ("用户已忽略", 1, 0, False, "ignored"),
        ]
    ]


@router.get("/configs/{key}")
def configs(
    key: Literal["recommendRules", "agentConfig", "systemConfig", "monitorRules"], db: DB, who: Staff
):
    return config(db, key, WEIGHTS if key == "recommendRules" else [] if key == "monitorRules" else {})


class ConfigBody(BaseModel):
    value: dict | list


@router.put("/configs/{key}")
def configure(
    key: Literal["recommendRules", "agentConfig", "systemConfig", "monitorRules"],
    body: ConfigBody,
    db: DB,
    who: Admin,
):
    v = body.value
    require(isinstance(v, list if key == "monitorRules" else dict), "配置格式无效")
    if key == "recommendRules":
        try:
            rule = RuleForm(**v)
        except ValueError:
            require(False, "请输入完整的权重与阈值，范围 0–100")
        preview(rule, db, who)
        v = {**v, **rule.model_dump()}
    if key == "agentConfig":
        require(
            isinstance(v.get("temperature", 0.3), (int, float)) and 0 <= v.get("temperature", 0.3) <= 2,
            "采样温度须在 0 至 2 之间",
        )
        if "modes" in v:
            require(
                isinstance(v["modes"], list)
                and v["modes"]
                and all(m in ("快速", "咨询师", "实战") for m in v["modes"]),
                "请选择至少一种有效的问答模式",
            )
        require(isinstance(v.get("attachmentParsing", True), bool), "附件解析开关须为布尔值")
    if key == "systemConfig":
        require(
            isinstance(v.get("attachmentMaxMb", 20), int) and 0 < v.get("attachmentMaxMb", 20) <= 20,
            "附件上限为 1–20 MB",
        )
        require(
            isinstance(v.get("allowedTypes", []), list)
            and all(isinstance(t, str) for t in v.get("allowedTypes", [])),
            "允许格式须为字符串列表",
        )
    if key == "monitorRules":
        require(
            all(
                isinstance(r, dict)
                and isinstance(r.get("name"), str)
                and isinstance(r.get("enabled"), bool)
                for r in v
            ),
            "每项监测规则需含名称和启用状态",
        )
    db.merge(Config(key=key, value=v))
    audit(db, who, "更新平台配置", "config:" + key)
    return {"ok": True}


@router.get("/monitor")
def monitor(db: DB, who: Auditor):
    issues = []
    visited = set()
    rules = {r["name"]: r["enabled"] for r in config(db, "monitorRules", [])}
    for p in rows(db, Project):
        checks = [
            ("来源可达性", not p.source.startswith(("https://", "http://")), "来源地址格式异常"),
            (
                "必填字段完整性",
                not all((p.summary, p.agency, p.requirements, p.qualifications)),
                "必填字段缺失",
            ),
            ("重复项目识别", p.title in visited, "项目名称重复"),
            ("敏感词扫描", any(w in p.summary for w in ("私下交易", "代开发票")), "摘要包含受限用语"),
        ]
        for rule, failure, reason in checks:
            if rules.get(rule, True) and failure:
                issues.append({"title": p.title, "reason": reason, "id": p.id})
        if p.manageStatus == "待核验":
            issues.append({"title": p.title, "reason": "待人工核验来源", "id": p.id})
        if p.manageStatus == "已下架":
            issues.append({"title": p.title, "reason": p.reviewNote or "下架项目待复核", "id": p.id})
        if p.businessStatus == "可申报" and p.deadline < now():
            issues.append({"title": p.title, "reason": "已超过截止时间，需核对来源状态", "id": p.id})
        visited.add(p.title)
    return {"issues": issues, "scanned": db.scalar(select(func.count()).select_from(Project))}


@router.post("/monitor")
def scan(db: DB, who: Auditor):
    report = monitor(db, who)
    audit(db, who, "执行数据质量扫描", "projects", {"issues": len(report["issues"])})
    return report


@router.get("/logs")
def logs(db: DB, who: Staff):
    return [dump(r) for r in db.scalars(select(Log).order_by(Log.id.desc()).limit(300))]


@router.post("/logs/export")
def export_logs(body: dict[str, bool], db: DB, who: Auditor):
    require(body.get("confirmed"), "请先确认导出审计日志")
    result = [dump(r) for r in db.scalars(select(Log).order_by(Log.id.desc()).limit(1000))]
    audit(db, who, "导出审计日志", "logs", {"count": len(result)})
    return {"owner": who.name, "createdAt": now(), "logs": result}
