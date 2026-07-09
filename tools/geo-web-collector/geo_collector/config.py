from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
_LOCAL_ENV_LOADED = False


def _load_local_env() -> None:
    global _LOCAL_ENV_LOADED
    if _LOCAL_ENV_LOADED:
        return
    _LOCAL_ENV_LOADED = True
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        if key and key not in os.environ:
            os.environ[key] = value


def _env(key: str, default: str) -> str:
    _load_local_env()
    return os.environ.get(key, default)


def _env_bool(key: str, default: bool = False) -> bool:
    _load_local_env()
    raw = os.environ.get(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


@dataclass(frozen=True)
class Settings:
    project_root: Path = PROJECT_ROOT
    runs_dir: Path = PROJECT_ROOT / "runs"
    profiles_dir: Path = PROJECT_ROOT / "profiles"
    db_path: Path = Path(_env("GEO_COLLECTOR_DB", str(PROJECT_ROOT / "runs" / "geo_collector.sqlite")))
    results_path: Path = Path(_env("GEO_COLLECTOR_RESULTS", str(PROJECT_ROOT / "runs" / "results.jsonl")))
    feishu_base_token: str = _env("FEISHU_BASE_TOKEN", "")
    feishu_table_id: str = _env("FEISHU_TABLE_ID", "")
    feishu_time_zone: str = _env("FEISHU_TIME_ZONE", "Asia/Shanghai")
    feishu_cli_bin: str = _env("FEISHU_CLI_BIN", "lark-cli")
    provider_delay_min: int = int(_env("GEO_COLLECTOR_PROVIDER_DELAY_MIN", "60"))
    provider_delay_max: int = int(_env("GEO_COLLECTOR_PROVIDER_DELAY_MAX", "180"))
    provider_pause_every: int = int(_env("GEO_COLLECTOR_PROVIDER_PAUSE_EVERY", "0"))
    provider_pause_seconds: int = int(_env("GEO_COLLECTOR_PROVIDER_PAUSE_SECONDS", "0"))
    # D58 修订：长暂停支持区间随机；MAX<=PAUSE_SECONDS 时退化为固定 provider_pause_seconds
    provider_pause_seconds_max: int = int(_env("GEO_COLLECTOR_PROVIDER_PAUSE_SECONDS_MAX", "0"))
    save_screenshots: bool = _env_bool("GEO_COLLECTOR_SAVE_SCREENSHOTS", False)
    ark_api_key: str = _env("ARK_API_KEY", "")
    ark_base_url: str = _env("ARK_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")
    ark_doubao_app_model: str = _env(
        "ARK_DOUBAO_APP_MODEL",
        "doubao-seed-2-0-lite-260428",
    )
    ark_doubao_app_role_description: str = _env("ARK_DOUBAO_APP_ROLE_DESCRIPTION", "")
    # 联网搜索定位（决策 D54）：默认全部为空 = 不传 user_location，由 Ark 侧自行判定
    ark_user_location_country: str = _env("ARK_USER_LOCATION_COUNTRY", "")
    ark_user_location_region: str = _env("ARK_USER_LOCATION_REGION", "")
    ark_user_location_city: str = _env("ARK_USER_LOCATION_CITY", "")
    ark_doubao_app_cost_cny_per_question: float = float(
        _env("ARK_DOUBAO_APP_COST_CNY_PER_QUESTION", "0.2")
    )
    default_batch_id: str = _env("GEO_COLLECTOR_BATCH_ID", "default")


def get_settings() -> Settings:
    settings = Settings()
    settings.runs_dir.mkdir(parents=True, exist_ok=True)
    settings.profiles_dir.mkdir(parents=True, exist_ok=True)
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    settings.results_path.parent.mkdir(parents=True, exist_ok=True)
    return settings
