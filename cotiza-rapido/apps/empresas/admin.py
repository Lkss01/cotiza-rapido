from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Empresa, Usuario


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "cuit", "plan", "activa", "creada_en"]
    list_filter = ["plan", "activa"]
    search_fields = ["nombre", "cuit"]


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    # Agrega los campos custom al formulario del admin
    fieldsets = UserAdmin.fieldsets + (
        ("CotizaRápido", {"fields": ("empresa", "rol", "telefono")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("CotizaRápido", {"fields": ("empresa", "rol")}),
    )
    list_display = ["username", "email", "empresa", "rol", "is_active"]
    list_filter = ["rol", "empresa", "is_active"]
    search_fields = ["username", "email", "empresa__nombre"]
