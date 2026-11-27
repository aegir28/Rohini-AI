"""Visit Flow v2: contracts between the SQL, the wire schemas and the push texts; push of waiting notices; the sweep.
These need no database. They stop the three layers drifting apart and stop a name or a health detail reaching a notice,
a push or a log line."""

import asyncio
import re
import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, get_args

from app.core.config import Settings
from app.db.database import SystemOperation
from app.main import create_app
from app.push.service import LOCALES, TITLE, VISIT_BODIES, PushService
from app.schemas.visit import NoticeType, VisitStatus
from app.services.visit import VisitService, parse_instant
from app.services.visit_sweep import VisitSweep

ROOT = Path(__file__).resolve().parents[3]
MIGRATIONS = ROOT / "supabase" / "migrations"
ROLLBACKS = ROOT / "supabase" / "rollback"
M1 = (MIGRATIONS / "20261127000001_visit_roles_notices.sql").read_text()
M2 = (MIGRATIONS / "20261127000002_visit_slots.sql").read_text()
M3 = (MIGRATIONS / "20261127000003_visit_bookings.sql").read_text()
M5 = (MIGRATIONS / "20261127000005_visit_gaps.sql").read_text()
USER = uuid.UUID("11111111-1111-4111-8111-111111111111")
FORBIDDEN_WORDS = re.compile(
    r"diagnos|prescri|treatment|cure|doctor says|medicine|dose|symptom|result|report", re.I
)


def _quoted_list(sql: str, anchor: str) -> list[str]:
    """The string literals inside the first `in ( ... )` after the anchor."""
    start = sql.index(anchor)
    block = sql[sql.index("(", sql.index(" in ", start)) : sql.index(")", sql.index(" in ", start))]
    return re.findall(r"'([a-z_]+)'", block)


# ── SQL <-> wire schema ─────────────────────────────────────────────────────────────────────────
def test_notice_types_match_between_sql_schema_and_push_texts() -> None:
    # migration 5 replaced the type list (it added `rescheduled`); it is the list in force after all five
    sql_types = set(_quoted_list(M5, "add constraint notices_type_check check (type in ("))
    assert sql_types == set(get_args(NoticeType)) == set(VISIT_BODIES)
    assert set(_quoted_list(M1, "type        text not null check (type in (")) < sql_types


def test_booking_statuses_match_between_sql_and_schema() -> None:
    sql_statuses = set(
        _quoted_list(M2, "add constraint appointment_requests_status_check check (status in (")
    )
    # the old 'cancelled' exists only on rows made before Visit Flow v2 and is never produced by the new functions
    assert sql_statuses - {"cancelled"} == set(get_args(VisitStatus))


def test_every_migration_has_a_rollback_and_a_database_test() -> None:
    names = sorted(p.name for p in MIGRATIONS.glob("20261127*.sql"))
    assert len(names) == 5
    for name in names:
        assert (ROLLBACKS / name.replace(".sql", ".down.sql")).exists(), f"{name} has no rollback"
    tests = {p.name for p in (ROOT / "supabase" / "tests" / "database").glob("*.sql")}
    assert {
        "37_visit_roles_notices.test.sql",
        "38_visit_slots_bookings.test.sql",
        "39_nearby_distance_only.test.sql",
        "40_visit_gaps.test.sql",
    } <= tests


def test_the_new_migrations_come_after_the_last_existing_one() -> None:
    older = sorted(p.name for p in MIGRATIONS.glob("*.sql") if not p.name.startswith("20261127"))
    assert older[-1] < "20261127000001"


def test_every_new_table_has_forced_row_level_security_and_no_client_grants() -> None:
    sql = M1 + M2 + M3 + M5
    tables = re.findall(r"create table public\.(\w+)", sql)
    assert set(tables) >= {
        "visit_audit",
        "partner_invites",
        "notices",
        "clinic_availability",
        "clinic_booking_settings",
        "clinic_closures",
        "appointment_patient_details",
        "clinic_patient_blocks",
        "visit_brief_snapshots",
        "partner_profiles",
    }
    for table in tables:
        assert f"alter table public.{table} enable row level security" in sql, table
        assert f"alter table public.{table} force row level security" in sql, table
        assert re.search(
            rf"revoke all on public\.{table} from public, anon, authenticated, service_role", sql
        ), table


