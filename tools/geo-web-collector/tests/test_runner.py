import pytest

from geo_collector.config import Settings
from geo_collector.core.time import now_local
from geo_collector.core.runner import Runner
from geo_collector.models import CollectedResult
from geo_collector.writers.feishu_cli_writer import FeishuQuestionTask


@pytest.mark.asyncio
async def test_stub_runner_writes_artifacts(tmp_path):
    settings = Settings(
        project_root=tmp_path,
        runs_dir=tmp_path / "runs",
        profiles_dir=tmp_path / "profiles",
        db_path=tmp_path / "runs" / "test.sqlite",
        results_path=tmp_path / "runs" / "results.jsonl",
        feishu_cli_bin="missing-lark-cli",
        provider_delay_min=0,
        provider_delay_max=0,
    )
    runner = Runner(settings)

    result = await runner.ask(
        provider_id="stub",
        question="什么是 GEO？",
        write_feishu=True,
    )

    assert result.answer
    assert (tmp_path / "runs" / "results.jsonl").exists()
    assert (tmp_path / "runs" / "stub").exists()
    rows = runner.store.list_results()
    assert rows[0]["feishu_status"] == "pending"


@pytest.mark.asyncio
async def test_run_feishu_reuses_provider_window(tmp_path, monkeypatch):
    settings = Settings(
        project_root=tmp_path,
        runs_dir=tmp_path / "runs",
        profiles_dir=tmp_path / "profiles",
        db_path=tmp_path / "runs" / "test.sqlite",
        results_path=tmp_path / "runs" / "results.jsonl",
        feishu_cli_bin="missing-lark-cli",
        provider_delay_min=0,
        provider_delay_max=0,
    )
    fake_provider = FakeProvider()

    def fake_create_provider(provider_id, settings):
        assert provider_id == "fake"
        return fake_provider

    monkeypatch.setattr("geo_collector.core.runner.create_provider", fake_create_provider)
    runner = Runner(settings)
    monkeypatch.setattr(
        runner.feishu_writer,
        "list_pending_question_tasks",
        lambda providers, limit=None: [
            FeishuQuestionTask("rec1", "问题 1", "fake", "默认", "默认"),
            FeishuQuestionTask("rec2", "问题 2", "fake", "默认", "默认"),
        ],
    )

    results = await runner.run_feishu(["fake"], write_feishu=False)

    assert len(results) == 2
    assert fake_provider.open_count == 1
    assert fake_provider.close_count == 1
    assert fake_provider.new_chat_count == 2


@pytest.mark.asyncio
async def test_run_feishu_rejects_question_echo_answer(tmp_path, monkeypatch):
    settings = Settings(
        project_root=tmp_path,
        runs_dir=tmp_path / "runs",
        profiles_dir=tmp_path / "profiles",
        db_path=tmp_path / "runs" / "test.sqlite",
        results_path=tmp_path / "runs" / "results.jsonl",
        feishu_cli_bin="missing-lark-cli",
        provider_delay_min=0,
        provider_delay_max=0,
    )
    fake_provider = FakeEchoProvider()

    monkeypatch.setattr("geo_collector.core.runner.create_provider", lambda *_: fake_provider)
    runner = Runner(settings)
    monkeypatch.setattr(
        runner.feishu_writer,
        "list_pending_question_tasks",
        lambda providers, limit=None: [
            FeishuQuestionTask("rec1", "问题 1", "fake", "默认", "默认"),
        ],
    )

    with pytest.raises(RuntimeError, match="未生成有效答案"):
        await runner.run_feishu(["fake"], write_feishu=True)

    jobs = runner.store.list_jobs(provider="fake")
    assert jobs[0].status == "failed"
    assert runner.store.list_results() == []


def test_skip_unsafe_doubao_dom_repair_without_identity_or_network_body(tmp_path):
    result = CollectedResult(
        job_id="job-1",
        question_time=now_local(),
        app_name="豆包",
        provider="doubao",
        question="Example City全屋定制选什么板材更环保？",
        answer="答案",
        artifact_dir=str(tmp_path),
    )

    assert Runner._should_skip_unsafe_doubao_dom_repair(result, tmp_path, "<html></html>")
    assert (tmp_path / "repair_references_skipped.txt").exists()


def test_allow_doubao_dom_repair_when_conversation_id_matches(tmp_path):
    result = CollectedResult(
        job_id="job-1",
        question_time=now_local(),
        app_name="豆包",
        provider="doubao",
        question="Example City全屋定制选什么板材更环保？",
        answer="答案",
        conversation_id="38428113388156674",
        artifact_dir=str(tmp_path),
    )

    assert not Runner._should_skip_unsafe_doubao_dom_repair(
        result,
        tmp_path,
        '<html><a href="/chat/38428113388156674">会话</a></html>',
    )
    assert not (tmp_path / "repair_references_skipped.txt").exists()


def test_allow_doubao_dom_repair_when_network_body_exists(tmp_path):
    (tmp_path / "network_bodies").mkdir()
    (tmp_path / "network_bodies" / "completion.txt").write_text("{}", encoding="utf-8")
    result = CollectedResult(
        job_id="job-1",
        question_time=now_local(),
        app_name="豆包",
        provider="doubao",
        question="Example City全屋定制选什么板材更环保？",
        answer="答案",
        artifact_dir=str(tmp_path),
    )

    assert not Runner._should_skip_unsafe_doubao_dom_repair(result, tmp_path, "<html></html>")


class FakeProvider:
    provider_id = "fake"
    app_name = "Fake"
    start_url = "about:blank"

    def __init__(self):
        self.open_count = 0
        self.close_count = 0
        self.new_chat_count = 0

    async def open(self):
        self.open_count += 1

    async def ensure_logged_in(self):
        pass

    async def new_chat(self):
        self.new_chat_count += 1

    async def set_model(self, model):
        return model or "默认"

    async def set_network_mode(self, network_mode):
        return network_mode

    async def ask(self, question, *, job_id, artifact_dir):
        return CollectedResult(
            job_id=job_id,
            question_time=now_local(),
            app_name=self.app_name,
            provider=self.provider_id,
            model="默认",
            network_mode="默认",
            account_status="已登录",
            question=question,
            answer=f"答案：{question}",
            artifact_dir=artifact_dir,
        )

    async def close(self):
        self.close_count += 1


class FakeEchoProvider(FakeProvider):
    async def ask(self, question, *, job_id, artifact_dir):
        result = await super().ask(question, job_id=job_id, artifact_dir=artifact_dir)
        result.answer = question
        return result
