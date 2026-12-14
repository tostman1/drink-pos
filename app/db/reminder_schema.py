"""RL-15 v9 immutable manual NO_LINK, synthetic-only reminder evidence."""

SQL = (
    """CREATE TABLE IF NOT EXISTS reminder_previews (
        preview_id TEXT PRIMARY KEY NOT NULL CHECK(length(preview_id) BETWEEN 1 AND 128 AND instr(preview_id,char(0))=0),
        payload TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS reminder_recipients (
        preview_id TEXT NOT NULL REFERENCES reminder_previews(preview_id),
        member_id INTEGER NOT NULL REFERENCES people(id) CHECK(typeof(member_id)='integer' AND member_id>0),
        payload TEXT NOT NULL,
        PRIMARY KEY(preview_id,member_id)
    )""",
    """CREATE TABLE IF NOT EXISTS reminder_confirmations (
        preview_id TEXT PRIMARY KEY NOT NULL REFERENCES reminder_previews(preview_id),
        operation_id TEXT NOT NULL UNIQUE CHECK(length(operation_id) BETWEEN 1 AND 128 AND instr(operation_id,char(0))=0),
        payload TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS reminder_attempts (
        preview_id TEXT NOT NULL REFERENCES reminder_confirmations(preview_id),
        member_id INTEGER NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('SIMULATED_SUCCESS','SIMULATED_FAILURE','UNKNOWN')),
        payload TEXT NOT NULL,
        PRIMARY KEY(preview_id,member_id),
        FOREIGN KEY(preview_id,member_id) REFERENCES reminder_recipients(preview_id,member_id)
    )""",
    """CREATE TRIGGER IF NOT EXISTS reminder_recipients_sealed BEFORE INSERT ON reminder_recipients
        WHEN EXISTS(SELECT 1 FROM reminder_confirmations WHERE preview_id=NEW.preview_id)
        BEGIN SELECT RAISE(ABORT,'sealed reminder preview'); END""",
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS {table}_{action.lower()} BEFORE {action} ON {table}
        BEGIN SELECT RAISE(ABORT,'immutable reminder evidence'); END"""
        for table in ("reminder_previews", "reminder_recipients", "reminder_confirmations", "reminder_attempts")
        for action in ("UPDATE", "DELETE")
    ),
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS {table}_replace BEFORE INSERT ON {table}
        WHEN EXISTS(SELECT 1 FROM {table} WHERE {condition})
        BEGIN SELECT RAISE(ABORT,'immutable reminder identity'); END"""
        for table, condition in (
            ("reminder_previews", "preview_id=NEW.preview_id"),
            ("reminder_recipients", "preview_id=NEW.preview_id AND member_id=NEW.member_id"),
            ("reminder_confirmations", "preview_id=NEW.preview_id OR operation_id=NEW.operation_id"),
            ("reminder_attempts", "preview_id=NEW.preview_id AND member_id=NEW.member_id"),
        )
    ),
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
