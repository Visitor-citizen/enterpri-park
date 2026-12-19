import base64
import io
import math
import re
import zipfile
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from . import ai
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
from .models import (
    Achievement,
    AgentMessage,
    Consultation,
    Attachment,
    Draft,
    Notice,
    Plan,
    Policy,
    Project,
    Task,
    now,
)

router = APIRouter()
WEIGHTS = dict(profileWeight=40, achievementWeight=30, behaviorWeight=20, typeWeight=10, threshold=50)


def keywords(text):
    return {x.lower() for x in re.split(r"[\s,，、;；/|与和及]+", text) if 2 <= len(x) <= 16}


def score(completeness, domains, evidence, preferred, feedback, weights):
    behavior = {"interested": 8, "assisted": 8, "ignored": -6}.get(feedback, 0)
    value = (
        48
        + (completeness / 20 + min(24, domains * 6)) * weights["profileWeight"] / 40
        + min(16, evidence * 4) * weights["achievementWeight"] / 30
        + behavior * weights["behaviorWeight"] / 20
        + (4 if preferred else 0) * weights["typeWeight"] / 10
    )
    return max(50, min(98, math.floor(value + 0.5)))


@router.get("/portal")
def portal(db: DB):
    projects = [dump(p) for p in rows(db, Project, manageStatus="已上架")]
    ratings = db.scalar(select(func.avg(Consultation.rating)).where(Consultation.rating.is_not(None)))
    return {
        "count": sum(p["deadline"] > now() and p["businessStatus"] == "可申报" for p in projects),
        "satisfaction": round(float(ratings) * 20, 1) if ratings is not None else None,
        "replies": db.scalar(
            select(func.count()).select_from(AgentMessage).filter_by(role="assistant")
        ),
        "projects": projects,
        "policies": [dump(p) for p in rows(db, Policy, status="已发布")],
        "online": sum(
            (u.profile or {}).get("verified", False) and (u.profile or {}).get("online", True)
            for u in rows(db, User, role="consultant", status="active")
        ),
    }


@router.get("/projects")
def projects(db: DB, who: Applicant, recommended: bool = False, ignored: bool = False):
    profile = who.profile or {}
    if recommended and not profile.get("recommendationAuthorized", True):
        return []
    plans = {p.projectId: p for p in rows(db, Plan, userId=who.id)}
    evidence = rows(db, Achievement, userId=who.id, status="active") if recommended else []
    rules = config(db, "recommendRules", WEIGHTS)
    matches = keywords(
        " ".join(profile.get(k, "") for k in ("domains", "skills", "projectPreferences"))
    )
    result = []
    for project in db.scalars(
        select(Project).filter_by(manageStatus="已上架").order_by(Project.deadline)
    ):
        plan = plans.get(project.id)
        row = dump(project)
        if project.deadline <= now():
            row["businessStatus"] = "已截止"
        row["plan"] = dump(plan) if plan else {}
        if recommended:
            text = " ".join(
                [project.title, project.summary, project.requirements, project.industry, project.type]
            ).lower()
            domains = [key for key in sorted(matches) if key in text]
            proofs = [
                a.title
                for a in evidence
                if any(k in text for k in keywords(a.title + " " + a.description))
            ]
            feedback = plan.feedback if plan else "none"
            row["score"] = score(
                profile.get("completeness", 0),
                len(domains),
                len(proofs),
                project.type in profile.get("projectPreferences", ""),
                feedback,
                rules,
            )
            row["reasons"] = [
                f"画像完整度 {profile.get('completeness', 0)}%",
                *domains[:3],
                *proofs[:2],
            ]
            if row["score"] < rules["threshold"] or (feedback == "ignored" and not ignored):
                continue
        result.append(row)
    return sorted(result, key=lambda r: -r["score"]) if recommended else result


def my_plan(db, who, project):
    db.scalar(select(User.id).where(User.id == who.id).with_for_update())
    plan = db.scalar(select(Plan).filter_by(userId=who.id, projectId=project.id))
    return plan or add(db, Plan, userId=who.id, projectId=project.id)


