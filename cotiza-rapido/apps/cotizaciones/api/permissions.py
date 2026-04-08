"""
apps/cotizaciones/api/permissions.py

Permisos custom basados en el rol del Usuario.
Se usan en los ViewSets para controlar quién puede hacer qué.

Reglas de negocio:
- Solo el Dueño puede crear/editar/borrar Plantillas.
- El Vendedor puede leer plantillas y crear Cotizaciones.
- El Contador solo puede leer.
"""
from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsDuenio(BasePermission):
    """Permite acceso total solo a usuarios con rol 'duenio'."""

    message = "Solo el administrador de la empresa puede realizar esta acción."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.rol == "duenio"
        )


class IsDuenioOrReadOnly(BasePermission):
    """
    Lectura: cualquier usuario autenticado de la empresa.
    Escritura: solo el dueño.
    """

    message = "Solo el administrador puede modificar este recurso."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.rol == "duenio"


class IsVendedorOrDuenio(BasePermission):
    """Permite acceso a vendedores y dueños. Bloquea contadores."""

    message = "Se requiere rol de vendedor o administrador."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.rol in ("duenio", "vendedor")
        )