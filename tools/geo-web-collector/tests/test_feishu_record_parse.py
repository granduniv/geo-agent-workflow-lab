from geo_collector.writers.feishu_cli_writer import _record_rows


def test_record_rows_supports_lark_cli_matrix_json():
    data = {
        "data": [["job-1"]],
        "fields": ["测试任务ID"],
        "record_id_list": ["rec1"],
    }

    assert _record_rows(data) == [("rec1", {"测试任务ID": "job-1"})]