@router.post("/projects/{id}/{action}")
def change_plan(
    id: int,
    action: Literal["plan", "collect", "uncollect", "interested", "ignored", "none"],
    db: DB,
    who: Applicant,
):
    project = public_project(db, id, open_only=action == "plan")
    plan = my_plan(db, who, project)
    if action == "plan":
        plan.planned = True
    elif action in ("collect", "uncollect"):
        plan.collected = action == "collect"
    else:
        plan.feedback = action
    audit(db, who, action, f"project:{id}")
    return dump(plan)


class ProfileForm(BaseModel):
    title: str = Field("", max_length=120)
    domains: str = Field("", max_length=500)
    skills: str = Field("", max_length=500)
    qualifications: str = Field("", max_length=500)
    projectPreferences: str = Field("", max_length=200)
    bio: str = Field("", max_length=5000)
    consultantAuthorized: bool = True
    recommendationAuthorized: bool = True
    headline: str = Field("", max_length=255)
    specialties: str = Field("", max_length=500)
    servicePackage: str = Field("", max_length=255)
    price: int = Field(0, ge=0, le=1000000)
    responseHours: int = Field(4, gt=0, le=168)
    online: bool = True
    bankRealName: str = Field("", max_length=80)


@router.put("/profile")
def update_profile(body: ProfileForm, db: DB, who: Member):
    fields = body.model_dump(exclude_unset=True)
    profile = {**(who.profile or {}), **fields}
    if who.role == "user":
        profile["completeness"] = min(
            100,
            34
            + 11
            * sum(
                len(profile.get(k, "").strip()) > 1
                for k in ("title", "domains", "skills", "qualifications", "projectPreferences", "bio")
            ),
        )
    who.profile = profile
    audit(db, who, "更新个人资料", f"user:{who.id}")
    return profile


@router.get("/achievements")
def achievements(db: DB, who: Applicant):
    return [dump(a) for a in rows(db, Achievement, userId=who.id, status="active")]


