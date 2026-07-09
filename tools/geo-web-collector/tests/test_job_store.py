from geo_collector.core.job_store import JobStore
from geo_collector.core.time import now_local
from geo_collector.models import CollectedResult


def test_job_unique_key_includes_model(tmp_path):
    store = JobStore(tmp_path / "test.sqlite")

    job_a = store.upsert_job(
        question="问题",
        provider="doubao",
        app_name="豆包",
        model="默认",
        network_mode="默认",
    )
    job_b = store.upsert_job(
        question="问题",
        provider="doubao",
        app_name="豆包",
        model="思考",
        network_mode="默认",
    )
    job_c = store.upsert_job(
        question="问题",
        provider="doubao",
        app_name="豆包",
        model="默认",
        network_mode="默认",
    )

    assert job_a.id != job_b.id
    assert job_a.id == job_c.id


def test_job_unique_key_includes_channel_round_and_batch(tmp_path):
    store = JobStore(tmp_path / "test.sqlite")

    base = {
        "question": "同一个问题",
        "provider": "ark_doubao_app",
        "app_name": "豆包",
        "model": "doubao-seed-2-0-lite-260428",
        "network_mode": "已开启联网/搜索",
        "question_id": "q-001",
        "batch_id": "batch-a",
    }
    round_1 = store.upsert_job(**base, channel="ark_doubao_app", sample_round=1)
    round_2 = store.upsert_job(**base, channel="ark_doubao_app", sample_round=2)
    web = store.upsert_job(
        **{
            **base,
            "provider": "doubao",
            "model": "默认",
            "network_mode": "默认",
        },
        channel="doubao_web",
        sample_round=1,
    )
    repeat = store.upsert_job(**base, channel="ark_doubao_app", sample_round=1)

    assert round_1.id != round_2.id
    assert round_1.id != web.id
    assert round_1.id == repeat.id


def test_save_result_persists_reference_identity_metadata(tmp_path):
    store = JobStore(tmp_path / "test.sqlite")
    job = store.upsert_job(
        question="问题",
        provider="doubao",
        app_name="豆包",
        model="默认",
        network_mode="默认",
    )
    result = CollectedResult(
        job_id=job.id,
        question_time=now_local(),
        app_name="豆包",
        provider="doubao",
        question="问题",
        answer="答案",
        reference_source="network",
        conversation_id="38428113388156674",
        answer_message_id="message-1",
        artifact_dir=str(tmp_path),
    )

    store.save_result(result)

    row = store.list_results()[0]
    assert row["reference_source"] == "network"
    assert row["conversation_id"] == "38428113388156674"
    assert row["answer_message_id"] == "message-1"
