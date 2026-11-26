from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    # Página 1 - Visão geral: http://127.0.0.1:8000/
    path("", views.index, name="index"),
    # Página 2 - Quando e como os acidentes acontecem: http://127.0.0.1:8000/perfil/
    path("perfil/", views.perfil, name="perfil"),
    # Páginas 3 a 7 - vias, vitimas, regionais, estados, fatores: http://127.0.0.1:8000/vias/ ...
    path("<slug:slug>/", views.ficha, name="ficha"),
]