class EvidenceForm(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    type: Literal["论文", "案例", "知识产权", "软著", "荣誉", "历史项目"]
    year: int = Field(ge=1950, le=2100)
    description: str = Field(min_length=4, max_length=10000)


@router.post("/achievements")
def create_evidence(body: EvidenceForm, db: DB, who: Applicant):
    db.scalar(select(User.id).where(User.id == who.id).with_for_update())
    require(
        not db.scalar(
            select(Achievement.id).filter_by(userId=who.id, title=body.title, status="active")
        ),
        "同名成果已存在",
        409,
    )
    row = add(db, Achievement, userId=who.id, **body.model_dump())
    audit(db, who, "登记成果", f"achievement:{row.id}")
    return dump(row)


@router.post("/achievements/{id}/{action}")
def evidence_action(id: int, action: Literal["archive", "reference"], db: DB, who: Applicant):
    row = find(db, Achievement, id, userId=who.id, status="active", lock=True)
    if action == "archive":
        row.status = "archived"
    else:
        row.referenceCount += 1
    audit(db, who, action, f"achievement:{id}")
    return dump(row)


@router.get("/inbox")
def inbox(db: DB, who: Actor):
    return {
        "tasks": [dump(r) for r in rows(db, Task, userId=who.id)],
        "notices": [dump(r) for r in rows(db, Notice, userId=who.id)],
    }


@router.post("/inbox/{kind}/{id}")
def mark(kind: Literal["tasks", "notices"], id: int, db: DB, who: Actor):
    if kind == "tasks":
        find(db, Task, id, userId=who.id).status = "completed"
    elif id:
        find(db, Notice, id, userId=who.id).isRead = True
    else:
        for item in rows(db, Notice, userId=who.id, isRead=False):
            item.isRead = True
    return {"ok": True}


@router.get("/assist/{project_id}")
def workspace(project_id: int, db: DB, who: Applicant):
    draft = db.scalar(select(Draft).filter_by(projectId=project_id, userId=who.id))
    project = find(db, Project, project_id) if draft else public_project(db, project_id)
    return {
        "draft": dump(draft) if draft else None,
        "project": dump(project),
        "evidence": achievements(db, who),
        "files": [dump(r) for r in rows(db, Attachment, projectId=project.id, ownerId=who.id)],
    }


@router.post("/assist/{project_id}")
def start_assist(project_id: int, db: DB, who: Applicant):
    project = public_project(db, project_id, open_only=True)
    plan = my_plan(db, who, project)
    plan.planned, plan.feedback = True, "assisted"
    draft = db.scalar(select(Draft).filter_by(userId=who.id, projectId=project_id))
    if not draft:
        draft = add(
            db,
            Draft,
            userId=who.id,
            projectId=project_id,
            title=project.title + "申报材料",
            content="一、项目理解\n\n二、技术方案\n\n三、团队与成果\n\n四、考核指标\n\n五、附件清单\n"
            + project.requirements,
        )
        audit(db, who, "新建申报草稿", f"draft:{draft.id}")
    return dump(draft)


class DraftChange(BaseModel):
    version: int = Field(ge=1)
    content: str = Field("", max_length=60000)
    prompt: str = Field("", max_length=4000)
    confirmed: bool = False


@router.post("/drafts/{id}/{action}")
def draft_action(
    id: int,
    action: Literal["save", "generate", "polish", "review", "submit", "export"],
    body: DraftChange,
    db: DB,
    who: Applicant,
):
    draft = find(db, Draft, id, userId=who.id, lock=True)
    require(draft.version == body.version, "文稿版本已更新，请刷新后重试", 409)
    project = find(db, Project, draft.projectId)
    if action == "export":
        require(body.confirmed, "请确认导出个人材料和附件")
        data = io.BytesIO()
        watermark = f"\n\n导出人：{who.name}（{who.username}）｜UTC {now():%Y-%m-%d %H:%M}｜版本 {draft.version}"
        with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("01-申报文稿.txt", draft.content + watermark)
            archive.writestr(
                "02-项目要求.txt", project.requirements + "\n" + project.qualifications + watermark
            )
            archive.writestr(
                "03-成果证据索引.txt",
                "\n".join(a["title"] + " · " + a["description"] for a in achievements(db, who))
                + watermark,
            )
            if draft.polishedContent:
                archive.writestr("润色建议.txt", draft.polishedContent + watermark)
            for file in rows(db, Attachment, projectId=project.id, ownerId=who.id):
                archive.writestr(f"附件/{file.id}-{file.name}", file.data)
        audit(db, who, "导出申报材料", f"draft:{id}")
        return {
            "name": f"{project.code}-V{draft.version}.zip",
            "base64": base64.b64encode(data.getvalue()).decode(),
        }
    require(not draft.locked, "已线下提交，文稿已锁定", 409)
    if action == "save":
        require(body.content.strip(), "文稿不能为空")
        draft.content = body.content
        draft.polishedContent, draft.reviewReport, draft.reviewStatus = None, None, "未审查"
    elif action == "submit":
        draft.locked, draft.step = True, 5
        my_plan(db, who, project).status = "已提交"
        notify(db, who.id, "已记录线下提交", draft.title, f"/user/assist/{project.id}")
    else:
        instructions = {
            "generate": "依据项目、本人画像与成果拟定申报文稿，缺失证据用【待补充】标记。",
            "polish": "提供全文润色建议，保留原文的事实、数字和待补项。",
            "review": "审查材料完整性与一致性。首行用通过、警告、不通过标注结论，后续逐项说明。",
        }
        settings = config(db, "agentConfig", {})
        result = ai.complete(
            instructions[action],
            {
                "project": dump(project),
                "profile": {
                    k: (who.profile or {}).get(k, "")
                    for k in ("title", "domains", "skills", "qualifications", "bio")
                },
                "evidence": achievements(db, who),
                "draft": draft.content,
                "instruction": body.prompt,
                "reviewStrictness": settings.get("reviewStrictness", "严格"),
            },
            temperature=settings.get("temperature", 0.3),
        )
        if action == "generate":
            draft.content, draft.step = result, 3
            draft.polishedContent, draft.reviewReport, draft.reviewStatus = None, None, "未审查"
        elif action == "polish":
            draft.polishedContent = result
        else:
            first = result.splitlines()[0]
            draft.reviewStatus = next((s for s in ("不通过", "警告", "通过") if s in first), "警告")
            draft.reviewReport, draft.step = result, 4
            notify(
                db,
                who.id,
                "文稿审查完成",
                draft.reviewStatus,
                f"/user/assist/{project.id}",
                project.id,
                True,
            )
    draft.version += 1
    audit(db, who, action, f"draft:{id}", {"version": draft.version})
    return dump(draft)
