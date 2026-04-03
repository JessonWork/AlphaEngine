"""M1：CI 与文档契约回归（G-02 / G-03 / G-04 的工程证据）。"""
from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]


def test_project_guide_exists_and_root_readme_links_it():
    """全仓梳理与代码地图须有独立文档，且根 README 可发现。"""
    assert (_REPO_ROOT / "docs" / "PROJECT-GUIDE.md").is_file()
    assert (_REPO_ROOT / "docs" / "CODEMAP.md").is_file()
    root_readme = (_REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/PROJECT-GUIDE.md" in root_readme
    assert "docs/CODEMAP.md" in root_readme
    assert "CODEMAP.md" in (_REPO_ROOT / "docs" / "PROJECT-GUIDE.md").read_text(
        encoding="utf-8"
    )


def test_pytest_integration_postgres_script_matches_ci_workflow():
    """PG 集成一键脚本与 CI postgres-integration job 同参。"""
    script = (
        _REPO_ROOT / "scripts" / "pytest-integration-postgres.sh"
    ).read_text(encoding="utf-8")
    assert "tests/integration" in script
    assert "-m postgres" in script
    workflow = (_REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(
        encoding="utf-8"
    )
    assert "tests/integration -m postgres" in workflow


def test_ci_sh_enforces_vite_no_browser_key_for_web_build():
    """G-02：生产 Web 构建在 CI 中强制 `VITE_ENFORCE_NO_BROWSER_KEY=1`。"""
    text = (_REPO_ROOT / "scripts" / "ci.sh").read_text(encoding="utf-8")
    assert "VITE_ENFORCE_NO_BROWSER_KEY=1" in text
    assert 'npm run build' in text


def test_python_package_map_links_contracts_and_gateway():
    """包映射须链到全仓导航，并含契约 README 与 TS Webhook 子路径（002）。"""
    text = (
        _REPO_ROOT / "docs" / "architecture" / "PYTHON-PACKAGE-MAP.md"
    ).read_text(encoding="utf-8")
    assert "PROJECT-GUIDE.md" in text
    assert "CODEMAP.md" in text
    assert "contracts/README.md" in text
    assert "webhook-outbound" in text


def test_architecture_section_9_links_contracts_and_webhook_outbound():
    """ARCHITECTURE 须链到 PROJECT-GUIDE 与 CODEMAP；§9 须链到契约与 TS Webhook 子路径。"""
    text = (
        _REPO_ROOT / "docs" / "architecture" / "ARCHITECTURE.md"
    ).read_text(encoding="utf-8")
    assert "极简视图" in text
    assert "PROJECT-GUIDE.md" in text
    assert "CODEMAP.md" in text
    assert "contracts/README.md" in text
    assert "webhook-outbound" in text


def test_contracts_readme_indexes_openapi_mirror_and_webhook_ts():
    """002：契约目录入口须指向镜像脚本、轻量门禁与 TS Webhook 子路径。"""
    readme = (_REPO_ROOT / "contracts" / "README.md").read_text(encoding="utf-8")
    assert "openapi-ts.yaml" in readme
    assert "check-openapi-mirror.sh" in readme
    assert "webhook-outbound" in readme
    assert "quick-verify.sh" in readme
    assert "npm test" in readme


def test_quick_verify_script_covers_openapi_unit_api_ts_and_web_smoke():
    """002 / DX：`quick-verify` 须保留 OpenAPI 镜像、单元、api-ts 单测与 Web 烟测。"""
    p = _REPO_ROOT / "scripts" / "quick-verify.sh"
    assert p.is_file(), "scripts/quick-verify.sh 须存在"
    text = p.read_text(encoding="utf-8")
    assert "check-openapi-mirror.sh" in text
    assert "pytest tests/unit" in text
    assert 'services/api-ts' in text
    assert "npm test" in text
    assert "playwright test e2e/smoke.spec.ts" in text


def test_harness_scenarios_readme_documents_h1_env():
    """G-03：H-1 门禁环境变量须在场景库 README 可发现。"""
    readme = (
        _REPO_ROOT / "harness" / "assurance" / "scenarios" / "README.md"
    ).read_text(encoding="utf-8")
    assert "SIGNALX_H1_REQUIRE_TRACE_ON_CONFIRM" in readme
    assert "confirm" in readme.lower()


def test_m1_checklist_exists_and_links_health_runbook():
    text = (_REPO_ROOT / "docs" / "operations" / "M1-CHECKLIST.md").read_text(
        encoding="utf-8"
    )
    assert "HEALTH-RUNBOOK.md" in text
    assert "test_health_export_prom_metrics" in text or "health_export_prom" in text
    assert "VERIFY_US1_RUN_PROM_EXPORT" in text
    assert "VERIFY_US1_RUN_EXECUTION_INTENTS_LIST" in text


def test_health_runbook_documents_prom_export_with_verify_us1():
    text = (_REPO_ROOT / "docs" / "operations" / "HEALTH-RUNBOOK.md").read_text(
        encoding="utf-8"
    )
    assert "VERIFY_US1_RUN_PROM_EXPORT" in text
    assert "test_verify_us1_contract" in text
    assert "VERIFY_US1_RUN_STRATEGY_BACKTEST_LIST" in text
    assert "VERIFY_US1_RUN_EXECUTION_INTENTS_LIST" in text


def test_feature_manifest_backtest_path_doc_links_tests():
    p = _REPO_ROOT / "docs" / "architecture" / "FEATURE-MANIFEST-BACKTEST-PATH.md"
    text = p.read_text(encoding="utf-8")
    assert "builtin_feature_registry_dict" in text
    assert "test_v1_backtests_builtin_feature_manifest_hash_aligns_with_registry" in text
    assert "VERIFY_US1_RUN_STRATEGY_BACKTEST_LIST" in text
    assert "VERIFY_US1_RUN_EXECUTION_INTENTS_LIST" in text
