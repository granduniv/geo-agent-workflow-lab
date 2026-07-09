from geo_collector.writers.feishu_cli_writer import FeishuCliWriter


class DummySettings:
    feishu_cli_bin = "missing-lark-cli"
    feishu_base_token = "base"
    feishu_table_id = "table"


def test_list_pending_question_tasks_from_matrix(monkeypatch):
    writer = FeishuCliWriter(DummySettings())

    def fake_list_records(*, fields, offset, limit):
        return {
            "data": [
                ["", "待测试", "豆包", "默认", "已开启联网/搜索", "真实问题"],
                ["", "已测试", "豆包", "默认", "默认", "旧问题"],
            ],
            "fields": fields,
            "record_id_list": ["rec1", "rec2"],
            "has_more": False,
            "total": 2,
        }

    monkeypatch.setattr(writer, "_list_records", fake_list_records)

    tasks = writer.list_pending_question_tasks(["doubao"])

    assert len(tasks) == 1
    assert tasks[0].record_id == "rec1"
    assert tasks[0].provider == "doubao"
    assert tasks[0].question == "真实问题"
    assert tasks[0].network_mode == "开启联网"


def test_list_pending_question_tasks_filters_provider(monkeypatch):
    writer = FeishuCliWriter(DummySettings())

    def fake_list_records(*, fields, offset, limit):
        return {
            "data": [
                ["", "待测试", "DeepSeek", "默认", "默认", "跳过"],
                ["", "待测试", "豆包", "默认", "默认", "保留"],
            ],
            "fields": fields,
            "record_id_list": ["rec1", "rec2"],
            "has_more": False,
            "total": 2,
        }

    monkeypatch.setattr(writer, "_list_records", fake_list_records)

    tasks = writer.list_pending_question_tasks(["doubao"])

    assert len(tasks) == 1
    assert tasks[0].record_id == "rec2"
    assert tasks[0].question == "保留"
