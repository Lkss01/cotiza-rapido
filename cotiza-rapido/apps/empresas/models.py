"""
apps/empresas/models.py
Tenant central (Empresa) y Usuario customizado.
"""
import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class Empresa(models.Model):
    """
    El tenant raíz del sistema. Cada objeto de negocio apunta a una Empresa.
    Punto de entrada único para exportación soberana: empresa.cotizaciones.all(), etc.
    """

    nombre = models.CharField(max_length=200)
    cuit = models.CharField(
        max_length=13, unique=True, blank=True, null=True,
        help_text="Formato: XX-XXXXXXXX-X"
    )

    class Plan(models.TextChoices):
        STARTER    = "starter",    "Starter (2 vendedores, 30 cot/mes)"
        BUSINESS   = "business",   "Business (5 vendedores, ilimitadas)"
        ENTERPRISE = "enterprise", "Enterprise (ilimitado + API)"

    plan = models.CharField(max_length=20, choices=Plan.choices, default=Plan.STARTER)
    activa = models.BooleanField(default=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Empresa"
        verbose_name_plural = "Empresas"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.cuit or 'sin CUIT'})"


class Usuario(AbstractUser):
    """
    Reemplaza al User de Django. Agrega rol y FK al tenant.
    IMPORTANTE: AUTH_USER_MODEL = 'empresas.Usuario' debe estar en settings
    antes de la primera migración.
    """

    class Rol(models.TextChoices):
        DUENIO   = "duenio",   "Dueño / Admin"
        VENDEDOR = "vendedor", "Vendedor"
        CONTADOR = "contador", "Contador (solo lectura)"

    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.CASCADE,
        related_name="usuarios",
        null=True, blank=True,
        help_text="NULL únicamente para superusuarios staff del SaaS."
    )
    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.VENDEDOR)
    telefono = models.CharField(max_length=30, blank=True)

    # Magic link para login sin contraseña (vendedores de campo)
    magic_link_token = models.UUIDField(null=True, blank=True, unique=True)
    magic_link_expira_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Usuario"
        verbose_name_plural = "Usuarios"

    def __str__(self):
        return f"{self.get_full_name() or self.username} [{self.get_rol_display()}]"

    @property
    def es_duenio(self):
        return self.rol == self.Rol.DUENIO

    @property
    def es_vendedor(self):
        return self.rol == self.Rol.VENDEDOR
