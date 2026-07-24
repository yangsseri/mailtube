from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

admin.site.site_header = "MailTube 관리"
admin.site.site_title = "MailTube 관리"
admin.site.index_title = "시스템 관리"
admin.site.login_template = "mailarchive/login.html"

urlpatterns = [
    path("login/", auth_views.LoginView.as_view(template_name="mailarchive/login.html", redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(next_page="/login/?logged_out=1"), name="logout"),
    path("admin/", admin.site.urls),
    path("", include("mailarchive.urls")),
]
