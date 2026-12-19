from django.urls import path
from django.contrib.auth.views import LogoutView
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.login_view, name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("module/<str:key>/", views.module_list, name="module_list"),
    path("module/<str:key>/add/", views.module_edit, name="module_add"),
    path("module/<str:key>/<int:pk>/edit/", views.module_edit, name="module_edit"),
    path("module/<str:key>/<int:pk>/delete/", views.module_delete, name="module_delete"),
    path("module/<str:key>/export/", views.module_export, name="module_export"),
    path("library/request/<int:book_id>/", views.request_book, name="request_book"),
    path("library/circulate/<int:pk>/<str:action>/", views.circulate, name="circulate"),
    path("library/book/<int:pk>/qr/", views.book_qr, name="book_qr"),
    path("attendance/mark/", views.mark_attendance, name="mark_attendance"),
    path("analytics/", views.analytics, name="analytics"),
    path("search/", views.global_search, name="global_search"),
]
