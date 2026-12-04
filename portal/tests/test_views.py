"""Unit test untuk view portal (backend API selalu di-mock)."""
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from portal.api_client import ApiAuthError, ApiError

STATS = {
    "total_archives": 24,
    "total_files": 8,
    "total_categories": 12,
    "total_users": 4,
    "total_loans": 7,
    "due_for_disposal": 1,
    "storage_display": "12.4 KB",
    "by_status": {"active": 18, "draft": 2, "inactive": 3, "destroyed": 1},
    "by_classification": {"public": 10, "internal": 9, "confidential": 4, "secret": 1},
    "by_category": [{"code": "SK", "name": "Surat Keputusan", "count": 6}],
    "loans": {"pending": 2, "approved": 3, "overdue": 1, "returned": 1, "rejected": 0},
    "monthly_trend": [
        {"month": "2026-07", "count": 3},
        {"month": "2026-08", "count": 5},
        {"month": "2026-09", "count": 2},
        {"month": "2026-10", "count": 6},
        {"month": "2026-11", "count": 4},
        {"month": "2026-12", "count": 4},
    ],
    "recent_archives": [
        {
            "id": 1,
            "kode_arsip": "ARS-2026-0001",
            "title": "Surat Keputusan Nomor 1",
            "category_name": "Surat Keputusan",
            "status_label": "Aktif",
        }
    ],
}

ARCHIVE = {
    "id": 7,
    "kode_arsip": "ARS-2026-0007",
    "title": "Laporan Evaluasi Arsip",
    "description": "Ringkasan evaluasi.",
    "category": 1,
    "category_name": "Laporan",
    "category_code": "LP",
    "archive_type": "document",
    "archive_type_label": "Dokumen",
    "classification": "internal",
    "classification_label": "Terbatas",
    "status": "active",
    "status_label": "Aktif",
    "unit": "Sekretariat",
    "lokasi_fisik": "Rak A-01",
    "tanggal_arsip": "2026-11-01",
    "retention_years": 5,
    "retention_expiry": "2031-11-01",
    "days_until_expiry": 1800,
    "views_count": 12,
    "tags": "laporan,arsip",
    "created_by": 2,
    "created_by_name": "Rina Arsiparis",
    "updated_at": "2026-11-02T10:00:00Z",
    "files": [
        {
            "id": 3,
            "original_name": "laporan.pdf",
            "size_display": "1.2 MB",
            "checksum": "a" * 64,
        }
    ],
}

PAGE = {
    "count": 1,
    "next": None,
    "previous": None,
    "page": 1,
    "page_size": 10,
    "total_pages": 1,
    "results": [ARCHIVE],
}


class FakeApi:
    """Klien API palsu yang mencatat semua panggilan."""

    def __init__(self, overrides=None):
        self.calls = []
        self.overrides = overrides or {}

    def _resolve(self, key, default):
        value = self.overrides.get(key, default)
        if isinstance(value, Exception):
            raise value
        return value

    def get(self, path, params=None):
        self.calls.append(("get", path, params))
        return self._resolve(f"GET {path}", {})

    def post(self, path, data=None):
        self.calls.append(("post", path, data))
        return self._resolve(f"POST {path}", {})

    def put(self, path, data=None):
        self.calls.append(("put", path, data))
        return self._resolve(f"PUT {path}", {})

    def patch(self, path, data=None):
        self.calls.append(("patch", path, data))
        return self._resolve(f"PATCH {path}", {})

    def delete(self, path):
        self.calls.append(("delete", path, None))
        return self._resolve(f"DELETE {path}", {})

    def upload(self, path, file_obj, filename=None):
        self.calls.append(("upload", path, filename))
        return self._resolve(f"UPLOAD {path}", {"original_name": filename or "berkas"})

    def raw(self, path, params=None):
        self.calls.append(("raw", path, params))
        return self._resolve(f"RAW {path}", b"kode,judul\nARS-1,Uji\n")

    def called(self, method, path_contains):
        return any(m == method and path_contains in p for m, p, _ in self.calls)


class PortalTestBase(TestCase):
    def setUp(self):
        self.api = FakeApi()

    def login_session(self):
        session = self.client.session
        session["access_token"] = "token-uji"
        session["refresh_token"] = "refresh-uji"
        session["user"] = {
            "username": "arsiparis",
            "full_name": "Rina Arsiparis",
            "role": "archivist",
            "unit": "Bidang Kearsipan",
        }
        session.save()

    def patch_api(self):
        patcher = mock.patch("portal.views.get_api_client", return_value=self.api)
        patcher.start()
        self.addCleanup(patcher.stop)


