def app_context(request):
    """Data yang selalu tersedia di template (pengguna & menu aktif)."""
    user = request.session.get("user")
    return {
        "current_user": user,
        "current_path": request.path,
        "is_archivist": bool(user and user.get("role") in {"admin", "archivist"}),
        "is_admin": bool(user and user.get("role") == "admin"),
    }