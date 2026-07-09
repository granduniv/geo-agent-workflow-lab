from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from geo_collector.core.time import now_iso
from geo_collector.models import CollectedResult, JobRecord


class JobStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                  id TEXT PRIMARY KEY,
                  question TEXT NOT NULL,
                  provider TEXT NOT NULL,
                  app_name TEXT NOT NULL,
                  model TEXT NOT NULL,
                  network_mode TEXT NOT NULL,
                  question_id TEXT NOT NULL DEFAULT '',
                  channel TEXT NOT NULL DEFAULT '',
                  sample_round INTEGER NOT NULL DEFAULT 1,
                  batch_id TEXT NOT NULL DEFAULT 'default',
                  status TEXT NOT NULL,
                  retry_count INTEGER NOT NULL DEFAULT 0,
                  created_at TEXT NOT NULL,
                  started_at TEXT,
                  finished_at TEXT,
                  error_message TEXT,
                  artifact_dir TEXT
                );

                CREATE TABLE IF NOT EXISTS results (
                  id TEXT PRIMARY KEY,
                  job_id TEXT NOT NULL UNIQUE,
                  question_time TEXT NOT NULL,
                  app_name TEXT NOT NULL,
                  provider TEXT NOT NULL,
                  model TEXT NOT NULL,
                  network_mode TEXT NOT NULL,
                  question_id TEXT NOT NULL DEFAULT '',
                  channel TEXT NOT NULL DEFAULT '',
                  sample_round INTEGER NOT NULL DEFAULT 1,
                  batch_id TEXT NOT NULL DEFAULT 'default',
                  account_status TEXT NOT NULL,
                  question TEXT NOT NULL,
                  answer TEXT,
                  reference_links_json TEXT,
                  reference_links_text TEXT,
                  reference_source TEXT,
                  conversation_id TEXT,
                  answer_message_id TEXT,
                  search_keywords_json TEXT,
                  search_keywords_count INTEGER,
                  suggested_questions_json TEXT,
                  artifact_dir TEXT,
                  feishu_status TEXT DEFAULT 'pending',
                  feishu_record_id TEXT,
                  feishu_synced_at TEXT,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(job_id) REFERENCES jobs(id)
                );
                """
            )
            job_columns = {row["name"] for row in conn.execute("PRAGMA table_info(jobs)").fetchall()}
            for column, ddl in {
                "question_id": "ALTER TABLE jobs ADD COLUMN question_id TEXT NOT NULL DEFAULT ''",
                "channel": "ALTER TABLE jobs ADD COLUMN channel TEXT NOT NULL DEFAULT ''",
                "sample_round": "ALTER TABLE jobs ADD COLUMN sample_round INTEGER NOT NULL DEFAULT 1",
                "batch_id": "ALTER TABLE jobs ADD COLUMN batch_id TEXT NOT NULL DEFAULT 'default'",
            }.items():
                if column not in job_columns:
                    conn.execute(ddl)
            conn.execute("UPDATE jobs SET question_id = question WHERE question_id = ''")
            conn.execute("UPDATE jobs SET channel = provider WHERE channel = ''")
            conn.execute("UPDATE jobs SET batch_id = 'default' WHERE batch_id = ''")
            conn.execute("DROP INDEX IF EXISTS idx_jobs_unique_task")
            conn.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_jobs_unique_sample
                  ON jobs(question_id, channel, sample_round, batch_id, model, network_mode)
                """
            )
            result_columns = {
                row["name"] for row in conn.execute("PRAGMA table_info(results)").fetchall()
            }
            if "suggested_questions_json" not in result_columns:
                conn.execute("ALTER TABLE results ADD COLUMN suggested_questions_json TEXT")
            for column in ("reference_source", "conversation_id", "answer_message_id"):
                if column not in result_columns:
                    conn.execute(f"ALTER TABLE results ADD COLUMN {column} TEXT")
            for column, ddl in {
                "question_id": "ALTER TABLE results ADD COLUMN question_id TEXT NOT NULL DEFAULT ''",
                "channel": "ALTER TABLE results ADD COLUMN channel TEXT NOT NULL DEFAULT ''",
                "sample_round": "ALTER TABLE results ADD COLUMN sample_round INTEGER NOT NULL DEFAULT 1",
                "batch_id": "ALTER TABLE results ADD COLUMN batch_id TEXT NOT NULL DEFAULT 'default'",
            }.items():
                if column not in result_columns:
                    conn.execute(ddl)
            conn.execute("UPDATE results SET question_id = question WHERE question_id = ''")
            conn.execute("UPDATE results SET channel = provider WHERE channel = ''")
            conn.execute("UPDATE results SET batch_id = 'default' WHERE batch_id = ''")

    def upsert_job(
        self,
        *,
        question: str,
        provider: str,
        app_name: str,
        model: str,
        network_mode: str,
        question_id: str | None = None,
        channel: str | None = None,
        sample_round: int = 1,
        batch_id: str = "default",
    ) -> JobRecord:
        self.init()
        normalized_question_id = (question_id or question).strip()
        normalized_channel = (channel or provider).strip()
        normalized_batch_id = (batch_id or "default").strip()
        with self.connect() as conn:
            existing = conn.execute(
                """
                SELECT * FROM jobs
                WHERE question_id = ? AND channel = ? AND sample_round = ?
                  AND batch_id = ? AND model = ? AND network_mode = ?
                """,
                (
                    normalized_question_id,
                    normalized_channel,
                    sample_round,
                    normalized_batch_id,
                    model,
                    network_mode,
                ),
            ).fetchone()
            if existing:
                return JobRecord(**dict(existing))

            job_id = str(uuid.uuid4())
            created_at = now_iso()
            conn.execute(
                """
                INSERT INTO jobs (
                  id, question, provider, app_name, model, network_mode,
                  question_id, channel, sample_round, batch_id, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (
                    job_id,
                    question,
                    provider,
                    app_name,
                    model,
                    network_mode,
                    normalized_question_id,
                    normalized_channel,
                    sample_round,
                    normalized_batch_id,
                    created_at,
                ),
            )
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return JobRecord(**dict(row))

    def get_job(self, job_id: str) -> JobRecord | None:
        self.init()
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return JobRecord(**dict(row)) if row else None

    def list_jobs(self, statuses: set[str] | None = None, provider: str | None = None) -> list[JobRecord]:
        self.init()
        clauses = []
        params: list[Any] = []
        if statuses:
            clauses.append("status IN (%s)" % ",".join("?" for _ in statuses))
            params.extend(sorted(statuses))
        if provider:
            clauses.append("provider = ?")
            params.append(provider)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self.connect() as conn:
            rows = conn.execute(f"SELECT * FROM jobs{where} ORDER BY created_at", params).fetchall()
            return [JobRecord(**dict(row)) for row in rows]

    def mark_running(self, job_id: str, artifact_dir: str) -> None:
        self._update_job(
            job_id,
            status="running",
            started_at=now_iso(),
            error_message="",
            artifact_dir=artifact_dir,
        )

    def mark_finished(self, job_id: str, status: str, error_message: str = "") -> None:
        self._update_job(job_id, status=status, finished_at=now_iso(), error_message=error_message)

    def increment_retry(self, job_id: str) -> None:
        self.init()
        with self.connect() as conn:
            conn.execute("UPDATE jobs SET retry_count = retry_count + 1 WHERE id = ?", (job_id,))

    def reset_paused(self, provider: str) -> int:
        self.init()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                UPDATE jobs
                SET status = 'pending', error_message = ''
                WHERE provider = ? AND status IN ('login_required', 'captcha_required')
                """,
                (provider,),
            )
            return cursor.rowcount

    def save_result(self, result: CollectedResult) -> None:
        self.init()
        metadata = self._job_metadata(result.job_id)
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO results (
                  id, job_id, question_time, app_name, provider, model, network_mode,
                  question_id, channel, sample_round, batch_id,
                  account_status, question, answer, reference_links_json, reference_links_text,
                  reference_source, conversation_id, answer_message_id,
                  search_keywords_json, search_keywords_count, suggested_questions_json,
                  artifact_dir, feishu_status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                ON CONFLICT(job_id) DO UPDATE SET
                  question_time = excluded.question_time,
                  app_name = excluded.app_name,
                  provider = excluded.provider,
                  model = excluded.model,
                  network_mode = excluded.network_mode,
                  question_id = excluded.question_id,
                  channel = excluded.channel,
                  sample_round = excluded.sample_round,
                  batch_id = excluded.batch_id,
                  account_status = excluded.account_status,
                  question = excluded.question,
                  answer = excluded.answer,
                  reference_links_json = excluded.reference_links_json,
                  reference_links_text = excluded.reference_links_text,
                  reference_source = excluded.reference_source,
                  conversation_id = excluded.conversation_id,
                  answer_message_id = excluded.answer_message_id,
                  search_keywords_json = excluded.search_keywords_json,
                  search_keywords_count = excluded.search_keywords_count,
                  suggested_questions_json = excluded.suggested_questions_json,
                  artifact_dir = excluded.artifact_dir
                """,
                (
                    str(uuid.uuid4()),
                    result.job_id,
                    result.question_time.isoformat(),
                    result.app_name,
                    result.provider,
                    result.model,
                    result.network_mode,
                    metadata.get("question_id") or result.question,
                    metadata.get("channel") or result.provider,
                    int(metadata.get("sample_round") or 1),
                    metadata.get("batch_id") or "default",
                    result.account_status,
                    result.question,
                    result.answer,
                    json.dumps(
                        [link.model_dump(mode="json") for link in result.reference_links],
                        ensure_ascii=False,
                    ),
                    result.reference_links_text,
                    result.reference_source,
                    result.conversation_id,
                    result.answer_message_id,
                    json.dumps(result.search_keywords or [], ensure_ascii=False),
                    result.search_keywords_count,
                    json.dumps(result.suggested_questions or [], ensure_ascii=False),
                    result.artifact_dir,
                    now_iso(),
                ),
            )

    def _job_metadata(self, job_id: str) -> dict[str, Any]:
        self.init()
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT question_id, channel, sample_round, batch_id
                FROM jobs WHERE id = ?
                """,
                (job_id,),
            ).fetchone()
            return dict(row) if row else {}

    def list_results(
        self,
        feishu_statuses: set[str] | None = None,
        batch_id: str | None = None,
    ) -> list[dict[str, Any]]:
        self.init()
        clauses = []
        params: list[Any] = []
        if feishu_statuses:
            clauses.append("feishu_status IN (%s)" % ",".join("?" for _ in feishu_statuses))
            params.extend(sorted(feishu_statuses))
        if batch_id:
            clauses.append("batch_id = ?")
            params.append(batch_id)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self.connect() as conn:
            rows = conn.execute(f"SELECT * FROM results{where} ORDER BY created_at", params).fetchall()
            return [dict(row) for row in rows]

    def update_feishu_status(
        self,
        job_id: str,
        status: str,
        record_id: str | None = None,
    ) -> None:
        self.init()
        synced_at = now_iso() if status == "done" else None
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE results
                SET feishu_status = ?, feishu_record_id = COALESCE(?, feishu_record_id),
                    feishu_synced_at = COALESCE(?, feishu_synced_at)
                WHERE job_id = ?
                """,
                (status, record_id, synced_at, job_id),
            )

    def _update_job(self, job_id: str, **fields: Any) -> None:
        self.init()
        assignments = ", ".join(f"{key} = ?" for key in fields)
        params = list(fields.values()) + [job_id]
        with self.connect() as conn:
            conn.execute(f"UPDATE jobs SET {assignments} WHERE id = ?", params)