class AuthViewTests(PortalTestBase):
    @mock.patch("portal.views.ApiClient")
    def test_login_success_stores_session(self, client_mock):
        client_mock.return_value.post.return_value = {
            "access": "access-baru",
            "refresh": "refresh-baru",
            "user": {"username": "admin", "full_name": "Administrator", "role": "admin"},
        }
        response = self.client.post(
            reverse("login"), {"username": "admin", "password": "Admin12345!"}
        )
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)
        self.assertEqual(self.client.session["access_token"], "access-baru")
        self.assertEqual(self.client.session["user"]["role"], "admin")

    @mock.patch("portal.views.ApiClient")
    def test_login_failure_shows_error(self, client_mock):
        client_mock.return_value.post.side_effect = ApiError(400, "Username atau password salah.")
        response = self.client.post(
            reverse("login"), {"username": "admin", "password": "salah"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Username atau password salah.")

    def test_login_page_renders_dark_mode_support(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "adi-theme")
        self.assertContains(response, 'data-theme="light"')
        self.assertContains(response, "prefers-color-scheme: dark")

    def test_dashboard_has_theme_toggle_and_mobile_menu(self):
        self.login_session()
        self.api.overrides = {
            "GET dashboard/stats/": STATS,
            "GET retention/due/": {"total": 0, "items": []},
            "GET notifications/": {"results": []},
        }
        self.patch_api()
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, 'id="themeToggle"')
        self.assertContains(response, 'id="menuToggle"')
        self.assertContains(response, 'id="sidebarOverlay"')

    def test_logout_flushes_session(self):
        self.login_session()
        response = self.client.get(reverse("logout"))
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)
        self.assertNotIn("access_token", self.client.session)

    def test_protected_page_redirects_to_login(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])


class DashboardTests(PortalTestBase):
    def test_dashboard_renders_statistics(self):
        self.login_session()
        self.api.overrides = {
            "GET dashboard/stats/": STATS,
            "GET retention/due/": {"total": 0, "items": []},
            "GET notifications/": {"results": []},
        }
        self.patch_api()
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "24")
        self.assertContains(response, "12.4 KB")
        self.assertContains(response, "Surat Keputusan Nomor 1")

    def test_dashboard_handles_api_error(self):
        self.login_session()
        self.api.overrides = {"GET dashboard/stats/": ApiError(500, "Server bermasalah")}
        self.patch_api()
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 502)
        self.assertContains(response, "Server bermasalah", status_code=502)

    def test_expired_token_clears_session(self):
        self.login_session()
        self.api.overrides = {"GET dashboard/stats/": ApiAuthError(401, "Kedaluwarsa")}
        self.patch_api()
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("access_token", self.client.session)