def test_every_new_function_pins_its_search_path() -> None:
    for sql in (M1, M2, M3, M5):
        for header in re.findall(
            r"create or replace function [\w.]+\((.*?)\)\s*returns.*?(?:as \$\$|as \$\$)", sql, re.S
        ):
            assert header is not None
        bodies = re.split(r"create or replace function ", sql)[1:]
        for body in bodies:
            head = body.split("$$", 1)[0]
            assert "set search_path = ''" in head, head[:80]


def test_notices_and_audit_never_take_a_name_or_a_note() -> None:
    """Every notice and audit call in the SQL is built from fixed words, a clinic label, a time and an id."""
    calls = [
        c
        for sql in (M1, M2, M3, M5)
        for c in re.findall(
            r"perform public\.visit_(?:notice_emit|notice_members|audit_add)\((.*?)\);", sql, re.S
        )
    ]
    assert len(calls) >= 25, "the scan must actually see the calls"
    for call in calls:
        assert not re.search(
            r"\b(v_name|p_name|\.name|patient_name|reply_note|p_note|contact|p_age|p_sex|age|sex)\b", call
        ), call


def test_slots_are_never_listed_with_counts_to_a_patient() -> None:
    head = M2.split("create or replace function public.clinic_slots_list", 1)[1].split("$$;", 1)[0]
    assert "returns table (slot_start timestamptz, slot_end timestamptz)" in head


def test_the_patient_details_block_is_deleted_with_the_request() -> None:
    assert "request_id uuid primary key references public.appointment_requests (id) on delete cascade" in M2


def test_the_case_row_never_receives_patient_details() -> None:
    insert = re.search(r"insert into public\.case_share_links \(.*?\)\s+values \(.*?\)", M3, re.S)
    assert insert is not None and "note" not in insert.group(0) and "name" not in insert.group(0)


def test_booking_is_serialised_by_a_clinic_lock_before_counting() -> None:
    request = M3.split("create or replace function public.visit_request", 1)[1].split("$$;", 1)[0]
    assert request.index("visit_lock_clinic") < request.index("from public.visit_slots")
    propose = M3.split("create or replace function public.visit_clinic_propose", 1)[1].split("$$;", 1)[0]
    assert propose.index("visit_lock_clinic") < propose.index("from public.visit_slots")


def test_featured_no_longer_ranks_nearby() -> None:
    sql = (MIGRATIONS / "20261127000004_nearby_distance_only.sql").read_text()
    assert "order by d.distance_km asc" in sql and "d.featured" not in sql and "false as featured" in sql


def test_nearby_wire_model_has_no_featured_flag() -> None:
    spec = create_app(Settings(environment="test", _env_file=None)).openapi()
    assert "featured" not in spec["components"]["schemas"]["NearbyPartner"]["properties"]


# ── push texts ──────────────────────────────────────────────────────────────────────────────────
def test_push_text_is_distinct_per_event_and_fixed_words_only() -> None:
    seen: dict[str, str] = {}
    for kind, bodies in VISIT_BODIES.items():
        assert set(bodies) == set(LOCALES), kind
        for locale, text in bodies.items():
            assert text and "{" not in text and "%" not in text and not re.search(r"\d", text), (kind, locale)
            assert not FORBIDDEN_WORDS.search(text), (kind, locale, text)
            assert text not in seen, f"{kind} and {seen.get(text)} share the text {text!r}"
            seen[text] = kind


def test_confirmed_and_declined_and_proposed_read_differently() -> None:
    assert len({VISIT_BODIES[k]["en"] for k in ("confirmed", "declined", "proposed_other_time")}) == 3


