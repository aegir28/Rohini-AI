"""The data-rights migration, read as text (no database): it must cover every table that holds a person's data, in the
export AND in the deletion, and follow the repository's SECURITY DEFINER pattern. A new table with a user column that
is in neither the export, the cascade chain, nor the explicit lists below makes this test fail, on purpose."""

import re
from pathlib import Path

ROOT = Path(__file__).parents[3]
MIGRATIONS_DIR = ROOT / "supabase" / "migrations"
NAME = "20261128000001_data_rights"
SQL = (MIGRATIONS_DIR / f"{NAME}.sql").read_text(encoding="utf-8")
ROLLBACK = (ROOT / "supabase" / "rollback" / f"{NAME}.down.sql").read_text(encoding="utf-8")

USER_COLUMNS = (
    "owner_user_id",
    "user_id",
    "patient_user_id",
    "applicant_user_id",
    "reporter_user_id",
    "rater_user_id",
    "reviewer_user_id",
    "actor_user_id",
    "account_id",
)

# Tables with a user column that the export deliberately does not list, and why.
EXPORT_EXEMPT = {
    "audit_logs": "exported as a content-free 'activity_log' with action, time and type only",
    "push_devices": "exported as 'notice_devices' without the phone token",
    "registry_reviews": "an administrator's professional review record, not the person's own data",
    "partner_members": "exported as clinic_memberships",
    # 20261201000002: the export holds the person's own data, not the internal pipeline workings (docs/v2/data-export-scope.md,
    # an owner / legal decision). analysis_artifacts is still exported, but only the patient-visible report kinds.
    "workflow_runs": "internal run records (stage names, timings); not exported by decision, erased with the account",
    "workflow_steps": "internal step lists; not exported by decision, erased with the account",
    "model_usage": "which model and provider handled a call; internal, not exported by decision, erased with the account",
}

# Tables with a user column that are not removed by the cascade from auth.users, and what happens to them.
NOT_CASCADED = {
    "audit_logs": "retained: append-only, ids and codes only (receipt: audit_log)",
    "registry_reviews": "retained: an administrator's professional review record",
    "report_downloads": "erased by account_erase_prepare",
    "error_reports": "erased by account_erase_prepare",
    "sample_ratings": "erased by account_erase_prepare",
}


def _all_migrations() -> dict[str, str]:
    out = {}
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        text = re.sub(r"--[^\n]*", "", path.read_text(encoding="utf-8"))
        out[path.name] = text
    return out


def _tables() -> dict[str, str]:
    tables: dict[str, str] = {}
    for text in _all_migrations().values():
        for match in re.finditer(
            r"create table (?:if not exists )?public\.(\w+)\s*\((.*?)\n\);", text, re.S | re.I
        ):
            tables[match.group(1)] = match.group(2)
    return tables


def _user_tables() -> set[str]:
    pattern = re.compile(rf"^\s*(?:{'|'.join(USER_COLUMNS)})\s+uuid", re.M)
    return {name for name, body in _tables().items() if pattern.search(body)}


def _cascades_to_user(table: str, tables: dict[str, str], seen: tuple[str, ...] = ()) -> bool:
    if table in seen:
        return False
    for ref, action in re.findall(
        r"references\s+([\w.]+)\s*(?:\([^)]*\))?\s*(?:on delete (cascade|set null|restrict|no action))?",
        tables.get(table, ""),
        re.I,
    ):
        if action.lower() != "cascade":
            continue
        if ref == "auth.users":
            return True
        name = ref.removeprefix("public.")
        if name in tables and _cascades_to_user(name, tables, (*seen, table)):
            return True
    return False


def _function_body(name: str) -> str:
    """The NEWEST definition of the function: this migration's, or a later migration that replaces it (the 2.0
    foundation adds the consent, progress and counter blocks to the export)."""
    bodies = []
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        if path.stem < NAME:
            continue
        text = path.read_text(encoding="utf-8")
        bodies += [
            m.group(0) for m in re.finditer(rf"function public\.{name}\(.*?\n(?:end \$\$;|\$\$;)", text, re.S)
        ]
    assert bodies, name
    return bodies[-1]


