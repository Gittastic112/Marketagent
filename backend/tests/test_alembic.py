from pathlib import Path

from app.services.runtime_readiness import EXPECTED_MIGRATION_HEAD


def test_source_job_counter_repairs_older_installations_and_preserves_recorded_retries():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from alembic.script import ScriptDirectory

    revision = ScriptDirectory(str(Path(__file__).resolve().parents[1] / "alembic")).get_revision("ad04jobcount")
    with sa.create_engine("sqlite://").begin() as connection:
        connection.exec_driver_sql("CREATE TABLE source_jobs (id INTEGER PRIMARY KEY, checkpoint_document_id INTEGER)")
        connection.exec_driver_sql("INSERT INTO source_jobs VALUES (1, NULL), (2, 42)")
        counts = "SELECT finalization_attempts FROM source_jobs ORDER BY id"
        with Operations.context(MigrationContext.configure(connection)):
            revision.module.upgrade()
            assert connection.exec_driver_sql(counts).scalars().all() == [0, 1]
            connection.exec_driver_sql("UPDATE source_jobs SET finalization_attempts = 3 WHERE id = 2")
            revision.module.upgrade()
            revision.module.downgrade()
            assert connection.exec_driver_sql(counts).scalars().all() == [0, 3]


def test_alembic_migrations_contain_core_tables_and_company_fields() -> None:
    versions_dir = Path(__file__).resolve().parents[1] / "alembic" / "versions"
    migration_text = "\n".join(path.read_text(encoding="utf-8") for path in versions_dir.glob("*.py"))

    for table_name in [
        "companies",
        "sources",
        "raw_documents",
        "events",
        "alerts",
        "thesis_notes",
        "daily_briefs",
        "document_assets",
        "processing_runs",
        "portfolios",
        "portfolio_holdings",
        "portfolio_transactions",
        "portfolio_cash_balances",
        "portfolio_snapshots",
    ]:
        assert "create_table" in migration_text
        assert f'"{table_name}"' in migration_text or f"'{table_name}'" in migration_text

    for company_field in [
        "country",
        "region",
        "currency",
        "asset_type",
        "security_type",
        "market_cap_category",
        "is_etf",
        "etf_provider",
    ]:
        assert f'"{company_field}"' in migration_text or f"'{company_field}'" in migration_text

    for dataset_version_field in [
        "source_sha256",
        "source_byte_size",
        "source_as_of",
        "date_confidence",
        "canonical_source_path",
        "import_kind",
        "is_active",
        "superseded_at",
        "row_count",
        "rd_adjusted_roe",
        "number_of_firms",
        "fcfe_before_debt",
        "fcfe_after_debt",
    ]:
        assert (
            f'"{dataset_version_field}"' in migration_text
            or f"'{dataset_version_field}'" in migration_text
        )

    volatility_migration = (
        versions_dir / "m9m9m9m9m9m9_add_volatility_dataset_version.py"
    )
    assert volatility_migration.is_file()
    volatility_text = volatility_migration.read_text(encoding="utf-8")
    assert 'down_revision = "l8l8l8l8l8l8"' in volatility_text
    assert '"industry_volatility_benchmarks"' in volatility_text
    assert '"dataset_file_id"' in volatility_text
    assert '"damodaran_dataset_files"' in volatility_text
    assert '["id"]' in volatility_text

    current_head = versions_dir / "o6o6o6o6o6o6_add_peer_review_diagnostic_receipts.py"
    assert current_head.is_file()
    current_head_text = current_head.read_text(encoding="utf-8")
    assert 'revision: str = "o6o6o6o6o6o6"' in current_head_text
    assert 'down_revision: str | None = "n5n5n5n5n5n5"' in current_head_text
    assert '"review_diagnostics_sha256"' in current_head_text
    assert '"review_warning_codes_json"' in current_head_text
    assert '"review_diagnostics_as_of"' in current_head_text
    assert '"peer_valuation_set_revisions"' in current_head_text
    evaluation_head = (versions_dir / "p7p7p7p7p7p7_add_owned_evaluation_reports.py").read_text()
    assert 'revision: str = "p7p7p7p7p7p7"' in evaluation_head
    assert 'down_revision: str | None = "o6o6o6o6o6o6"' in evaluation_head
    assert '"report_json"' in evaluation_head
    assert '"user_id"' in evaluation_head
    source_head = (versions_dir / "q8q8q8q8q8q8_add_private_brief_sources.py").read_text()
    assert 'revision = "q8q8q8q8q8q8"' in source_head
    assert 'down_revision = "p7p7p7p7p7p7"' in source_head
    assert '"uq_brief_source_owner_content"' in source_head
    assert '"pdf_bytes"' in source_head
    lifecycle_head = (versions_dir / "r9r9r9r9r9r9_add_brief_source_lifecycle.py").read_text()
    assert 'revision = "r9r9r9r9r9r9"' in lifecycle_head
    assert 'down_revision = "q8q8q8q8q8q8"' in lifecycle_head
    assert '"archived_at"' in lifecycle_head and '"lifecycle_version"' in lifecycle_head
    review_head = (versions_dir / "s1s1s1s1s1s1_add_brief_comparison_reviews.py").read_text()
    assert 'revision = "s1s1s1s1s1s1"' in review_head
    assert 'down_revision = "r9r9r9r9r9r9"' in review_head
    assert '"brief_comparison_reviews"' in review_head
    assert '"uq_brief_review_scope_version"' in review_head
    calendar_head = (versions_dir / "t2t2t2t2t2t2_allow_unknown_projection_calendar_year.py").read_text()
    assert 'revision = "t2t2t2t2t2t2"' in calendar_head
    assert 'down_revision = "s1s1s1s1s1s1"' in calendar_head
    assert '"dcf_projection_years"' in calendar_head
    assert '"calendar_year"' in calendar_head
    assert "nullable=True" in calendar_head
    from alembic.script import ScriptDirectory

    scripts = ScriptDirectory(str(versions_dir.parent))
    assert scripts.get_heads() == [EXPECTED_MIGRATION_HEAD]
    chain = list(scripts.walk_revisions())
    assert [(item.revision, item.down_revision) for item in chain[:16]] == [
        ("al12cases", "ak11workspace"),
        ("ak11workspace", "aj10workers"),
        ("aj10workers", "ai09relevance"),
        ("ai09relevance", "ah08close"),
        ("ah08close", "ag07earnings"),
        ("ag07earnings", "af06receipts"),
        ("af06receipts", "ae05reviewpos"),
        ("ae05reviewpos", "ad04jobcount"),
        ("ad04jobcount", "ac03lists"),
        ("ac03lists", "ab02transcript"),
        ("ab02transcript", "aa01periodv2"),
        ("aa01periodv2", "z8z8z8z8z8z8"),
        ("z8z8z8z8z8z8", "y7y7y7y7y7y7"),
        ("y7y7y7y7y7y7", "x6x6x6x6x6x6"),
        ("x6x6x6x6x6x6", "w5w5w5w5w5w5"),
        ("w5w5w5w5w5w5", "v4v4v4v4v4v4"),
    ]