def test_the_push_title_never_calls_the_product_a_doctor() -> None:
    assert not re.search(r"doctor|clinic|diagnos", TITLE, re.I)


# ── pushing waiting notices ─────────────────────────────────────────────────────────────────────
class _Rows:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def mappings(self) -> "_Rows":
        return self

    def all(self) -> list[Any]:
        return self._rows


class _Db:
    def __init__(self, pending: list[dict[str, Any]], phones: list[tuple[str, str]]) -> None:
        self.pending, self.phones = pending, phones
        self.sql: list[tuple[str, dict[str, Any]]] = []
        self.operations: list[SystemOperation] = []

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> Iterator[Any]:
        db = self
        db.operations.append(operation)

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> _Rows:
                sql = str(statement)
                db.sql.append((sql, dict(params or {})))
                if "notices_push_pending" in sql:
                    return _Rows(db.pending)
                if "push_devices_for_owner" in sql:
                    return _Rows(db.phones)
                return _Rows([])

        yield Conn()


class _Gateway:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str, dict[str, str]]] = []

    async def send(self, token: str, title: str, body: str, data: dict[str, str]) -> str:
        self.sent.append((token, title, body, data))
        return "sent"


def _pending(kind: str, target: uuid.UUID | None = None) -> dict[str, Any]:
    return {"id": uuid.uuid4(), "user_id": USER, "type": kind, "target_kind": "booking", "target_id": target}


def test_waiting_notices_are_pushed_with_the_fixed_text_then_marked() -> None:
    booking = uuid.uuid4()
    db = _Db([_pending("confirmed", booking), _pending("declined")], [("tok-1", "en"), ("tok-2", "hi")])
    gateway = _Gateway()
    push = PushService(db, gateway)  # type: ignore[arg-type]
    reached = asyncio.run(push.notify_pending_notices())
    assert reached == 4
    english = [m for m in gateway.sent if m[0] == "tok-1"]
    assert [m[2] for m in english] == [VISIT_BODIES["confirmed"]["en"], VISIT_BODIES["declined"]["en"]]
    assert all(m[1] == TITLE for m in gateway.sent)
    first_data = english[0][3]
    assert first_data == {
        "kind": "visit_notice",
        "type": "confirmed",
        "target_kind": "booking",
        "target_id": str(booking),
    }
    assert "target_id" not in english[1][3]
    marked = [p for sql, p in db.sql if "notices_mark_pushed" in sql]
    assert len(marked) == 1 and len(marked[0]["ids"]) == 2
    assert set(db.operations) == {SystemOperation.VISIT, SystemOperation.PUSH}


def test_with_push_off_nothing_is_read_or_marked() -> None:
    db = _Db([_pending("confirmed")], [("tok-1", "en")])
    assert asyncio.run(PushService(db, None).notify_pending_notices()) == 0  # type: ignore[arg-type]
    assert db.sql == []


def test_an_unknown_notice_type_is_marked_but_never_sent() -> None:
    db = _Db([_pending("something_new")], [("tok-1", "en")])
    gateway = _Gateway()
    assert asyncio.run(PushService(db, gateway).notify_pending_notices()) == 0  # type: ignore[arg-type]
    assert gateway.sent == []
    assert any("notices_mark_pushed" in sql for sql, _ in db.sql)


# ── the sweep ───────────────────────────────────────────────────────────────────────────────────
class _FakeVisit:
    def __init__(self) -> None:
        self.sweeps, self.housekeeping_calls = 0, 0

    async def sweep_once(self) -> int:
        self.sweeps += 1
        return 2

    async def housekeeping(self) -> None:
        self.housekeeping_calls += 1


