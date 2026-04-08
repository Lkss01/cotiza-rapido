"""
apps/cotizaciones/api/mixins.py

TenantQuerysetMixin — el guardián del multi-tenant.

PROPÓSITO:
Garantiza que CUALQUIER ViewSet que herede este mixin solo pueda
ver, modificar o borrar objetos que pertenezcan a la empresa del
usuario autenticado. Sin esto, un usuario de la Empresa A podría
leer o modificar datos de la Empresa B si conoce el ID.

USO:
    class PlantillaViewSet(TenantQuerysetMixin, ModelViewSet):
        queryset = PlantillaCotizacion.objects.all()
        tenant_field = "empresa"  # Por defecto. Cambiar si el campo se llama distinto.

IMPORTANTE:
El mixin asume que el modelo tiene un ForeignKey a `Empresa` cuyo
nombre de campo es `tenant_field`. Si el modelo tiene la FK de empresa
bajo otro nombre (ej: "propietario"), se puede sobreescribir.
"""
from django.core.exceptions import ImproperlyConfigured


class TenantQuerysetMixin:
    """
    Filtra automáticamente el queryset por la empresa del usuario autenticado.
    Debe ir ANTES de ModelViewSet en el MRO:
        class MiViewSet(TenantQuerysetMixin, ModelViewSet): ...
    """

    # Nombre del campo FK a Empresa en el modelo. Sobreescribir si es distinto.
    tenant_field = "empresa"

    def get_queryset(self):
        """
        Intercepta el queryset base y agrega el filtro de tenant.
        También aplica select_related preventivo para evitar N+1.
        """
        qs = super().get_queryset()

        user = self.request.user

        # Superusuarios staff del SaaS (sin empresa asignada) ven todo.
        # Útil para soporte/debugging. En producción, restringir más.
        if user.is_superuser and user.empresa is None:
            return qs

        if user.empresa is None:
            # Usuario autenticado pero sin empresa asignada: no ve nada.
            return qs.none()

        filtro = {self.tenant_field: user.empresa}
        return qs.filter(**filtro)

    def perform_create(self, serializer):
        """
        Al crear un objeto, inyecta automáticamente la empresa del usuario.
        El serializer NO debe requerir el campo 'empresa' — lo ponemos nosotros.
        """
        if self.tenant_field == "empresa":
            serializer.save(empresa=self.request.user.empresa)
        else:
            # Si el campo tiene otro nombre, el ViewSet hijo debe sobreescribir esto.
            super().perform_create(serializer)