"""第 7 节 从外到内验收：经前端入口逐项验证手册要求的对外行为。

覆盖手册第 7 节的四组检查：门户/深链接/数据读取、登录 + Redis 会话 + 异步事件、
平台业务与权限边界；另外核对演示库业务数据量。结果写入 JSON，由
``scripts/07-acceptance.ps1`` 生成《验收报告.md》。
"""

import argparse
import json
import os
import time
from datetime import datetime, timezone

import httpx
from sqlalchemy import text

from app.core import engine

CHECKS: list[dict] = []
COUNT_SQL = {
    "项目": "select count(*) from ent_projects",
    "政策": "select count(*) from ent_policies",
    "咨询": "select count(*) from ent_consultations",
    "文稿": "select count(*) from ent_drafts",
    "成果": "select count(*) from ent_achievements",
    "账号": "select count(*) from users",
    "事件": "select count(*) from event_activity",
}


def check(name: str, ok: bool, detail: str) -> None:
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(f"  [{'通过' if ok else '失败'}] {name}：{detail}")


def body(response) -> str:
    try:
        return response.text.replace("\n", " ")[:160]
    except Exception:  # noqa: BLE001
        return "<无响应体>"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--https-base", default="")
    parser.add_argument("--json", required=True)
    parser.add_argument("--admin", default=os.getenv("ACCEPTANCE_ADMIN", "admin"))
    parser.add_argument("--user", default=os.getenv("ACCEPTANCE_USER", "user"))
    args = parser.parse_args()

    password = os.getenv("DEMO_PASSWORD", "")
    if len(password) < 8:
        raise SystemExit("缺少 DEMO_PASSWORD 环境变量（取自 backend\\.env）")

    started = datetime.now(timezone.utc)
    counts: dict[str, int] = {}
    admin_id = None

    with httpx.Client(base_url=args.base, timeout=25, follow_redirects=False) as client:
        # ---------- 门户、深链接与数据读取 ----------
        try:
            health = client.get("/api/health")
            data = health.json()
            check(
                "健康检查 /api/health",
                health.status_code == 200 and data.get("status") == "ok",
                f"{health.status_code} {data}",
            )
            check(
                "服务标识",
                data.get("service") == "校企服务平台",
                str(data.get("service")),
            )
        except Exception as exc:  # noqa: BLE001
            check("健康检查 /api/health", False, repr(exc))

        try:
            portal = client.get("/api/portal")
            payload = portal.json()
            keys = set(payload) if isinstance(payload, dict) else set()
            need = {"projects", "policies", "count", "online"}
            check(
                "门户接口 /api/portal",
                portal.status_code == 200 and need <= keys,
                f"{portal.status_code} 键 {sorted(keys)}",
            )
            check(
                "门户业务数据",
                isinstance(payload.get("projects"), list),
                f"上架项目 {len(payload.get('projects', []))} 个，可申报 {payload.get('count')} 个，"
                f"政策 {len(payload.get('policies', []))} 条，在线咨询师 {payload.get('online')} 位",
            )
        except Exception as exc:  # noqa: BLE001
            check("门户接口 /api/portal", False, repr(exc))

        for path in ("/user/projects", "/admin/system", "/portal"):
            try:
                page = client.get(path)
                ctype = page.headers.get("content-type", "")
                check(
                    f"前端深链接 {path}",
                    page.status_code == 200 and "text/html" in ctype,
                    f"{page.status_code} {ctype}",
                )
            except Exception as exc:  # noqa: BLE001
                check(f"前端深链接 {path}", False, repr(exc))

        try:
            anon = client.get("/api/auth/me")
            check("匿名会话 /api/auth/me", anon.status_code == 401, f"{anon.status_code}")
        except Exception as exc:  # noqa: BLE001
            check("匿名会话 /api/auth/me", False, repr(exc))

        for path in ("/api/docs", "/api/openapi.json"):
            try:
                doc = client.get(path)
                check(f"接口文档 {path}", doc.status_code == 200, f"{doc.status_code}")
            except Exception as exc:  # noqa: BLE001
                check(f"接口文档 {path}", False, repr(exc))

        try:
            cross = client.post(
                "/api/auth/login",
                json={"username": args.admin, "password": password},
                headers={"Origin": "https://evil.example"},
            )
            check("跨站写请求被拒绝", cross.status_code == 403, f"{cross.status_code} {body(cross)}")
        except Exception as exc:  # noqa: BLE001
            check("跨站写请求被拒绝", False, repr(exc))

        # ---------- 登录、Redis 会话 ----------
        try:
            login = client.post("/api/auth/login", json={"username": args.admin, "password": password})
            ok = login.status_code == 200 and login.json().get("role") == "admin"
            check("管理员登录", ok, f"{login.status_code} {body(login)}")
            cookie = "enterprise_session" in client.cookies
            check("平台会话 Cookie", cookie, "enterprise_session " + ("已下发" if cookie else "缺失"))
        except Exception as exc:  # noqa: BLE001
            check("管理员登录", False, repr(exc))
            cookie = False

        try:
            me = client.get("/api/auth/me")
            profile = me.json() if me.status_code == 200 else {}
            admin_id = profile.get("id")
            check(
                "会话读取 /api/auth/me",
                me.status_code == 200 and profile.get("role") == "admin",
                f"{me.status_code} role={profile.get('role')}",
            )
        except Exception as exc:  # noqa: BLE001
            check("会话读取 /api/auth/me", False, repr(exc))

        try:
            activity = client.get("/api/system/activity", params={"limit": 5})
            check(
                "异步活动记录 /api/system/activity",
                activity.status_code == 200 and isinstance(activity.json(), list),
                f"{activity.status_code} 最近 {len(activity.json()) if activity.status_code == 200 else 0} 条",
            )
        except Exception as exc:  # noqa: BLE001
            check("异步活动记录 /api/system/activity", False, repr(exc))

        try:
            health = client.get("/api/admin/health")
            data = health.json() if health.status_code == 200 else {}
            check(
                "平台健康 /api/admin/health",
                health.status_code == 200
                and data.get("数据库") == "postgresql"
                and data.get("Redis") == "可连接",
                f"{health.status_code} {json.dumps(data, ensure_ascii=False)}",
            )
        except Exception as exc:  # noqa: BLE001
            check("平台健康 /api/admin/health", False, repr(exc))

        try:
            models = client.get("/api/admin/models")
            configured = bool(os.getenv("AI_BASE_URL"))
            ok = models.status_code == 200 if configured else models.status_code in (200, 503)
            check(
                "模型清单 /api/admin/models",
                ok,
                f"{models.status_code} " + ("已启用模型网关" if configured else "未配置模型网关（503 属预期）"),
            )
        except Exception as exc:  # noqa: BLE001
            check("模型清单 /api/admin/models", False, repr(exc))

        # ---------- 异步事件链路：account.login 已发布且已消费 ----------
        if admin_id is not None:
            query = text(
                """
                select e.id from event_outbox e join event_activity a on a.id = e.id
                where e.topic = 'account.login' and e.payload->>'user_id' = :uid
                  and e.created_at >= :started and e.published_at is not null
                order by e.created_at desc limit 1
                """
            )
            event_id = None
            deadline = time.time() + 30
            while time.time() < deadline:
                with engine().connect() as db:
                    event_id = db.scalar(query, {"uid": str(admin_id), "started": started})
                if event_id:
                    break
                time.sleep(1)
            check(
                "异步事件发布与消费",
                bool(event_id),
                f"account.login 事件 {event_id} 已写入 event_activity" if event_id
                else "30 秒内未找到本次登录的已消费事件",
            )
        else:
            check("异步事件发布与消费", False, "未取得管理员 ID，无法核对事件")

        try:
            logout = client.post("/api/auth/logout")
            after = client.get("/api/auth/me")
            check(
                "退出登录",
                logout.status_code == 200 and after.status_code == 401,
                f"logout {logout.status_code}，随后 /api/auth/me {after.status_code}",
            )
        except Exception as exc:  # noqa: BLE001
            check("退出登录", False, repr(exc))

        # ---------- 权限边界：普通用户不得读取审计日志 ----------
        with httpx.Client(base_url=args.base, timeout=25, follow_redirects=False) as user_client:
            try:
                login = user_client.post(
                    "/api/auth/login", json={"username": args.user, "password": password}
                )
                role = login.json().get("role") if login.status_code == 200 else None
                denied = user_client.get("/api/admin/logs")
                check(
                    "普通用户权限边界",
                    login.status_code == 200
                    and role == "user"
                    and denied.status_code == 403,
                    f"登录 {login.status_code} role={role}，/api/admin/logs {denied.status_code}",
                )
            except Exception as exc:  # noqa: BLE001
                check("普通用户权限边界", False, repr(exc))

    # ---------- HTTPS 入口（可选） ----------
    if args.https_base:
        try:
            with httpx.Client(base_url=args.https_base, timeout=20, verify=False) as secure:
                reply = secure.get("/api/health")
                check(
                    "HTTPS 入口",
                    reply.status_code == 200 and reply.json().get("status") == "ok",
                    f"{reply.status_code} {args.https_base}/api/health",
                )
        except Exception as exc:  # noqa: BLE001
            check("HTTPS 入口", False, repr(exc))

    # ---------- 演示库业务数据 ----------
    try:
        with engine().connect() as db:
            for label, sql in COUNT_SQL.items():
                counts[label] = db.scalar(text(sql)) or 0
        check(
            "演示库业务数据",
            counts.get("项目", 0) > 0 and counts.get("政策", 0) > 0,
            "，".join(f"{k} {v}" for k, v in counts.items()),
        )
    except Exception as exc:  # noqa: BLE001
        check("演示库业务数据", False, repr(exc))

    passed = sum(1 for item in CHECKS if item["ok"])
    result = {
        "checkedAt": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S"),
        "base": args.base,
        "passed": passed,
        "total": len(CHECKS),
        "checks": CHECKS,
        "counts": counts,
    }
    with open(args.json, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    print(f"\n验收结果：{passed}/{len(CHECKS)} 项通过")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
