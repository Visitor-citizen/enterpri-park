"""Exercise Vue-facing REST flows entirely in-process, including commit/rollback boundaries."""

import base64
import io
import zipfile
from datetime import timedelta

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import core
from app.domain import ai, seed
from app.domain.models import Achievement, Attachment, Consultation, Project, now
from app.domain.projects import WEIGHTS, score
from app.main import app

PASSWORD = "isolated-test-password"


@pytest.fixture
def site(monkeypatch):
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    core.Base.metadata.create_all(engine)
    monkeypatch.setenv("DEMO_PASSWORD", PASSWORD)
    redis = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(core, "engine", lambda: engine)
    monkeypatch.setattr(core, "cache", lambda: redis)
    with Session(engine) as db, db.begin():
        seed(db)
        seed(db)
        assert [
            db.scalar(select(func.count()).select_from(model))
            for model in [Project, Achievement, Consultation, Attachment]
        ] == [12, 10, 8, 6]
    with TestClient(app, base_url="https://testserver") as client:
        yield client
    engine.dispose()


def login(client, username):
    response = client.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return response.json()


def success(client, path, body=None, method="post"):
    r = client.request(method, "/api" + path, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_scores_preserve_original_calculation():
    assert score(100, 0, 1, False, "none", WEIGHTS) == 57
    assert (
        score(
            100,
            0,
            1,
            False,
            "none",
            {**WEIGHTS, "profileWeight": 70, "achievementWeight": 10, "behaviorWeight": 10},
        )
        == 58
    )
    assert score(100, 0, 1, False, "interested", WEIGHTS) == 65
    assert score(100, 1, 0, False, "ignored", WEIGHTS) == 53
    assert score(100, 0, 1, True, "none", WEIGHTS) == 61
    assert score(0, 0, 0, False, "ignored", WEIGHTS) == 50
    assert score(100, 20, 20, True, "assisted", WEIGHTS) == 98


def test_project_and_locked_export(site, monkeypatch):
    login(site, "user")
    assert site.get("/api/admin/logs").status_code == 403
    published = site.get("/api/projects").json()
    deadline = next(p for p in published if p["businessStatus"] == "已截止")
    assert site.post(f"/api/projects/{deadline['id']}/plan").status_code == 409
    p = next(p for p in published if p["code"] == "XM-2026-1101")
    draft = success(site, f"/assist/{p['id']}")
    path = f"/drafts/{draft['id']}/"
    changed = success(site, path + "save", {"version": draft["version"], "content": "修改后的申报文稿"})
    assert (
        site.post(
            "/api" + path + "save", json={"version": draft["version"], "content": "过时更新"}
        ).status_code
        == 409
    )
    monkeypatch.setattr(ai, "complete", lambda *a, **k: "警告\n请补充附件")
    review = success(site, path + "review", {"version": changed["version"]})
    assert review["reviewStatus"] == "警告"
    locked = success(site, path + "submit", {"version": review["version"]})
    assert locked["locked"]
    assert (
        site.post(
            "/api" + path + "save", json={"version": locked["version"], "content": "改写"}
        ).status_code
        == 409
    )
    assert site.post("/api" + path + "export", json={"version": locked["version"]}).status_code == 400
    result = success(site, path + "export", {"confirmed": True, "version": locked["version"]})
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(result["base64"]))) as z:
        assert "修改后的申报文稿" in z.read("01-申报文稿.txt").decode()
        assert any(n.endswith(".pdf") for n in z.namelist())
    login(site, "user2")
    assert (
        site.post(
            "/api" + path + "export", json={"confirmed": True, "version": locked["version"]}
        ).status_code
        == 404
    )


