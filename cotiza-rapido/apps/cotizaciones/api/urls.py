"""
apps/cotizaciones/api/urls.py
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    ClienteViewSet,
    PlantillaViewSet,
    CotizacionViewSet,
    CotizacionPublicaView,
    ContraOfertaPublicaView,
)

router = DefaultRouter()
router.register("clientes", ClienteViewSet, basename="cliente")
router.register("plantillas", PlantillaViewSet, basename="plantilla")
router.register("cotizaciones", CotizacionViewSet, basename="cotizacion")

urlpatterns = [
    path("", include(router.urls)),

    # Portal público del cliente — sin autenticación
    path(
        "public/cotizacion/<uuid:token>/",
        CotizacionPublicaView.as_view(),
        name="cotizacion-publica",
    ),
    path(
        "public/cotizacion/<uuid:token>/contra-oferta/",
        ContraOfertaPublicaView.as_view(),
        name="contra-oferta-publica",
    ),
]