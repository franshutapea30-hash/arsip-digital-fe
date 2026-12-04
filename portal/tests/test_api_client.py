"""Unit test untuk klien HTTP backend (portal.api_client)."""
from unittest import mock

from django.test import SimpleTestCase, override_settings

from portal.api_client import ApiAuthError, ApiClient, ApiError


class FakeResponse:
    def __init__(self, status_code=200, payload=None, content=b"", content_type="application/json"):
        self.status_code = status_code
        self._payload = payload
        self.content = content
        self.headers = {"Content-Type": content_type}

    def json(self):
        if self._payload is None:
            raise ValueError("bukan json")
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


@override_settings(API_BASE_URL="http://api.test/api", API_TIMEOUT=5)
class ApiClientTests(SimpleTestCase):
    def build_client(self, token=None):
        return ApiClient(token=token)

    @mock.patch("portal.api_client.requests.request")
    def test_get_builds_url_and_returns_json(self, request_mock):
        request_mock.return_value = FakeResponse(200, {"ok": True})
        result = self.build_client().get("archives/", {"page": 2})
        self.assertEqual(result, {"ok": True})
        args, kwargs = request_mock.call_args
        self.assertEqual(args[0], "GET")
        self.assertEqual(args[1], "http://api.test/api/archives/")
        self.assertEqual(kwargs["params"], {"page": 2})
        self.assertEqual(kwargs["timeout"], 5)

    @mock.patch("portal.api_client.requests.request")
    def test_token_is_sent_as_bearer(self, request_mock):
        request_mock.return_value = FakeResponse(200, {})
        self.build_client(token="abc123").get("auth/me/")
        _, kwargs = request_mock.call_args
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer abc123")

    @mock.patch("portal.api_client.requests.request")
    def test_non_json_response_returns_bytes(self, request_mock):
        request_mock.return_value = FakeResponse(
            200, None, content=b"kode,judul", content_type="text/csv"
        )
        result = self.build_client().raw("reports/archives.csv")
        self.assertEqual(result, b"kode,judul")

    @mock.patch("portal.api_client.requests.request")
    def test_401_raises_auth_error(self, request_mock):
        request_mock.return_value = FakeResponse(401, {"detail": "Token kedaluwarsa"})
        with self.assertRaises(ApiAuthError) as ctx:
            self.build_client(token="x").get("auth/me/")
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "Token kedaluwarsa")

    @mock.patch("portal.api_client.requests.request")
    def test_400_raises_api_error_with_detail(self, request_mock):
        request_mock.return_value = FakeResponse(400, {"detail": "Judul wajib diisi"})
        with self.assertRaises(ApiError) as ctx:
            self.build_client().post("archives/", {"title": ""})
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.detail, "Judul wajib diisi")

    @mock.patch("portal.api_client.requests.request")
    def test_error_without_detail_uses_default_message(self, request_mock):
        request_mock.return_value = FakeResponse(500, None, content_type="text/html")
        with self.assertRaises(ApiError) as ctx:
            self.build_client().get("archives/")
        self.assertEqual(ctx.exception.status_code, 500)
        self.assertIn("ditolak", ctx.exception.detail.lower())

    @mock.patch("portal.api_client.requests.request")
    def test_network_failure_becomes_503(self, request_mock):
        import requests

        request_mock.side_effect = requests.ConnectionError("down")
        with self.assertRaises(ApiError) as ctx:
            self.build_client().get("archives/")
        self.assertEqual(ctx.exception.status_code, 503)
        self.assertIn("Tidak dapat terhubung", ctx.exception.detail)

    @mock.patch("portal.api_client.requests.request")
    def test_upload_sends_multipart_files(self, request_mock):
        request_mock.return_value = FakeResponse(201, {"id": 1})
        upload = mock.Mock()
        upload.name = "berkas.txt"
        result = self.build_client().upload("archives/1/upload/", upload)
        self.assertEqual(result, {"id": 1})
        _, kwargs = request_mock.call_args
        self.assertIn("files", kwargs)
        self.assertEqual(kwargs["files"]["file"][0], "berkas.txt")