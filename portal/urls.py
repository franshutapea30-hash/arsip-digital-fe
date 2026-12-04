from django.urls import path

from portal import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("register/", views.register_view, name="register"),
    path("archives/", views.archive_list, name="archive_list"),
    path("archives/new/", views.archive_create, name="archive_create"),
    path("archives/<int:pk>/", views.archive_detail, name="archive_detail"),
    path("archives/<int:pk>/edit/", views.archive_edit, name="archive_edit"),
    path("archives/<int:pk>/delete/", views.archive_delete, name="archive_delete"),
    path("archives/<int:pk>/upload/", views.archive_upload, name="archive_upload"),
    path("archives/<int:pk>/download/", views.archive_download, name="archive_download"),
    path("archives/<int:pk>/verify/", views.archive_verify, name="archive_verify"),
    path("categories/", views.category_list, name="category_list"),
    path("loans/", views.loan_list, name="loan_list"),
    path("retention/", views.retention, name="retention"),
    path("audit/", views.audit_log, name="audit"),
    path("reports/", views.reports, name="reports"),
    path("reports/download/", views.report_download, name="report_download"),
    path("notifications/", views.notifications, name="notifications"),
    path("profile/", views.profile, name="profile"),
]