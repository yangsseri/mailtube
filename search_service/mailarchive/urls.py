from django.urls import path
from . import views

app_name = "mailarchive"
urlpatterns = [
    path("", views.search, name="search"),
    path("audit/", views.audit_log, name="audit_log"),
    path("operations/", views.operations_home, name="operations_home"),
    path("operations/parse-failures/", views.parse_failures, name="parse_failures"),
    path("operations/image-profiler/", views.image_profiler, name="image_profiler"),
    path("operations/evidence/", views.evidence_center, name="evidence_center"),
    path("operations/settings/", views.system_settings, name="system_settings"),
    path("mail/<int:pk>/", views.detail, name="detail"),
    path("mail/<int:pk>/body-html/", views.body_html, name="body_html"),
    path("mail/<int:pk>/inline/", views.inline_image, name="inline_image"),
    path("mail/<int:pk>/mime/", views.mime_source, name="mime_source"),
    path("mail/<int:pk>/eml/", views.download_eml, name="download_eml"),
    path("mail/<int:pk>/attachment/<int:attachment_id>/", views.download_attachment, name="download_attachment"),
    path("mail/<int:pk>/attachment/<int:attachment_id>/preview/", views.preview_attachment, name="preview_attachment"),
]
