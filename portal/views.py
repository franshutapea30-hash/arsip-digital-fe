import datetime as dt
from functools import wraps
from urllib.parse import urlencode

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse

from portal.api_client import ApiAuthError, ApiClient, ApiError, get_api_client

ARCHIVE_TYPES = [
    ("document", "Dokumen"),
    ("text", "Teks"),
    ("image", "Gambar"),
    ("video", "Video"),
    ("audio", "Audio"),
    ("map", "Peta"),
]

CLASSIFICATIONS = [
    ("public", "Terbuka"),
    ("internal", "Terbatas"),
    ("confidential", "Rahasia"),
    ("secret", "Sangat Rahasia"),
]

STATUSES = [
    ("draft", "Draf"),
    ("active", "Aktif"),
    ("inactive", "Inaktif"),
    ("destroyed", "Dimusnahkan"),
]

AUDIT_ACTIONS = [
    ("login", "Masuk"),
    ("logout", "Keluar"),
    ("create", "Tambah"),
    ("update", "Ubah"),
    ("delete", "Hapus"),
    ("view", "Lihat"),
    ("download", "Unduh"),
    ("upload", "Unggah"),
    ("approve", "Setujui"),
    ("reject", "Tolak"),
    ("return", "Kembalikan"),
    ("export", "Ekspor"),
]


