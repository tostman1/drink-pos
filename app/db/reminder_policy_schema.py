"""DP-044 v12 additive immutable private SYNTHETIC policy evidence."""

TABLES = (
    "reminder_policy_events",
    "reminder_permission_events",
    "reminder_proposal_metadata",
    "reminder_schedule_slots",
)
SQL = (
    """CREATE TABLE IF NOT EXISTS reminder_policy_events (
        revision INTEGER PRIMARY KEY CHECK(typeof(revision)='integer' AND revision>0),
        operation_id TEXT NOT NULL UNIQUE, payload TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS reminder_permission_events (
        revision INTEGER PRIMARY KEY CHECK(typeof(revision)='integer' AND revision>0),
        member_id INTEGER NOT NULL REFERENCES people(id),
        operation_id TEXT NOT NULL UNIQUE, payload TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS reminder_proposal_metadata (
        preview_id TEXT PRIMARY KEY REFERENCES reminder_previews(preview_id), payload TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS reminder_schedule_slots (
        slot_key TEXT PRIMARY KEY NOT NULL, payload TEXT NOT NULL
    )""",
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS {table}_{action.lower()} BEFORE {action} ON {table}
        BEGIN SELECT RAISE(ABORT,'immutable reminder policy evidence'); END"""
        for table in TABLES
        for action in ("UPDATE", "DELETE")
    ),
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS {table}_replace BEFORE INSERT ON {table}
        WHEN EXISTS(SELECT 1 FROM {table} WHERE {key}=NEW.{key})
        BEGIN SELECT RAISE(ABORT,'immutable reminder policy identity'); END"""
        for table, key in zip(TABLES, ("operation_id", "operation_id", "preview_id", "slot_key"))
    ),
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
