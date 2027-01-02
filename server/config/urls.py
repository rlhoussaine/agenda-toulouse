"""Addresses of the server. All the others are pages generated every night."""

from django.contrib import admin
from django.urls import include, path

from accounts import views

urlpatterns = [
    path("compte/", views.account, name="account"),
    path("compte/supprimer/", views.delete_account, name="delete_account"),
    path("compte/", include("allauth.urls")),
    path("gestion/", admin.site.urls),
]