def test_the_migration_is_new_and_has_a_rollback() -> None:
    names = sorted(p.stem for p in MIGRATIONS_DIR.glob("*.sql"))
    assert names[names.index(NAME) - 1] < NAME  # sorts after its predecessor
    assert ROLLBACK.count("drop function") == 7 and "drop table if exists public.support_tickets" in ROLLBACK
    assert "account_erase_prepare" in ROLLBACK  # the previous body is restored


def test_every_table_that_holds_a_persons_data_is_in_the_export() -> None:
    export = _function_body("export_my_data")
    missing = [
        t
        for t in sorted(_user_tables())
        if t not in EXPORT_EXEMPT and not re.search(rf"from public\.{t} t", export)
    ]
    assert missing == [], f"add these to export_my_data() or to EXPORT_EXEMPT with a reason: {missing}"
    for name, why in EXPORT_EXEMPT.items():
        assert why and name in _tables()


def test_the_export_selects_only_by_the_callers_own_id() -> None:
    export = _function_body("export_my_data")
    blocks = re.findall(r"from public\.(\w+) (\w) where (.+?)\)", export)
    assert len(blocks) >= 35
    for table, alias, condition in blocks:
        assert re.search(rf"{alias}\.\w*user_id = v_owner|{alias}\.account_id = v_owner", condition), table
    assert "v_owner uuid := auth.uid()" in export and "not signed in" in export
    # no parameter: nobody can ask for someone else's export
    assert "export_my_data() returns jsonb" in export
    # secrets are not exported
    assert "- 'token_hash'" in export and "t.token," not in export and "t.token " not in export


def test_every_table_with_a_user_column_is_erased_kept_on_purpose_or_cascaded() -> None:
    tables = _tables()
    erase = _function_body("account_erase_prepare")
    unexplained = []
    for table in sorted(_user_tables()):
        if _cascades_to_user(table, tables):
            continue
        if table in NOT_CASCADED:
            if NOT_CASCADED[table].startswith("erased"):
                assert f"delete from public.{table}" in erase, table
            continue
        unexplained.append(table)
    assert unexplained == [], f"neither cascaded nor handled in account_erase_prepare: {unexplained}"


def test_the_new_ticket_table_goes_with_the_account() -> None:
    assert re.search(r"owner_user_id uuid not null references auth\.users \(id\) on delete cascade", SQL)
    assert _cascades_to_user("support_tickets", _tables())


def test_paid_orders_are_still_anonymised_and_the_lock_is_kept() -> None:
    erase = _function_body("account_erase_prepare")
    assert "insert into public.account_erasure_orders" in erase and "on conflict" in erase
    assert "pg_advisory_xact_lock" in erase
    # the owner id is not copied into the retained table
    assert (
        "owner_user_id" not in erase.split("insert into public.account_erasure_orders")[1].split("select")[0]
    )


def test_security_definer_pattern() -> None:
    functions = re.findall(r"create or replace function public\.(\w+)\(", SQL)
    assert len(functions) == 8
    for name in functions:
        body = _function_body(name)
        assert "security definer set search_path = ''" in body, name
        assert "public." in body
    # the table has RLS forced and no grant to any API role
    assert "alter table public.support_tickets enable row level security" in SQL
    assert "alter table public.support_tickets force row level security" in SQL
    assert "revoke all on public.support_tickets from public, anon, authenticated, service_role" in SQL
    assert not re.search(r"grant (select|insert|update|delete)[^;]*support_tickets", SQL)
    # the administrator's functions are app_system only; the person's run as the person
    admin_grant = re.search(
        r"grant execute on function public\.admin_support_ticket_list.*? to (\w+);", SQL, re.S
    )
    assert admin_grant and admin_grant.group(1) == "app_system"
    person_grant = re.search(
        r"grant execute on function\s+public\.support_ticket_create.*? to authenticated;", SQL, re.S
    )
    assert (
        person_grant
        and "admin_" not in person_grant.group(0)
        and "account_erase" not in person_grant.group(0)
    )
    for name in ("admin_support_ticket_list", "admin_support_ticket_set"):
        assert "auth.uid()" not in _function_body(name)
    for name in ("export_my_data", "my_data_counts", "consent_withdraw_all", "support_ticket_create"):
        assert "auth.uid()" in _function_body(name)


