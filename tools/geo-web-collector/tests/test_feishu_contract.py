from geo_collector.writers.feishu_cli_writer import FeishuCliWriter, REQUIRED_FIELDS


class DummySettings:
    feishu_cli_bin = "missing-lark-cli"
    feishu_base_token = "base"
    feishu_table_id = "table"


def test_table_contract_status_reports_missing_required(monkeypatch):
    writer = FeishuCliWriter(DummySettings())
    monkeypatch.setattr(writer, "list_fields", lambda: [{"name": "测试任务ID"}])

    status = writer.table_contract_status()

    assert status["ok"] is False
    assert set(status["missing_required"]) == REQUIRED_FIELDS - {"测试任务ID"}


def test_table_contract_status_ok(monkeypatch):
    writer = FeishuCliWriter(DummySettings())
    monkeypatch.setattr(writer, "list_fields", lambda: [{"name": name} for name in REQUIRED_FIELDS])

    status = writer.table_contract_status()

    assert status["ok"] is True
    assert status["marker_field"] == "测试任务ID"
