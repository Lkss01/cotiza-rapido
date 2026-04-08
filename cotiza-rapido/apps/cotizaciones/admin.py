from django.contrib import admin
from .models import Cliente, PlantillaCotizacion, Cotizacion, ContraOferta, EventoCotizacion


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ["nombre_empresa", "nombre_contacto", "email", "empresa"]
    list_filter = ["empresa"]
    search_fields = ["nombre_empresa", "email"]


@admin.register(PlantillaCotizacion)
class PlantillaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "empresa", "version", "activa", "actualizada_en"]
    list_filter = ["empresa", "activa"]
    search_fields = ["nombre"]
    readonly_fields = ["version", "creada_en", "actualizada_en"]


class EventoInline(admin.TabularInline):
    model = EventoCotizacion
    extra = 0
    readonly_fields = ["tipo", "usuario", "metadata", "ocurrido_en"]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False  # El log es solo lectura desde el admin


class ContraOfertaInline(admin.TabularInline):
    model = ContraOferta
    extra = 0
    readonly_fields = ["valores_propuestos", "precio_propuesto", "mensaje_cliente", "creada_en"]


@admin.register(Cotizacion)
class CotizacionAdmin(admin.ModelAdmin):
    list_display = [
        "nombre_cliente_snapshot", "empresa", "vendedor",
        "precio_a_mostrar", "estado", "creada_en"
    ]
    list_filter = ["estado", "empresa"]
    search_fields = ["nombre_cliente_snapshot", "email_cliente_snapshot"]
    readonly_fields = [
        "id", "token_publico", "plantilla_snapshot", "valores_ingresados",
        "precio_calculado", "ultima_vista_cliente", "creada_en", "actualizada_en"
    ]
    inlines = [ContraOfertaInline, EventoInline]
