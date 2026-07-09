from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated

import typer

from geo_collector.config import get_settings
from geo_collector.core.runner import Runner
from geo_collector.core.verification import count_verification_events
from geo_collector.providers import create_provider
from geo_collector.writers.feishu_cli_writer import FeishuCliWriter


app = typer.Typer(help="GEO 网页端 AI 答案采集工具")


@app.command()
def login(provider: Annotated[str, typer.Option("--provider")]) -> None:
    """打开真实浏览器，手动完成登录并保存 profile。"""

    async def _login() -> None:
        settings = get_settings()
        web_provider = create_provider(provider, settings)
        await web_provider.open()
        typer.echo("浏览器已打开。请完成登录后回到终端按 Enter。")
        input()
        await web_provider.close()
        typer.echo(f"{provider} profile 已保存。")

    asyncio.run(_login())


@app.command()
def ask(
    provider: Annotated[str, typer.Option("--provider")],
    question: Annotated[str, typer.Option("--question")],
    model: Annotated[str, typer.Option("--model")] = "默认",
    network_mode: Annotated[str, typer.Option("--network-mode")] = "默认",
    no_feishu: Annotated[bool, typer.Option("--no-feishu")] = False,
) -> None:
    """单题采集。"""

    async def _ask() -> None:
        runner = Runner(get_settings())
        result = await runner.ask(
            provider_id=provider,
            question=question,
            model=model,
            network_mode=network_mode,
            write_feishu=not no_feishu,
        )
        typer.echo(result.model_dump_json(indent=2))

    asyncio.run(_ask())


@app.command()
def run(
    input_path: Annotated[Path, typer.Option("--input", exists=True, file_okay=True, dir_okay=False)],
    providers: Annotated[str, typer.Option("--providers")],
    network_mode: Annotated[str, typer.Option("--network-mode")] = "默认",
    no_feishu: Annotated[bool, typer.Option("--no-feishu")] = False,
) -> None:
    """批量采集 CSV。"""

    async def _run() -> None:
        runner = Runner(get_settings())
        provider_ids = [item.strip() for item in providers.split(",") if item.strip()]
        results = await runner.run_csv(
            input_path,
            provider_ids,
            network_mode=network_mode,
            write_feishu=not no_feishu,
        )
        typer.echo(f"完成 {len(results)} 条采集。")

    asyncio.run(_run())


@app.command("run-feishu")
def run_feishu(
    providers: Annotated[str, typer.Option("--providers")] = "doubao",
    limit: Annotated[int | None, typer.Option("--limit")] = None,
    no_feishu: Annotated[bool, typer.Option("--no-feishu")] = False,
) -> None:
    """从飞书表读取待测试问题，跑完回填同一条记录。"""

    async def _run_feishu() -> None:
        runner = Runner(get_settings())
        provider_ids = [item.strip() for item in providers.split(",") if item.strip()]
        results = await runner.run_feishu(provider_ids, limit=limit, write_feishu=not no_feishu)
        typer.echo(f"完成 {len(results)} 条飞书任务。")
        for provider_id in provider_ids:
            count = count_verification_events(runner.settings.runs_dir, provider_id)
            typer.echo(f"{provider_id} 校验次数：{count}")

    asyncio.run(_run_feishu())


@app.command("retry-failed")
def retry_failed() -> None:
    """把 failed / partial_success 任务放回 pending。"""
    runner = Runner(get_settings())
    count = runner.retry_failed_jobs()
    typer.echo(f"已重置 {count} 个失败任务。")


@app.command("sync-feishu")
def sync_feishu(
    from_path: Annotated[Path | None, typer.Option("--from")] = None,
    batch_id: Annotated[str | None, typer.Option("--batch-id", help="只同步指定 batch_id 的结果")] = None,
) -> None:
    """只同步 SQLite 中待写入飞书的结果，不重新采集。"""
    runner = Runner(get_settings())
    count = runner.sync_feishu(from_path, batch_id=batch_id)
    typer.echo(f"已同步 {count} 条飞书记录。")


@app.command("repair-references")
def repair_references(
    providers: Annotated[str, typer.Option("--providers")] = "doubao,qwen,deepseek,yuanbao",
    no_feishu: Annotated[bool, typer.Option("--no-feishu")] = False,
    force_feishu: Annotated[bool, typer.Option("--force-feishu")] = False,
) -> None:
    """基于本地 artifact 重建来源字段并回填飞书。"""
    runner = Runner(get_settings())
    provider_ids = [item.strip() for item in providers.split(",") if item.strip()]
    count = runner.repair_references(
        provider_ids,
        write_feishu=not no_feishu,
        force_feishu=force_feishu,
    )
    typer.echo(f"已修复 {count} 条来源记录。")


@app.command()
def resume(provider: Annotated[str, typer.Option("--provider")]) -> None:
    """把登录失效 / 验证码暂停的任务放回 pending。"""
    runner = Runner(get_settings())
    count = runner.resume_provider(provider)
    typer.echo(f"已恢复 {count} 个 {provider} 暂停任务。")


@app.command("check-feishu")
def check_feishu() -> None:
    """检查当前 FEISHU_BASE_TOKEN / FEISHU_TABLE_ID 是否符合采集表契约。"""
    status = FeishuCliWriter(get_settings()).table_contract_status()
    typer.echo(f"base_token: {status['base_token']}")
    typer.echo(f"table_id: {status['table_id']}")
    typer.echo(f"字段数: {status['field_count']}")
    typer.echo(f"标志位字段: {status['marker_field']}")
    if status["ok"]:
        typer.echo("结果: 通过")
    else:
        typer.echo("结果: 不通过")
        typer.echo("缺少必填字段: " + "，".join(status["missing_required"]))
        raise typer.Exit(code=1)
    if status["missing_optional"]:
        typer.echo("缺少可选字段: " + "，".join(status["missing_optional"]))


if __name__ == "__main__":
    app()