class ArchiveViewTests(PortalTestBase):
    def test_list_renders_archives_and_forwards_filters(self):
        self.login_session()
        self.api.overrides = {
            "GET archives/": PAGE,
            "GET categories/": {"results": [{"id": 1, "code": "LP", "name": "Laporan"}]},
        }
        self.patch_api()
        response = self.client.get(reverse("archive_list"), {"search": "Laporan", "status": "active"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ARS-2026-0007")
        self.assertTrue(self.api.called("get", "archives/"))
        params = next(p for m, path, p in self.api.calls if path == "archives/")
        self.assertEqual(params["search"], "Laporan")
        self.assertEqual(params["status"], "active")
        self.assertEqual(params["page"], 1)

    def test_detail_renders_files(self):
        self.login_session()
        self.api.overrides = {
            "GET archives/7/": ARCHIVE,
            "GET loans/": {"results": []},
        }
        self.patch_api()
        response = self.client.get(reverse("archive_detail", args=[7]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "laporan.pdf")
        self.assertContains(response, "ARS-2026-0007")

    def test_detail_missing_returns_404(self):
        self.login_session()
        self.api.overrides = {"GET archives/99/": ApiError(404, "Tidak ditemukan")}
        self.patch_api()
        response = self.client.get(reverse("archive_detail", args=[99]))
        self.assertEqual(response.status_code, 404)

    def test_create_sends_payload(self):
        self.login_session()
        self.api.overrides = {
            "GET categories/": {"results": []},
            "POST archives/": {"id": 11, "kode_arsip": "ARS-2026-0011"},
        }
        self.patch_api()
        response = self.client.post(
            reverse("archive_create"),
            {
                "title": "Surat Tugas Baru",
                "category": "1",
                "archive_type": "document",
                "classification": "internal",
                "status": "active",
                "unit": "Sekretariat",
                "lokasi_fisik": "Rak B-02",
                "tanggal_arsip": "2026-12-01",
                "retention_years": "5",
                "tags": "st,2026",
                "description": "Uji",
            },
        )
        self.assertRedirects(
            response, reverse("archive_detail", args=[11]), fetch_redirect_response=False
        )
        payload = next(p for m, path, p in self.api.calls if m == "post" and path == "archives/")
        self.assertEqual(payload["title"], "Surat Tugas Baru")
        self.assertEqual(payload["category"], 1)
        self.assertEqual(payload["retention_years"], 5)

    def test_create_without_retention_years_falls_back_to_five(self):
        self.login_session()
        self.api.overrides = {
            "GET categories/": {"results": []},
            "POST archives/": {"id": 12, "kode_arsip": "ARS-2026-0012"},
        }
        self.patch_api()
        self.client.post(reverse("archive_create"), {"title": "Tanpa retensi"})
        payload = next(p for m, path, p in self.api.calls if m == "post" and path == "archives/")
        self.assertEqual(payload["retention_years"], 5)

    def test_delete_calls_api_and_redirects(self):
        self.login_session()
        self.patch_api()
        response = self.client.post(reverse("archive_delete", args=[7]))
        self.assertRedirects(response, reverse("archive_list"), fetch_redirect_response=False)
        self.assertTrue(self.api.called("delete", "archives/7/"))

    def test_upload_requires_file(self):
        self.login_session()
        self.patch_api()
        response = self.client.post(reverse("archive_upload", args=[7]))
        self.assertRedirects(response, reverse("archive_detail", args=[7]), fetch_redirect_response=False)
        self.assertFalse(any(m == "upload" for m, _, _ in self.api.calls))

    def test_download_streams_file(self):
        self.login_session()
        self.api.overrides = {"RAW archives/7/download/": b"isi berkas"}
        self.patch_api()
        response = self.client.get(reverse("archive_download", args=[7]), {"file_id": 3})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"isi berkas")
        self.assertIn("attachment", response["Content-Disposition"])


class CategoryAndLoanTests(PortalTestBase):
    def test_category_create(self):
        self.login_session()
        self.api.overrides = {"GET categories/": {"results": []}}
        self.patch_api()
        response = self.client.post(
            reverse("category_list"), {"action": "create", "code": "HK", "name": "Hukum"}
        )
        self.assertRedirects(response, reverse("category_list"), fetch_redirect_response=False)
        payload = next(p for m, path, p in self.api.calls if m == "post" and path == "categories/")
        self.assertEqual(payload["code"], "HK")
        self.assertEqual(payload["name"], "Hukum")

    def test_loan_approve_calls_endpoint(self):
        self.login_session()
        self.api.overrides = {
            "GET loans/": {"results": []},
            "GET archives/": {"results": []},
        }
        self.patch_api()
        response = self.client.post(reverse("loan_list"), {"action": "approve", "id": 5})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.api.called("post", "loans/5/approve/"))

    def test_loan_reject_sends_reason(self):
        self.login_session()
        self.api.overrides = {"GET loans/": {"results": []}, "GET archives/": {"results": []}}
        self.patch_api()
        self.client.post(reverse("loan_list"), {"action": "reject", "id": 6, "reason": "Dipakai"})
        payload = next(p for m, path, p in self.api.calls if "reject" in path)
        self.assertEqual(payload["reason"], "Dipakai")


class ReportsAndAuditTests(PortalTestBase):
    def test_report_download_returns_csv(self):
        self.login_session()
        self.api.overrides = {"RAW reports/archives.csv": b"kode,judul\nARS-1,Uji\n"}
        self.patch_api()
        response = self.client.get(reverse("report_download"), {"status": "active"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn(b"ARS-1", response.content)

    def test_audit_forbidden_page(self):
        self.login_session()
        self.api.overrides = {"GET audit-logs/": ApiError(403, "Terlarang")}
        self.patch_api()
        response = self.client.get(reverse("audit"))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Hanya administrator", status_code=403)

    def test_audit_renders_entries(self):
        self.login_session()
        self.api.overrides = {
            "GET audit-logs/": {
                "count": 1,
                "page": 1,
                "total_pages": 1,
                "previous": None,
                "next": None,
                "results": [
                    {
                        "id": 1,
                        "user_name": "Rina",
                        "action": "create",
                        "action_label": "Tambah",
                        "object_type": "Archive",
                        "object_id": "7",
                        "description": "Tambah arsip",
                        "ip_address": "10.0.0.1",
                        "created_at": "2026-12-01T09:00:00Z",
                    }
                ],
            }
        }
        self.patch_api()
        response = self.client.get(reverse("audit"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tambah arsip")

    def test_notifications_mark_read(self):
        self.login_session()
        self.api.overrides = {"GET notifications/": {"results": []}}
        self.patch_api()
        self.client.post(reverse("notifications"), {"id": 3})
        self.assertTrue(self.api.called("post", "notifications/3/read/"))

    def test_profile_update_refreshes_session_user(self):
        self.login_session()
        self.api.overrides = {
            "GET auth/me/": {"username": "arsiparis", "full_name": "Rina Arsiparis", "role": "archivist"},
            "PATCH auth/me/": {
                "username": "arsiparis",
                "full_name": "Rina Baru",
                "role": "archivist",
                "unit": "Bidang Kearsipan",
            },
        }
        self.patch_api()
        self.client.post(
            reverse("profile"), {"full_name": "Rina Baru", "unit": "Bidang Kearsipan", "phone": ""}
        )
        self.assertEqual(self.client.session["user"]["full_name"], "Rina Baru")