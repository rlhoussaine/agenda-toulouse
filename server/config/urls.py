"""Addresses of the server. All the others are pages generated every night."""

from django.contrib import admin
from django.urls import include, path

from accounts import views
from audience import views as audience
from favourites.views import favourites
from reviews import views as reviews

urlpatterns = [
    path("compte/", views.account, name="account"),
    path("compte/favoris/", favourites, name="favourites"),
    path("compte/avis/", reviews.reviews, name="reviews"),
    path("compte/avis/donner/", reviews.save_review, name="save_review"),
    path("compte/avis/totaux/", reviews.totals, name="totals"),
    path("compte/supprimer/", views.delete_account, name="delete_account"),
    path("compte/", include("allauth.urls")),
    path("compte/visite/", audience.count, name="count"),
    path("gestion/statistiques/", audience.private_statistics, name="statistics"),
    path("gestion/", admin.site.urls),
]