def test_tickets_cannot_be_flooded_or_pointed_at_someone_elses_case() -> None:
    create = _function_body("support_ticket_create")
    assert "c.owner_user_id = v_owner" in create  # a case that is not the caller's is refused
    assert ">= 5" in create and ">= 20" in create and "PT003" in create


def test_withdrawing_consent_revokes_links_removes_phones_and_clears_the_stored_number() -> None:
    body = _function_body("consent_withdraw_all")
    for fragment in (
        "update public.case_share_links set revoked_at = now()",
        "delete from public.push_devices",
        "phone = null",
        "consent_at = null",
        "update public.profiles set consented_at = null, consent_version = null",
    ):
        assert fragment in body, fragment
    assert "delete from public.cases" not in body  # deleting a case is the separate, deliberate action
    assert body.count("where owner_user_id = v_owner") + body.count("where patient_user_id = v_owner") >= 3


def test_the_ticket_text_never_reaches_the_audit_log() -> None:
    # the audit metadata check forbids these keys; the service writes only a scope or a status code
    service = (ROOT / "backend" / "app" / "services" / "data_rights.py").read_text(encoding="utf-8")
    for call in re.findall(r"metadata=\{(.*?)\}", service):
        assert "message" not in call and "text" not in call and "note" not in call


# ── 20261201000002: the export without the internal workings ─────────────────────────────────────
FOLLOWUPS = (MIGRATIONS_DIR / "20261201000002_v2_security_followups.sql").read_text(encoding="utf-8")


def test_the_export_leaves_out_the_internal_workings_but_keeps_the_persons_own_data() -> None:
    export = _function_body("export_my_data")
    for gone in ("workflow_runs", "workflow_steps", "model_usage"):
        assert f"public.{gone}" not in export, gone
    assert "'analysis_runs'" not in export and "'analysis_steps'" not in export and "'ai_usage'" not in export
    # artifacts: an allow-list of the patient-visible kinds, never the whole table
    artifacts = re.search(r"from public\.analysis_artifacts t where ([^)]*\))", export)
    assert artifacts and "t.kind in ('case_report', 'report', 'questions')" in artifacts.group(1)
    for kept in (
        "profiles",
        "people",
        "cases",
        "documents",
        "case_chat_messages",
        "case_chat_allowance",
        "consent_records",
        "credit_ledger",
        "credit_orders",
        "analysis_events",
    ):
        assert f"from public.{kept} t" in export, kept
    assert "'not_included'" in export


def test_the_follow_up_limit_is_capped_in_the_database_and_the_run_must_be_the_cases_own() -> None:
    start = FOLLOWUPS.index("create or replace function public.chat_allowance_take(")
    body = FOLLOWUPS[start : FOLLOWUPS.index("end $$;", start)]
    assert "least(greatest(coalesce(p_limit, 20), 1), 20)" in body and "v_used >= v_limit" in body
    assert (
        "r.definition = 'case_analysis'" in body and "r.case_id = p_case" in body
    )  # the run must be the case's own
    assert (
        "grant execute on function public.chat_allowance_take(uuid, uuid, integer) to authenticated"
        in FOLLOWUPS
    )


def test_the_followups_migration_has_a_rollback_and_never_touches_applied_history() -> None:
    down = (ROOT / "supabase" / "rollback" / "20261201000002_v2_security_followups.down.sql").read_text(
        encoding="utf-8"
    )
    assert "chat_allowance_take(p_case uuid, p_run uuid, p_limit integer)" in down and "v_limit" not in down
    assert "'analysis_steps'" in down  # the full export comes back
    for ops in ("v2_foundation_preflight.sql", "v2_foundation_backfill_profiles.sql"):
        assert (ROOT / "supabase" / "ops" / ops).exists()
