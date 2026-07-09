from __future__ import annotations

from abc import ABC, abstractmethod

from geo_collector.models import CollectedResult


class WebProvider(ABC):
    provider_id: str
    app_name: str
    start_url: str

    @abstractmethod
    async def open(self) -> None:
        pass

    @abstractmethod
    async def ensure_logged_in(self) -> None:
        pass

    @abstractmethod
    async def new_chat(self) -> None:
        pass

    @abstractmethod
    async def set_model(self, model: str | None) -> str:
        pass

    @abstractmethod
    async def set_network_mode(self, network_mode: str) -> str:
        pass

    @abstractmethod
    async def ask(self, question: str, *, job_id: str, artifact_dir: str) -> CollectedResult:
        pass

    @abstractmethod
    async def close(self) -> None:
        pass
