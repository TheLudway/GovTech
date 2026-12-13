from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Protocol

import httpx
from dotenv import load_dotenv


class CromaUpstreamError(RuntimeError):
    """Falla de comunicación o respuesta inválida desde una fuente externa en CROMA."""

    def __init__(self, endpoint: str, message: str, status_code: int | None = None) -> None:
        super().__init__(f"{endpoint}: {message}")
        self.endpoint = endpoint
        self.status_code = status_code


class CromaGateway(Protocol):
    async def search_processes(
        self,
        *,
        query: str = "",
        from_date: str = "2026-08-10",
        department: str = "",
        status: str = "",
        modality: str = "",
        platform: str = "any",
        per_page: int = 50,
    ) -> dict[str, Any]: ...

    async def get_process_record(self, record_id: str) -> dict[str, Any]: ...

    async def search_bidders(self, process_id: str, per_page: int = 100) -> dict[str, Any]: ...

    async def get_rues_entity_by_nit(self, nit: str) -> dict[str, Any]: ...

    async def get_secop_profile(self, document: str) -> dict[str, Any]: ...

    async def search_secop_sanctions(self, provider_document: str) -> dict[str, Any]: ...

    async def get_pep_person(self, document_number: str) -> dict[str, Any]: ...


def load_croma_api_key() -> str:
    here = Path(__file__).resolve()
    candidates = [
        Path.cwd() / ".env.local",
        Path.cwd().parent / ".env.local",
        here.parents[3] / ".env.local",
        here.parents[2] / ".env.local",
    ]
    for env_file in candidates:
        if env_file.is_file():
            load_dotenv(env_file, override=False)
            break
    api_key = os.getenv("CROMA_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "CROMA_API_KEY no configurada. Defínela en .env.local o en variables de entorno."
        )
    return api_key


class HttpCromaGateway:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = "https://api.croma.run",
        timeout_seconds: float = 35.0,
    ) -> None:
        self._api_key = api_key or load_croma_api_key()
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    async def _post(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Prefer": "wait=30",
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    f"{self._base_url}{endpoint}",
                    headers=headers,
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise CromaUpstreamError(endpoint, f"Error de red hacia CROMA: {exc}") from exc

        try:
            body: dict[str, Any] = response.json()
        except ValueError as exc:
            raise CromaUpstreamError(
                endpoint,
                f"Respuesta no JSON (HTTP {response.status_code})",
                status_code=response.status_code,
            ) from exc

        if response.status_code >= 400 or "error" in body:
            err = body.get("error") or {}
            msg = err.get("message") if isinstance(err, dict) else str(err)
            raise CromaUpstreamError(
                endpoint,
                msg or f"HTTP {response.status_code}",
                status_code=response.status_code,
            )

        data = body.get("data")
        if not isinstance(data, dict):
            raise CromaUpstreamError(
                endpoint,
                "Respuesta de CROMA sin sobre 'data'",
                status_code=response.status_code,
            )
        return data

    async def search_processes(
        self,
        *,
        query: str = "",
        from_date: str = "2026-08-10",
        department: str = "",
        status: str = "",
        modality: str = "",
        platform: str = "any",
        per_page: int = 50,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "query": query,
            "from_date": from_date,
            "department": department,
            "status": status,
            "modality": modality,
            "platform": platform,
            "sort": "recent",
            "per_page": per_page,
        }
        return await self._post("/co/secop/processes-search/v1", payload)

    async def get_process_record(self, record_id: str) -> dict[str, Any]:
        return await self._post("/co/secop/process-record/v1", {"record_id": record_id})

    async def search_bidders(self, process_id: str, per_page: int = 100) -> dict[str, Any]:
        return await self._post(
            "/co/secop/bidders-search/v1",
            {"process_id": process_id, "per_page": per_page},
        )

    async def get_rues_entity_by_nit(self, nit: str) -> dict[str, Any]:
        return await self._post("/co/rues/entity-by-nit/v1", {"document_number": nit})

    async def get_secop_profile(self, document: str) -> dict[str, Any]:
        return await self._post("/co/secop/profile/v1", {"document": document})

    async def search_secop_sanctions(self, provider_document: str) -> dict[str, Any]:
        return await self._post(
            "/co/secop/sanctions-search/v1",
            {"provider_document": provider_document, "per_page": 20},
        )

    async def get_pep_person(self, document_number: str) -> dict[str, Any]:
        return await self._post(
            "/co/funcion-publica-pep/person/v1",
            {"document_number": document_number},
        )
