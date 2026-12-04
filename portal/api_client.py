"""Klien HTTP tipis untuk backend DRF.

Semua halaman memanggil API lewat kelas ini supaya mudah di-mock pada unit test.
"""
from typing import Any, Optional

import requests
from django.conf import settings


class ApiError(Exception):
    def __init__(self, status_code: int, detail: str = "", errors: Any = None):
        self.status_code = status_code
        self.detail = detail or "Terjadi kesalahan pada server API."
        self.errors = errors
        super().__init__(self.detail)


class ApiAuthError(Exception):
    """Token tidak ada / kedaluwarsa (HTTP 401).

    Sengaja TIDAK mewarisi ApiError agar tidak tertangkap blok
    ``except ApiError`` di view dan bisa diteruskan ke decorator
    ``api_login_required`` untuk memaksa login ulang.
    """

    status_code = 401
    errors = None

    def __init__(self, status_code: int = 401, detail: str = ""):
        self.status_code = status_code
        self.detail = detail or "Sesi berakhir. Silakan masuk kembali."
        super().__init__(self.detail)


class ApiClient:
    def __init__(self, token: Optional[str] = None, base_url: Optional[str] = None, timeout: Optional[int] = None):
        self.token = token
        self.base_url = (base_url or settings.API_BASE_URL).rstrip("/")
        self.timeout = timeout or settings.API_TIMEOUT

    def _url(self, path: str) -> str:
        return f"{self.base_url}/{path.lstrip('/')}"

    def request(self, method: str, path: str, **kwargs):
        headers = kwargs.pop("headers", {}) or {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            response = requests.request(
                method, self._url(path), headers=headers, timeout=self.timeout, **kwargs
            )
        except requests.RequestException as exc:
            raise ApiError(503, "Tidak dapat terhubung ke server API.") from exc

        content_type = response.headers.get("Content-Type", "")
        if response.status_code == 401:
            raise ApiAuthError(401, self._detail(response))
        if response.status_code >= 400:
            raise ApiError(response.status_code, self._detail(response), self._errors(response))
        if "application/json" in content_type:
            return response.json()
        return response.content

    @staticmethod
    def _detail(response) -> str:
        try:
            data = response.json()
            if isinstance(data, dict):
                return str(data.get("detail", "Permintaan ditolak."))
        except ValueError:
            pass
        return "Permintaan ditolak oleh server."

    @staticmethod
    def _errors(response):
        try:
            return response.json().get("errors")
        except (ValueError, AttributeError):
            return None

    # --- helper ---------------------------------------------------------
    def get(self, path: str, params: Optional[dict] = None):
        return self.request("GET", path, params=params)

    def post(self, path: str, data: Optional[dict] = None):
        return self.request("POST", path, json=data or {})

    def put(self, path: str, data: dict):
        return self.request("PUT", path, json=data)

    def patch(self, path: str, data: dict):
        return self.request("PATCH", path, json=data)

    def delete(self, path: str):
        return self.request("DELETE", path)

    def upload(self, path: str, file_obj, filename: Optional[str] = None):
        files = {"file": (filename or getattr(file_obj, "name", "berkas"), file_obj)}
        return self.request("POST", path, files=files)

    def raw(self, path: str, params: Optional[dict] = None):
        return self.request("GET", path, params=params)


def get_api_client(request) -> ApiClient:
    """Klien dengan token dari sesi; dipakai juga saat unit test (di-mock)."""
    return ApiClient(token=request.session.get("access_token"))