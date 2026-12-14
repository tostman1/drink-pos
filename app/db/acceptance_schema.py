"""RL-08 additive v7: independent immutable intent and observation evidence."""

SQL = (
    """CREATE TABLE IF NOT EXISTS acceptance_operations (
        operation_id TEXT PRIMARY KEY NOT NULL CHECK(length(operation_id) BETWEEN 1 AND 128 AND instr(operation_id,char(0))=0),
        version INTEGER NOT NULL CHECK(version=1),
        config_revision TEXT NOT NULL CHECK(length(trim(config_revision)) BETWEEN 1 AND 128),
        provider TEXT NOT NULL CHECK(length(trim(provider)) BETWEEN 1 AND 128),
        merchant_code TEXT NOT NULL CHECK(length(trim(merchant_code)) BETWEEN 1 AND 128),
        reader_id TEXT NOT NULL CHECK(length(trim(reader_id)) BETWEEN 1 AND 128),
        kind TEXT NOT NULL CHECK(kind IN ('success','cancellation','timeout')),
        amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND amount_cents=100),
        currency TEXT NOT NULL CHECK(currency='EUR'),
        synthetic INTEGER NOT NULL CHECK(synthetic IN (0,1)),
        created_at TEXT NOT NULL,
        payload TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS acceptance_observations (
        observation_id TEXT PRIMARY KEY NOT NULL CHECK(length(observation_id) BETWEEN 1 AND 128 AND instr(observation_id,char(0))=0),
        operation_id TEXT NOT NULL REFERENCES acceptance_operations(operation_id),
        version INTEGER NOT NULL CHECK(version=1),
        sequence INTEGER NOT NULL CHECK(typeof(sequence)='integer' AND sequence>0),
        outcome TEXT NOT NULL CHECK(outcome IN ('success','cancellation','terminate_ack','unknown')),
        amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND ((outcome='success' AND amount_cents=100) OR (outcome<>'success' AND amount_cents=0))),
        currency TEXT NOT NULL CHECK(currency='EUR'),
        provider_transaction_ref TEXT NOT NULL CHECK(length(provider_transaction_ref)<=128 AND instr(provider_transaction_ref,char(0))=0 AND provider_transaction_ref NOT GLOB '*[^!-~]*' AND (outcome<>'success' OR length(provider_transaction_ref)>0)),
        holds_preserved INTEGER NOT NULL CHECK(holds_preserved IN (0,1)),
        observed_at TEXT NOT NULL,
        payload TEXT NOT NULL,
        UNIQUE(operation_id,sequence)
    )""",
    """CREATE TRIGGER IF NOT EXISTS acceptance_observation_validate BEFORE INSERT ON acceptance_observations BEGIN
        SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM acceptance_operations WHERE operation_id=NEW.operation_id)
            OR NEW.sequence<>(SELECT coalesce(max(sequence),0)+1 FROM acceptance_observations WHERE operation_id=NEW.operation_id)
            THEN RAISE(ABORT,'acceptance observation ownership/sequence') END;
        SELECT CASE WHEN EXISTS(SELECT 1 FROM acceptance_observations WHERE operation_id=NEW.operation_id AND outcome IN ('success','cancellation'))
            THEN RAISE(ABORT,'acceptance definitive evidence immutable') END;
        SELECT CASE WHEN length(NEW.provider_transaction_ref)>0 AND EXISTS(
            SELECT 1 FROM acceptance_observations o JOIN acceptance_operations a ON a.operation_id=o.operation_id
            JOIN acceptance_operations b ON b.operation_id=NEW.operation_id
            WHERE o.operation_id<>NEW.operation_id AND a.synthetic=b.synthetic AND a.provider=b.provider
            AND a.merchant_code=b.merchant_code AND o.provider_transaction_ref=NEW.provider_transaction_ref)
            THEN RAISE(ABORT,'acceptance provider receipt reused') END;
        SELECT CASE WHEN EXISTS(SELECT 1 FROM acceptance_observations WHERE operation_id=NEW.operation_id
            AND length(provider_transaction_ref)>0 AND length(NEW.provider_transaction_ref)>0
            AND provider_transaction_ref<>NEW.provider_transaction_ref)
            THEN RAISE(ABORT,'acceptance provider receipt mismatch') END;
    END""",
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS {table}_{action.lower()} BEFORE {action} ON {table}
        BEGIN SELECT RAISE(ABORT,'immutable acceptance evidence'); END"""
        for table in ("acceptance_operations", "acceptance_observations")
        for action in ("UPDATE", "DELETE")
    ),
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS {table}_replace BEFORE INSERT ON {table}
        WHEN EXISTS(SELECT 1 FROM {table} WHERE {key}=NEW.{key})
        BEGIN SELECT RAISE(ABORT,'immutable acceptance identity'); END"""
        for table, key in (("acceptance_operations", "operation_id"), ("acceptance_observations", "observation_id"))
    ),
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
