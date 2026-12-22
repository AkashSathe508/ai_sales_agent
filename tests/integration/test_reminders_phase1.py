"""Phase 1 tests for Reminders, Notifications, Scheduler, RBAC/Tenant isolation, and Chat NLP."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

import fastapi_app
from app.database.api_store import get_session_factory
from app.reminders.models import Notification, Reminder, ReminderAudit, ReminderStatus
from app.reminders.nlp_parser import parse_and_resolve_reminder
from app.reminders.repository import ReminderRepository
from app.reminders.router import _reminder_create_limiter
from app.reminders.scheduler import ReminderScheduler
from app.reminders.schemas import ReminderCreate
from app.reminders.service import ReminderService


def _reset_db(tmp_path, monkeypatch, db_name: str = "reminders.db") -> None:
    db_file = (tmp_path / db_name).as_posix()
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("EMAIL_BACKEND", "mock")
    monkeypatch.setenv("REMINDER_SCHEDULER_ENABLED", "false")
    import app.database.api_store as store_mod

    store_mod._engine = None
    store_mod._session_factory = None
    store_mod._db_url = None
    _reminder_create_limiter.reset()
    get_session_factory()


def _register_and_headers(client: TestClient, email: str, org: str) -> tuple[dict[str, str], str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": email.split("@")[0].title(),
            "organization_name": org,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]["id"]


def test_reminder_crud_validation_snooze_complete_cancel_and_audit(tmp_path, monkeypatch):
    _reset_db(tmp_path, monkeypatch, "crud.db")
    with TestClient(fastapi_app.app) as client:
        headers, _ = _register_and_headers(client, "admin@remorg.test", "Reminder Org")

        # Reject past due_at for user source
        past_due = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        bad_past = client.post(
            "/api/v1/reminders",
            headers=headers,
            json={"title": "Past task", "due_at": past_due},
        )
        assert bad_past.status_code == 422

        # Reject snooze > 30 days & title > 200
        bad_title = client.post(
            "/api/v1/reminders",
            headers=headers,
            json={
                "title": "x" * 201,
                "due_at": (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat(),
            },
        )
        assert bad_title.status_code == 422

        # Create valid reminder
        due_future = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
        created = client.post(
            "/api/v1/reminders",
            headers=headers,
            json={
                "title": "Follow up with <b>Acme</b>",
                "description": "Confirm contract redlines",
                "due_at": due_future,
                "timezone": "Asia/Kolkata",
                "priority": "HIGH",
                "channel": "BOTH",
                "related_entity_type": "DEAL",
                "related_entity_id": "LEAD-001",
            },
        )
        assert created.status_code == 201, created.text
        rem = created.json()
        assert rem["title"] == "Follow up with Acme"  # HTML tags sanitized
        assert rem["status"] == "PENDING"
        assert "IST" in rem["due_at_local"]
        rid = rem["id"]

        # Summary & filtering
        summary = client.get("/api/v1/reminders/summary", headers=headers)
        assert summary.status_code == 200
        assert summary.json()["total_pending"] == 1

        listed = client.get("/api/v1/reminders?priority=HIGH&entity_id=LEAD-001", headers=headers)
        assert listed.status_code == 200
        assert listed.json()["total"] == 1

        # Snooze > 30d fails
        assert (
            client.post(
                f"/api/v1/reminders/{rid}/snooze", headers=headers, json={"minutes": 45000}
            ).status_code
            == 422
        )
        # Snooze 90m succeeds
        snoozed = client.post(
            f"/api/v1/reminders/{rid}/snooze", headers=headers, json={"minutes": 90}
        )
        assert snoozed.status_code == 200
        assert snoozed.json()["status"] == "SNOOZED"

        # Patch title
        patched = client.patch(
            f"/api/v1/reminders/{rid}", headers=headers, json={"title": "Updated title"}
        )
        assert patched.status_code == 200
        assert patched.json()["title"] == "Updated title"

        # Complete
        done = client.post(f"/api/v1/reminders/{rid}/complete", headers=headers)
        assert done.status_code == 200
        assert done.json()["status"] == "DONE"
        assert done.json()["completed_at"] is not None

        # Soft cancel on second reminder
        r2 = client.post(
            "/api/v1/reminders",
            headers=headers,
            json={"title": "Second task", "due_at": due_future},
        ).json()["id"]
        cancelled = client.delete(f"/api/v1/reminders/{r2}", headers=headers)
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "CANCELLED"

        # Verify audit log recorded full transitions
        with get_session_factory()() as session:
            actions = [
                a.action
                for a in session.scalars(
                    select(ReminderAudit).where(ReminderAudit.reminder_id == rid)
                ).all()
            ]
        assert actions == ["CREATED", "SNOOZED", "UPDATED", "COMPLETED"]


def test_rbac_rep_isolation_tenant_isolation_and_rate_limit(tmp_path, monkeypatch):
    _reset_db(tmp_path, monkeypatch, "rbac.db")
    with TestClient(fastapi_app.app) as client:
        admin_a_headers, _ = _register_and_headers(client, "admin_a@org1.test", "Org One")
        admin_b_headers, _ = _register_and_headers(client, "admin_b@org2.test", "Org Two")

        # Invite two reps under Org One
        for email in ("rep1@org1.test", "rep2@org1.test"):
            inv = client.post(
                "/api/v1/auth/users",
                headers=admin_a_headers,
                json={
                    "email": email,
                    "password": "StrongPassword123!",
                    "full_name": email,
                    "role": "rep",
                },
            )
            assert inv.status_code == 201

        tok_rep1 = client.post(
            "/api/v1/auth/login",
            json={"email": "rep1@org1.test", "password": "StrongPassword123!"},
        ).json()["access_token"]
        # Forced first-login password change enforced by API before accessing workspace resources
        client.post(
            "/api/v1/auth/change-password",
            headers={"Authorization": f"Bearer {tok_rep1}"},
            json={
                "current_password": "StrongPassword123!",
                "new_password": "UpdatedRep1Password123!",
            },
        )
        tok_rep1 = client.post(
            "/api/v1/auth/login",
            json={"email": "rep1@org1.test", "password": "UpdatedRep1Password123!"},
        ).json()["access_token"]

        tok_rep2 = client.post(
            "/api/v1/auth/login",
            json={"email": "rep2@org1.test", "password": "StrongPassword123!"},
        ).json()["access_token"]
        client.post(
            "/api/v1/auth/change-password",
            headers={"Authorization": f"Bearer {tok_rep2}"},
            json={
                "current_password": "StrongPassword123!",
                "new_password": "UpdatedRep2Password123!",
            },
        )
        tok_rep2 = client.post(
            "/api/v1/auth/login",
            json={"email": "rep2@org1.test", "password": "UpdatedRep2Password123!"},
        ).json()["access_token"]
        h_rep1 = {"Authorization": f"Bearer {tok_rep1}"}
        h_rep2 = {"Authorization": f"Bearer {tok_rep2}"}

        due = (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat()
        rep1_rem = client.post(
            "/api/v1/reminders",
            headers=h_rep1,
            json={"title": "Rep 1 confidential follow-up", "due_at": due},
        ).json()

        # Rep 2 cannot see or complete Rep 1's reminder
        assert client.get(f"/api/v1/reminders/{rep1_rem['id']}", headers=h_rep2).status_code == 404
        assert (
            client.post(f"/api/v1/reminders/{rep1_rem['id']}/complete", headers=h_rep2).status_code
            == 404
        )

        # Tenant B admin cannot see Tenant A's reminder
        assert (
            client.get(f"/api/v1/reminders/{rep1_rem['id']}", headers=admin_b_headers).status_code
            == 404
        )

        # Tenant A manager/admin CAN see Rep 1's reminder
        assert (
            client.get(f"/api/v1/reminders/{rep1_rem['id']}", headers=admin_a_headers).status_code
            == 200
        )

        # Rate limit enforcement on create endpoint
        _reminder_create_limiter.max_attempts = 2
        _reminder_create_limiter.reset()
        try:
            assert (
                client.post(
                    "/api/v1/reminders", headers=h_rep2, json={"title": "R1", "due_at": due}
                ).status_code
                == 201
            )
            assert (
                client.post(
                    "/api/v1/reminders", headers=h_rep2, json={"title": "R2", "due_at": due}
                ).status_code
                == 201
            )
            assert (
                client.post(
                    "/api/v1/reminders", headers=h_rep2, json={"title": "R3", "due_at": due}
                ).status_code
                == 429
            )
        finally:
            _reminder_create_limiter.max_attempts = 20
            _reminder_create_limiter.reset()


@pytest.mark.asyncio
async def test_scheduler_fires_recurrence_retries_and_two_workers_no_double_fire(
    tmp_path, monkeypatch
):
    _reset_db(tmp_path, monkeypatch, "worker.db")
    with TestClient(fastapi_app.app) as client:
        headers, user_id = _register_and_headers(client, "worker@org.test", "Worker Org")

    svc = ReminderService()
    with get_session_factory()() as session:
        from app.database.models.orm_models import User

        user_row = session.get(User, user_id)
        org_id = user_row.organization_id

    # 1. Create a due recurring DAILY reminder via SYSTEM_RULE override
    past_due = datetime.now(timezone.utc) - timedelta(minutes=2)
    created = svc.create_reminder(
        tenant_id=org_id,
        actor_id=user_id,
        actor_role="rep",
        payload=ReminderCreate(
            title="Daily pipeline check",
            due_at=past_due,
            timezone="Asia/Kolkata",
            channel="BOTH",
            recurrence_rule="DAILY",
            source="SYSTEM_RULE",
        ),
    )

    # 2. Simulate two concurrent workers racing on run_tick()
    w1 = ReminderScheduler(tick_seconds=60, redis_url="")
    w2 = ReminderScheduler(tick_seconds=60, redis_url="")
    res1, res2 = await asyncio.gather(w1.run_tick(worker_id="w1"), w2.run_tick(worker_id="w2"))
    assert res1["sent"] + res2["sent"] == 1  # Fired strictly once across both workers!

    # Notification created (exactly 1), status SENT, next daily recurrence spawned
    with get_session_factory()() as session:
        notifs = session.scalars(
            select(Notification).where(Notification.reminder_id == created.id)
        ).all()
        all_rems = session.scalars(select(Reminder).where(Reminder.tenant_id == org_id)).all()
    assert len(notifs) == 1
    assert len(all_rems) == 2
    sent_row = next(r for r in all_rems if r.id == created.id)
    next_row = next(r for r in all_rems if r.id != created.id)
    assert sent_row.status == ReminderStatus.SENT.value
    assert next_row.status == ReminderStatus.PENDING.value
    assert next_row.due_at > sent_row.due_at

    # 3. Retry & Dead-Letter FAILED after max_retries
    fail_rem = svc.create_reminder(
        tenant_id=org_id,
        actor_id=user_id,
        actor_role="rep",
        payload=ReminderCreate(
            title="Failing alert",
            due_at=past_due,
            source="SYSTEM_RULE",
        ),
    )

    class _BoomDelivery:
        async def deliver(self, reminder):
            raise RuntimeError("SMTP relay timeout")

    failing_sched = ReminderScheduler(delivery=_BoomDelivery(), max_retries=3, redis_url="")
    # Trigger 3 attempts advancing clock beyond backoff
    for idx in range(3):
        await failing_sched.run_tick(now_utc=datetime.now(timezone.utc) + timedelta(hours=idx + 1))

    final_row = ReminderRepository().get_by_id_internal(fail_rem.id)
    assert final_row.attempts == 3
    assert final_row.status == ReminderStatus.FAILED.value
    assert "SMTP relay timeout" in (final_row.last_error or "")

    # Notification read & read-all endpoints + scheduler health endpoint
    with TestClient(fastapi_app.app) as client:
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "worker@org.test", "password": "StrongPassword123!"},
        ).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        notif_resp = client.get("/api/v1/notifications?unread_only=true", headers=h)
        assert notif_resp.status_code == 200
        assert notif_resp.json()["unread_count"] == 1
        nid = notif_resp.json()["items"][0]["id"]

        assert client.post(f"/api/v1/notifications/{nid}/read", headers=h).status_code == 200
        assert (
            client.get("/api/v1/notifications?unread_only=true", headers=h).json()["unread_count"]
            == 0
        )

        health = client.get("/health/scheduler")
        assert health.status_code == 200
        assert "status" in health.json()


@pytest.mark.asyncio
async def test_nlp_parser_and_supervisor_chat_workflow(tmp_path, monkeypatch):
    _reset_db(tmp_path, monkeypatch, "nlp.db")
    with TestClient(fastapi_app.app) as client:
        headers, _ = _register_and_headers(client, "chat@org.test", "Chat Org")
        # Create two leads: "Infosys Digital" and "Infosys Cloud" to test ambiguity clarification
        client.post(
            "/api/v1/leads",
            headers=headers,
            json={"lead_id": "LEAD-901", "company_name": "Infosys Digital"},
        )
        client.post(
            "/api/v1/leads",
            headers=headers,
            json={"lead_id": "LEAD-902", "company_name": "Infosys Cloud"},
        )

        # 1. Missing time asks clarifying question (never guesses)
        with get_session_factory()() as session:
            from app.database.models.orm_models import Organization

            org_id = session.scalar(select(Organization).where(Organization.name == "Chat Org")).id

        no_time = await parse_and_resolve_reminder(
            "remind me to follow up with Acme",
            organization_id=org_id,
            use_llm=False,
        )
        assert no_time.needs_clarification is True
        assert "When should I remind you" in (no_time.clarification_question or "")

        # 2. Ambiguous entity match asks user to choose
        ambiguous = await parse_and_resolve_reminder(
            "remind me to follow up with Infosys in 3 days",
            organization_id=org_id,
            use_llm=False,
        )
        assert ambiguous.needs_clarification is True
        assert len(ambiguous.clarification_options) == 2

        # 3. Unambiguous chat command via /api/v1/agent/run creates reminder & returns confirmation card data
        run_resp = client.post(
            "/api/v1/agent/run",
            headers=headers,
            json={"query": "remind me to follow up with LEAD-901 in 3 days"},
        )
        assert run_resp.status_code == 200, run_resp.text
        res_data = run_resp.json()["result"]
        assert res_data["intent"] == "reminder"
        assert res_data["reminder_result"]["reminder"]["related_entity_id"] == "LEAD-901"
        assert "IST" in res_data["reminder_result"]["reminder"]["due_at_local"]
