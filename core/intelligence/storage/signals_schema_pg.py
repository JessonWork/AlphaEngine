"""PostgreSQL DDL for init_signals_db (order matters)."""

INIT_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS scored_signals (
        id BIGSERIAL PRIMARY KEY,
        token_address TEXT NOT NULL,
        chain TEXT NOT NULL,
        symbol TEXT,
        chain_score REAL,
        x_score REAL,
        exchange_score REAL,
        total_score REAL,
        tier TEXT,
        chain_signal_json TEXT,
        x_signal_json TEXT,
        on_main_exchanges INTEGER,
        on_secondary_exchanges INTEGER,
        dex_url TEXT,
        scored_at TEXT,
        provenance_json TEXT,
        public_signal_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(token_address, chain)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS pushed_signals (
        token_address TEXT NOT NULL,
        chain TEXT NOT NULL,
        tier TEXT NOT NULL,
        pushed_at TEXT NOT NULL,
        PRIMARY KEY (token_address, chain)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS intelligence_assessments (
        id BIGSERIAL PRIMARY KEY,
        public_assessment_id TEXT,
        subject_type TEXT NOT NULL,
        subject_key TEXT NOT NULL,
        assessment_kind TEXT NOT NULL,
        source_agreement TEXT NOT NULL,
        confidence DOUBLE PRECISION NOT NULL,
        valid_until TIMESTAMPTZ,
        fact_refs_json TEXT NOT NULL,
        payload_json TEXT NOT NULL DEFAULT '{}',
        schema_version INTEGER NOT NULL DEFAULT 1,
        fact_fingerprint TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(subject_key, assessment_kind, fact_fingerprint)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_intelligence_assessments_subject
    ON intelligence_assessments(subject_type, subject_key, created_at DESC)
    """,
    """
    ALTER TABLE scored_signals
    ADD COLUMN IF NOT EXISTS intelligence_assessment_id BIGINT
    """,
    """
    CREATE TABLE IF NOT EXISTS chain_signals (
        id BIGSERIAL PRIMARY KEY,
        scored_signal_id BIGINT NOT NULL,
        schema_version INTEGER NOT NULL DEFAULT 1,
        token_address TEXT NOT NULL,
        chain TEXT NOT NULL,
        symbol TEXT,
        tier TEXT NOT NULL,
        total_score REAL,
        chain_score REAL,
        x_score REAL,
        exchange_score REAL,
        on_main_exchanges INTEGER,
        on_secondary_exchanges INTEGER,
        dex_url TEXT,
        scored_at TEXT,
        emit_reason TEXT,
        public_signal_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_chain_signals_created
    ON chain_signals(created_at DESC)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_chain_signals_scored
    ON chain_signals(scored_signal_id)
    """,
    """
    ALTER TABLE chain_signals
    ADD COLUMN IF NOT EXISTS intelligence_assessment_id BIGINT
    """,
    """
    CREATE TABLE IF NOT EXISTS engine_signals (
        id BIGSERIAL PRIMARY KEY,
        signal_key TEXT NOT NULL UNIQUE,
        kind TEXT NOT NULL,
        merge_key TEXT,
        subject_json TEXT NOT NULL,
        severity_tier TEXT NOT NULL,
        score REAL NOT NULL,
        evidence_json TEXT NOT NULL,
        features_json TEXT,
        schema_version INTEGER NOT NULL DEFAULT 1,
        announcement_id BIGINT,
        exchange_signal_id BIGINT,
        url TEXT NOT NULL,
        public_signal_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    ALTER TABLE engine_signals
    ADD COLUMN IF NOT EXISTS intelligence_assessment_id BIGINT
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS idx_scored_signals_public_id
    ON scored_signals(public_signal_id)
    WHERE public_signal_id IS NOT NULL
      AND LENGTH(TRIM(public_signal_id)) > 0
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS idx_engine_signals_public_id
    ON engine_signals(public_signal_id)
    WHERE public_signal_id IS NOT NULL
      AND LENGTH(TRIM(public_signal_id)) > 0
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS idx_chain_signals_public_id
    ON chain_signals(public_signal_id)
    WHERE public_signal_id IS NOT NULL
      AND LENGTH(TRIM(public_signal_id)) > 0
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_engine_signals_created
    ON engine_signals(created_at DESC)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_engine_signals_kind
    ON engine_signals(kind)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_engine_signals_merge
    ON engine_signals (kind, merge_key)
    """,
    """
    CREATE TABLE IF NOT EXISTS strategies (
        id BIGSERIAL PRIMARY KEY,
        strategy_id TEXT NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        status TEXT NOT NULL DEFAULT 'draft',
        entry_expr TEXT NOT NULL,
        exit_expr TEXT NOT NULL,
        position_size TEXT NOT NULL DEFAULT '1',
        owner_user_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(strategy_id, version)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_strategies_status
    ON strategies(status)
    """,
    """
    CREATE TABLE IF NOT EXISTS backtest_runs (
        id BIGSERIAL PRIMARY KEY,
        strategy_id TEXT NOT NULL,
        strategy_version INTEGER NOT NULL,
        feature_manifest_hash TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'queued',
        metrics_json TEXT,
        error_message TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        finished_at TEXT
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_backtest_runs_strategy
    ON backtest_runs(strategy_id, strategy_version)
    """,
    """
    CREATE TABLE IF NOT EXISTS api_agent_daily (
        key_fp TEXT NOT NULL,
        day_utc TEXT NOT NULL,
        turns INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (key_fp, day_utc)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS execution_intents (
        id BIGSERIAL PRIMARY KEY,
        user_id TEXT NOT NULL,
        exchange TEXT NOT NULL,
        symbol TEXT NOT NULL,
        side TEXT NOT NULL,
        quantity TEXT NOT NULL,
        state TEXT NOT NULL DEFAULT 'draft',
        risk_checks_json TEXT,
        error_message TEXT,
        confirmed_at TEXT,
        dry_run_submit_json TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_execution_intents_user
    ON execution_intents(user_id)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_execution_intents_state
    ON execution_intents(state)
    """,
    """
    ALTER TABLE execution_intents
    ADD COLUMN IF NOT EXISTS dry_run_submit_json TEXT
    """,
    """
    CREATE TABLE IF NOT EXISTS execution_plans (
        id BIGSERIAL PRIMARY KEY,
        intent_id BIGINT NOT NULL UNIQUE,
        plan_json TEXT NOT NULL,
        risk_verdict_json TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_execution_plans_intent
    ON execution_plans(intent_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS os_audit_events (
        id BIGSERIAL PRIMARY KEY,
        run_id TEXT NOT NULL,
        phase TEXT NOT NULL,
        detail TEXT NOT NULL,
        refs_json TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_os_audit_run
    ON os_audit_events(run_id)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_os_audit_created
    ON os_audit_events(created_at DESC)
    """,
    """
    CREATE TABLE IF NOT EXISTS execution_order_legs (
        id BIGSERIAL PRIMARY KEY,
        intent_id BIGINT NOT NULL,
        leg_index INTEGER NOT NULL,
        venue TEXT NOT NULL DEFAULT '',
        order_type TEXT NOT NULL DEFAULT 'limit',
        size DOUBLE PRECISION NOT NULL DEFAULT 0,
        price TEXT,
        state TEXT NOT NULL DEFAULT 'created',
        external_order_id TEXT,
        meta_json TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT,
        UNIQUE(intent_id, leg_index)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_execution_order_legs_intent
    ON execution_order_legs(intent_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS execution_intent_outcomes (
        intent_id BIGINT PRIMARY KEY,
        outcome_json TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS harness_verification_traces (
        id BIGSERIAL PRIMARY KEY,
        trace_kind TEXT NOT NULL,
        intent_id BIGINT,
        feature_manifest_hash TEXT NOT NULL,
        strategy_id TEXT NOT NULL,
        strategy_version INTEGER NOT NULL,
        payload_json TEXT NOT NULL DEFAULT '{}',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_harness_traces_intent
    ON harness_verification_traces(intent_id)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_harness_traces_created
    ON harness_verification_traces(created_at DESC)
    """,
    """
    CREATE TABLE IF NOT EXISTS ingest_runs (
        job_type TEXT NOT NULL,
        idempotency_key TEXT NOT NULL,
        status TEXT NOT NULL,
        attempts INTEGER NOT NULL DEFAULT 0,
        last_error TEXT,
        updated_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP::TEXT),
        PRIMARY KEY (job_type, idempotency_key)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_feedback (
        id BIGSERIAL PRIMARY KEY,
        chat_id BIGINT NOT NULL,
        category TEXT NOT NULL DEFAULT 'general',
        body TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_user_feedback_created
    ON user_feedback(created_at DESC)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_user_feedback_category
    ON user_feedback(category)
    """,
]