def test_the_sweep_expires_every_pass_and_cleans_up_once_a_day() -> None:
    visit = _FakeVisit()
    now = [datetime(2026, 12, 1, 9, 0, tzinfo=UTC)]
    sweep = VisitSweep(visit, clock=lambda: now[0])  # type: ignore[arg-type]
    assert asyncio.run(sweep.run_once()) == 2
    now[0] += timedelta(minutes=5)
    asyncio.run(sweep.run_once())
    assert (visit.sweeps, visit.housekeeping_calls) == (2, 1), "housekeeping runs once, not every pass"
    now[0] += timedelta(days=1, minutes=1)
    asyncio.run(sweep.run_once())
    assert visit.housekeeping_calls == 2


def test_the_sweep_survives_a_failure_and_reports_only_the_error_type() -> None:
    class Failing(_FakeVisit):
        async def sweep_once(self) -> int:
            raise RuntimeError("Asha K knee")

    reported: list[str] = []

    async def on_error(code: str) -> None:
        reported.append(code)
        stop.set()

    stop = asyncio.Event()
    sweep = VisitSweep(Failing(), interval_seconds=0.01, on_error=on_error)  # type: ignore[arg-type]
    asyncio.run(sweep.run_forever(stop))
    assert reported == ["RuntimeError"], "the message (which could hold anything) is never passed on"


def test_visit_sources_never_log_a_name_note_or_contact() -> None:
    for name in ("services/visit.py", "services/visit_sweep.py", "api/visit.py", "push/service.py"):
        source = (ROOT / "backend" / "app" / name).read_text()
        for call in re.findall(r"logger\.\w+\((.*?)\)\n", source, re.S):
            assert not re.search(r"\b(name|note|contact|email|body|age|sex)\b", call.split("error=")[0]), (
                name,
                call,
            )


# ── small helpers ───────────────────────────────────────────────────────────────────────────────
def test_parse_instant_needs_an_offset_and_normalises_to_utc() -> None:
    assert parse_instant("2026-12-01T10:30:00+05:30") == datetime(2026, 12, 1, 5, 0, tzinfo=UTC)
    assert parse_instant("2026-12-01T05:00:00Z") == datetime(2026, 12, 1, 5, 0, tzinfo=UTC)


def test_the_visit_service_is_constructible_without_push() -> None:
    assert VisitService(object(), None)  # type: ignore[arg-type]


def test_the_brief_snapshot_is_deleted_with_the_request_and_with_the_share() -> None:
    assert "request_id uuid primary key references public.appointment_requests (id) on delete cascade" in M5
    revoke = M5.split("create or replace function public.visit_revoke_link", 1)[1].split("$$;", 1)[0]
    assert "delete from public.visit_brief_snapshots" in revoke


def test_the_clinic_brief_needs_membership_a_share_and_a_valid_link() -> None:
    head = M5.split("create or replace function public.visit_clinic_brief", 1)[1].split("$$;", 1)[0]
    assert head.index("clinic_member_role") < head.index("visit_brief_snapshots")
    assert "share_brief is true" in head and "revoked_at is null and l.expires_at > now()" in head


def test_notice_params_hold_only_the_clinic_label_and_the_time() -> None:
    trigger = M5.split("create or replace function app_private.notices_fill_params", 1)[1].split("$$;", 1)[0]
    assert "'clinic', p.label" in trigger and "'at'," in trigger
    assert not re.search(r"\b(name|age|sex|contact|note|reply)\b", trigger.replace("p.label", ""))


def test_only_an_owner_writes_the_profile_and_the_public_read_is_system_only() -> None:
    head = M5.split("create or replace function public.clinic_profile_set", 1)[1].split("$$;", 1)[0]
    assert "v_role <> 'owner'" in head and "clinic_owner_required" in head
    assert "grant execute on function public.partner_profiles_public(uuid[]) to app_system;" in M5


def test_reschedule_locks_the_clinic_before_it_counts_and_excludes_its_own_hold() -> None:
    head = M5.split("create or replace function public.visit_patient_reschedule", 1)[1].split("$$;", 1)[0]
    assert head.index("visit_lock_clinic") < head.index("from public.visit_slots")
    assert "r.id)" in head, "the booking's own hold is not counted against the slot"