def test_consultation_handoff_and_confidential_files(site):
    login(site, "user")
    p = site.get("/api/projects").json()[0]
    order = success(
        site,
        "/consultations",
        {
            "projectId": p["id"],
            "title": "联合材料审核",
            "description": "请帮助核对联合申报材料与证明附件。",
            "budget": 850,
            "expectedAt": (now() + timedelta(days=5)).isoformat(),
        },
    )
    path = f"/consultations/{order['id']}"
    assert success(site, path + "/pay", {})["status"] == "待接单"
    assert site.post("/api" + path + "/pay", json={}).status_code == 409
    login(site, "consultant2")
    assert site.post("/api" + path + "/accept", json={}).status_code == 403
    login(site, "consultant")
    assert success(site, path + "/accept", {})["status"] == "进行中"
    success(site, path + "/progress", {"progress": 100})
    assert (
        site.post("/api" + path + "/deliver", json={"content": "已核对材料并附修订意见。"}).status_code
        == 400
    )
    f = success(
        site,
        "/files",
        {
            "name": "审查意见.pdf",
            "base64": base64.b64encode(b"test").decode(),
            "consultationId": order["id"],
        },
    )
    success(site, path + "/message", {"content": "请核对新版本材料"})
    success(site, path + "/deliver", {"content": "已核对材料并附修订意见。"})
    login(site, "user2")
    assert site.get("/api" + path).status_code == 403
    assert site.get("/api/files/" + str(f["id"])).status_code == 403
    login(site, "user")
    assert site.get("/api/files/" + str(f["id"])).content == b"test"
    completed = success(site, path + "/complete", {"rating": 5, "content": "收到材料，核对完成"})
    assert completed["status"] == "已完成"


def test_chat_ai_knowledge_and_settings(site, monkeypatch):
    member = login(site, "consultant")
    entry = success(
        site,
        "/knowledge",
        {"title": "项目证据核对", "content": "逐项核对技术要求和对应证明页码。", "source": "项目顾问"},
    )
    login(site, "content")
    success(site, f"/admin/knowledge/{entry['id']}/accept")
    assert site.get("/api/admin/accounts").status_code == 403
    login(site, "admin")
    result = success(site, "/admin/rules/preview", WEIGHTS)
    assert result[1]["score"] == 57
    login(site, "user")
    chat = success(site, "/chats", {"title": "专项工作群", "memberIds": [member["id"]]})
    msg = success(site, f"/chats/{chat['id']}", {"content": "请核对附件"})
    success(site, f"/chats/{chat['id']}/recall/{msg['id']}")
    assert site.get(f"/api/chats/{chat['id']}").json()[0]["content"] == "该消息已撤回"
    task = success(site, "/agent", {"title": "项目证据核对", "mode": "咨询师"})
    monkeypatch.setattr(ai, "complete", lambda _i, context, **_: context["sources"][0]["text"])
    reply = success(site, f"/agent/{task['id']}/ask", {"content": "项目证据核对"})
    assert any(c["title"] == "项目证据核对" for c in reply["citations"])
    login(site, "user3")
    assert site.get(f"/api/chats/{chat['id']}").status_code == 403
    assert site.get(f"/api/agent/{task['id']}").status_code == 404


def test_governance_gateway_and_policy_review(site, monkeypatch):
    login(site, "admin")
    monkeypatch.setattr(
        ai, "request", lambda path: {"default_model_id": "demo", "data": [{"id": "demo"}]}
    )
    assert site.get("/api/admin/models").json()["default"] == "demo"
    monkeypatch.delenv("RABBITMQ_URL", raising=False)
    health = site.get("/api/admin/health").json()
    assert health["Redis"] == "可连接" and health["附件数"] == 6 and health["待发布事件"] >= 14
    guide = success(
        site,
        "/admin/policies",
        {
            "title": "测试政策解读",
            "summary": "本次政策内容与申报要求",
            "content": "面向产学研协同单位提供项目服务。",
            "category": "申报通知",
        },
    )
    path = f"/admin/policies/{guide['id']}"
    success(site, path + "/publish")
    monkeypatch.setattr(ai, "complete", lambda *a, **k: "人工审核前的解读草稿")
    proposal = success(site, path + "/interpret")["proposal"]
    assert not next(
        p["aiInterpretation"]
        for p in site.get("/api/portal").json()["policies"]
        if p["id"] == guide["id"]
    )
    success(site, path, {**guide, "aiInterpretation": proposal}, "put")
    assert (
        next(
            p["aiInterpretation"]
            for p in site.get("/api/portal").json()["policies"]
            if p["id"] == guide["id"]
        )
        == proposal
    )
    login(site, "content")
    assert site.get("/api/admin/models").status_code == 403