def api_login_required(view):
    """Wajib punya token di sesi; token kedaluwarsa -> login ulang."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.session.get("access_token"):
            return redirect(f"{reverse('login')}?next={request.path}")
        try:
            return view(request, *args, **kwargs)
        except ApiAuthError:
            request.session.flush()
            return redirect(f"{reverse('login')}?expired=1")

    return wrapper


def _error_page(request, error: ApiError, status=502):
    return render(
        request,
        "portal/error.html",
        {"error": error, "page_title": "Terjadi Kesalahan"},
        status=status,
    )


# ---------------------------------------------------------------------------
# Autentikasi
# ---------------------------------------------------------------------------
def login_view(request):
    if request.session.get("access_token"):
        return redirect("dashboard")

    error = None
    username = ""
    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        try:
            data = ApiClient().post("auth/login/", {"username": username, "password": password})
        except ApiError as exc:
            error = exc.detail
        else:
            request.session["access_token"] = data["access"]
            request.session["refresh_token"] = data.get("refresh", "")
            request.session["user"] = data["user"]
            request.session.set_expiry(60 * 60 * 12)
            next_url = request.GET.get("next") or request.POST.get("next") or ""
            if not next_url.startswith("/"):
                next_url = reverse("dashboard")
            return redirect(next_url)

    return render(
        request,
        "portal/login.html",
        {
            "error": error,
            "username": username,
            "expired": request.GET.get("expired") == "1",
            "next": request.GET.get("next", ""),
            "page_title": "Masuk",
        },
    )


def logout_view(request):
    request.session.flush()
    messages.success(request, "Anda telah keluar.")
    return redirect("login")


def register_view(request):
    error = None
    if request.method == "POST":
        payload = {
            "username": request.POST.get("username", "").strip(),
            "email": request.POST.get("email", "").strip(),
            "full_name": request.POST.get("full_name", "").strip(),
            "unit": request.POST.get("unit", "").strip(),
            "phone": request.POST.get("phone", "").strip(),
            "password": request.POST.get("password", ""),
        }
        try:
            ApiClient().post("auth/register/", payload)
        except ApiError as exc:
            error = exc.detail
        else:
            messages.success(request, "Registrasi berhasil. Silakan masuk.")
            return redirect("login")
    return render(
        request,
        "portal/register.html",
        {"error": error, "page_title": "Daftar Akun"},
    )


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@api_login_required
def dashboard(request):
    api = get_api_client(request)
    try:
        stats = api.get("dashboard/stats/")
        due = api.get("retention/due/", {"within_days": 90})
        notifications = api.get("notifications/", {"page_size": 5})
    except ApiError as exc:
        return _error_page(request, exc)

    trend = stats.get("monthly_trend", [])
    max_count = max([item.get("count", 0) for item in trend] or [1]) or 1
    for item in trend:
        ratio = item.get("count", 0) / max_count
        item["height_px"] = max(8, round(ratio * 130))

    for item in due.get("items", []):
        days = item.get("days_until_expiry", 0) or 0
        item["is_overdue"] = days < 0
        item["days_overdue"] = abs(days)

    return render(
        request,
        "portal/dashboard.html",
        {
            "stats": stats,
            "due": due,
            "notifications": notifications.get("results", []),
            "trend": trend,
            "classifications": [
                ("public", "Terbuka"),
                ("internal", "Terbatas"),
                ("confidential", "Rahasia"),
                ("secret", "Sangat Rahasia"),
            ],
            "page_title": "Dashboard",
            "active": "dashboard",
        },
    )


# ---------------------------------------------------------------------------
# Arsip
# ---------------------------------------------------------------------------
@api_login_required
def archive_list(request):
    api = get_api_client(request)
    params = {
        "page": request.GET.get("page", 1),
        "page_size": request.GET.get("page_size", 10),
    }
    for key in ["search", "category", "status", "classification", "archive_type", "ordering"]:
        value = request.GET.get(key)
        if value:
            params[key] = value
    try:
        data = api.get("archives/", params)
        categories = api.get("categories/", {"page_size": 100})
    except ApiError as exc:
        return _error_page(request, exc)

    return render(
        request,
        "portal/archives/list.html",
        {
            "data": data,
            "categories": categories.get("results", []),
            "filters": request.GET,
            "page_title": "Arsip",
            "active": "archives",
        },
    )


@api_login_required
def archive_detail(request, pk):
    api = get_api_client(request)
    try:
        archive = api.get(f"archives/{pk}/")
        loans = api.get("loans/", {"page_size": 5})
    except ApiError as exc:
        return _error_page(request, exc, status=404 if exc.status_code == 404 else 502)
    return render(
        request,
        "portal/archives/detail.html",
        {
            "archive": archive,
            "recent_loans": loans.get("results", []),
            "page_title": archive.get("kode_arsip", "Detail Arsip"),
            "active": "archives",
        },
    )


def _archive_payload(post):
    def as_int(value, default=None):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    return {
        "title": post.get("title", "").strip(),
        "description": post.get("description", "").strip(),
        "category": as_int(post.get("category")),
        "archive_type": post.get("archive_type", "document"),
        "classification": post.get("classification", "internal"),
        "status": post.get("status", "active"),
        "unit": post.get("unit", "").strip(),
        "lokasi_fisik": post.get("lokasi_fisik", "").strip(),
        "tanggal_arsip": post.get("tanggal_arsip") or dt.date.today().isoformat(),
        "retention_years": as_int(post.get("retention_years"), 5),
        "tags": post.get("tags", "").strip(),
    }


@api_login_required
def archive_create(request):
    api = get_api_client(request)
    try:
        categories = api.get("categories/", {"page_size": 100}).get("results", [])
    except ApiError as exc:
        return _error_page(request, exc)

    if request.method == "POST":
        try:
            created = api.post("archives/", _archive_payload(request.POST))
        except ApiError as exc:
            messages.error(request, exc.detail)
        else:
            messages.success(request, f"Arsip {created['kode_arsip']} berhasil dibuat.")
            return redirect("archive_detail", pk=created["id"])

    return render(
        request,
        "portal/archives/form.html",
        {
            "categories": categories,
            "archive": {},
            "mode": "create",
            "archive_types": ARCHIVE_TYPES,
            "classifications": CLASSIFICATIONS,
            "statuses": STATUSES,
            "page_title": "Tambah Arsip",
            "active": "archives",
        },
    )


@api_login_required
def archive_edit(request, pk):
    api = get_api_client(request)
    try:
        archive = api.get(f"archives/{pk}/")
        categories = api.get("categories/", {"page_size": 100}).get("results", [])
    except ApiError as exc:
        return _error_page(request, exc, status=404 if exc.status_code == 404 else 502)

    if request.method == "POST":
        try:
            api.put(f"archives/{pk}/", _archive_payload(request.POST))
        except ApiError as exc:
            messages.error(request, exc.detail)
        else:
            messages.success(request, "Arsip berhasil diperbarui.")
            return redirect("archive_detail", pk=pk)

    return render(
        request,
        "portal/archives/form.html",
        {
            "categories": categories,
            "archive": archive,
            "mode": "edit",
            "archive_types": ARCHIVE_TYPES,
            "classifications": CLASSIFICATIONS,
            "statuses": STATUSES,
            "page_title": "Ubah Arsip",
            "active": "archives",
        },
    )


@api_login_required
def archive_delete(request, pk):
    if request.method != "POST":
        return redirect("archive_list")
    api = get_api_client(request)
    try:
        api.delete(f"archives/{pk}/")
        messages.success(request, "Arsip berhasil dihapus.")
    except ApiError as exc:
        messages.error(request, exc.detail)
    return redirect("archive_list")


@api_login_required
def archive_upload(request, pk):
    if request.method != "POST":
        return redirect("archive_detail", pk=pk)
    uploaded = request.FILES.get("file")
    if not uploaded:
        messages.error(request, "Pilih berkas terlebih dahulu.")
        return redirect("archive_detail", pk=pk)
    api = get_api_client(request)
    try:
        result = api.upload(f"archives/{pk}/upload/", uploaded, uploaded.name)
        messages.success(request, f"Berkas {result['original_name']} berhasil diunggah.")
    except ApiError as exc:
        messages.error(request, exc.detail)
    return redirect("archive_detail", pk=pk)


@api_login_required
def archive_download(request, pk):
    api = get_api_client(request)
    file_id = request.GET.get("file_id", "")
    try:
        content = api.raw(f"archives/{pk}/download/", {"file_id": file_id})
    except ApiError as exc:
        messages.error(request, exc.detail)
        return redirect("archive_detail", pk=pk)
    response = HttpResponse(content, content_type="application/octet-stream")
    response["Content-Disposition"] = f'attachment; filename="arsip-{pk}-{file_id or "berkas"}"'
    return response


@api_login_required
def archive_verify(request, pk):
    api = get_api_client(request)
    file_id = request.GET.get("file_id", "")
    try:
        result = api.get(f"archives/{pk}/verify/", {"file_id": file_id})
    except ApiError as exc:
        messages.error(request, exc.detail)
    else:
        if result.get("valid"):
            messages.success(request, f"Checksum valid: {result['checksum_terhitung'][:24]}…")
        else:
            messages.error(request, "Checksum TIDAK cocok. Berkas mungkin berubah.")
    return redirect("archive_detail", pk=pk)


# ---------------------------------------------------------------------------
# Kategori
# ---------------------------------------------------------------------------
@api_login_required
def category_list(request):
    api = get_api_client(request)
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "create":
                api.post(
                    "categories/",
                    {
                        "name": request.POST.get("name", "").strip(),
                        "code": request.POST.get("code", "").strip(),
                        "parent": request.POST.get("parent") or None,
                        "description": request.POST.get("description", "").strip(),
                    },
                )
                messages.success(request, "Kategori ditambahkan.")
            elif action == "delete":
                api.delete(f"categories/{request.POST.get('id')}/")
                messages.success(request, "Kategori dihapus.")
        except ApiError as exc:
            messages.error(request, exc.detail)
        return redirect("category_list")

    try:
        categories = api.get("categories/", {"page_size": 100}).get("results", [])
    except ApiError as exc:
        return _error_page(request, exc)
    return render(
        request,
        "portal/categories.html",
        {
            "categories": categories,
            "page_title": "Kategori",
            "active": "categories",
        },
    )


# ---------------------------------------------------------------------------
# Peminjaman
# ---------------------------------------------------------------------------
@api_login_required
def loan_list(request):
    api = get_api_client(request)
    if request.method == "POST":
        action = request.POST.get("action")
        loan_id = request.POST.get("id")
        try:
            if action == "create":
                api.post(
                    "loans/",
                    {
                        "archive": request.POST.get("archive"),
                        "purpose": request.POST.get("purpose", "").strip(),
                        "start_date": request.POST.get("start_date") or dt.date.today().isoformat(),
                        "due_date": request.POST.get("due_date")
                        or (dt.date.today() + dt.timedelta(days=7)).isoformat(),
                    },
                )
                messages.success(request, "Pengajuan peminjaman dikirim.")
            elif action == "approve":
                api.post(f"loans/{loan_id}/approve/")
                messages.success(request, "Peminjaman disetujui.")
            elif action == "reject":
                api.post(f"loans/{loan_id}/reject/", {"reason": request.POST.get("reason", "")})
                messages.success(request, "Peminjaman ditolak.")
            elif action == "return":
                api.post(f"loans/{loan_id}/return/")
                messages.success(request, "Arsip dikembalikan.")
            elif action == "refresh":
                result = api.post("loans/refresh-overdue/")
                messages.success(request, result.get("message", "Status diperbarui."))
        except ApiError as exc:
            messages.error(request, exc.detail)
        return redirect(f"{reverse('loan_list')}?status={request.GET.get('status', '')}")

    params = {"page": request.GET.get("page", 1), "page_size": 10}
    if request.GET.get("status"):
        params["status"] = request.GET["status"]
    if request.GET.get("search"):
        params["search"] = request.GET["search"]

    try:
        data = api.get("loans/", params)
        archives = api.get("archives/", {"page_size": 100})
    except ApiError as exc:
        return _error_page(request, exc)

    return render(
        request,
        "portal/loans.html",
        {
            "data": data,
            "archives": archives.get("results", []),
            "filters": request.GET,
            "page_title": "Peminjaman",
            "active": "loans",
        },
    )


# ---------------------------------------------------------------------------
# Retensi
# ---------------------------------------------------------------------------
@api_login_required
def retention(request):
    api = get_api_client(request)
    if request.method == "POST":
        try:
            api.post(
                "retention-schedules/",
                {
                    "category": request.POST.get("category"),
                    "active_years": request.POST.get("active_years") or 5,
                    "inactive_years": request.POST.get("inactive_years") or 5,
                    "description": request.POST.get("description", "").strip(),
                },
            )
            messages.success(request, "Jadwal retensi disimpan.")
        except ApiError as exc:
            messages.error(request, exc.detail)
        return redirect("retention")

    try:
        schedules = api.get("retention-schedules/", {"page_size": 100})
        due = api.get("retention/due/", {"within_days": 365})
        categories = api.get("categories/", {"page_size": 100})
    except ApiError as exc:
        return _error_page(request, exc)

    return render(
        request,
        "portal/retention.html",
        {
            "schedules": schedules.get("results", []),
            "due": due,
            "categories": categories.get("results", []),
            "page_title": "Retensi",
            "active": "retention",
        },
    )


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------
@api_login_required
def audit_log(request):
    api = get_api_client(request)
    params = {"page": request.GET.get("page", 1), "page_size": 15}
    for key in ["action", "search"]:
        if request.GET.get(key):
            params[key] = request.GET[key]
    try:
        data = api.get("audit-logs/", params)
    except ApiError as exc:
        if exc.status_code == 403:
            return _error_page(request, ApiError(403, "Hanya administrator yang dapat melihat jejak audit."), 403)
        return _error_page(request, exc)
    return render(
        request,
        "portal/audit.html",
        {
            "data": data,
            "filters": request.GET,
            "actions": AUDIT_ACTIONS,
            "page_title": "Jejak Audit",
            "active": "audit",
        },
    )


# ---------------------------------------------------------------------------
# Laporan
# ---------------------------------------------------------------------------
@api_login_required
def reports(request):
    api = get_api_client(request)
    params = {}
    for key in ["status", "classification", "category"]:
        if request.GET.get(key):
            params[key] = request.GET[key]
    try:
        stats = api.get("dashboard/stats/")
        categories = api.get("categories/", {"page_size": 100})
    except ApiError as exc:
        return _error_page(request, exc)
    return render(
        request,
        "portal/reports.html",
        {
            "stats": stats,
            "categories": categories.get("results", []),
            "filters": request.GET,
            "page_title": "Laporan",
            "active": "reports",
        },
    )


@api_login_required
def report_download(request):
    api = get_api_client(request)
    params = {k: request.GET[k] for k in ["status", "classification", "category"] if request.GET.get(k)}
    try:
        content = api.raw("reports/archives.csv", params)
    except ApiError as exc:
        messages.error(request, exc.detail)
        return redirect("reports")
    response = HttpResponse(content, content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="laporan-arsip.csv"'
    return response


# ---------------------------------------------------------------------------
# Notifikasi & profil
# ---------------------------------------------------------------------------
@api_login_required
def notifications(request):
    api = get_api_client(request)
    if request.method == "POST":
        try:
            if request.POST.get("action") == "read-all":
                result = api.post("notifications/read-all/")
                messages.success(request, result.get("message", "Notifikasi diperbarui."))
            else:
                api.post(f"notifications/{request.POST.get('id')}/read/")
        except ApiError as exc:
            messages.error(request, exc.detail)
        return redirect("notifications")

    try:
        data = api.get("notifications/", {"page_size": 20})
    except ApiError as exc:
        return _error_page(request, exc)
    return render(
        request,
        "portal/notifications.html",
        {"data": data, "page_title": "Notifikasi", "active": "notifications"},
    )


@api_login_required
def profile(request):
    api = get_api_client(request)
    if request.method == "POST":
        try:
            updated = api.patch(
                "auth/me/",
                {
                    "full_name": request.POST.get("full_name", "").strip(),
                    "unit": request.POST.get("unit", "").strip(),
                    "phone": request.POST.get("phone", "").strip(),
                },
            )
        except ApiError as exc:
            messages.error(request, exc.detail)
        else:
            request.session["user"] = updated
            messages.success(request, "Profil diperbarui.")
        return redirect("profile")

    try:
        me = api.get("auth/me/")
    except ApiError as exc:
        return _error_page(request, exc)
    return render(
        request,
        "portal/profile.html",
        {"me": me, "page_title": "Profil", "active": "profile"},
    )