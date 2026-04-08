"""
apps/empresas/management/commands/seed_dev_data.py

Crea datos iniciales para desarrollo:
  - 1 Empresa (Palavecino Seguridad S.R.L.)
  - 1 Usuario dueño  (duenio@test.com / admin1234)
  - 1 Usuario vendedor (vendedor@test.com / admin1234)
  - 2 Clientes de ejemplo
  - 1 Plantilla de cotización completa con fórmula real

Uso: python manage.py seed_dev_data
Es idempotente: si los datos ya existen, no los duplica.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.empresas.models import Empresa, Usuario
from apps.cotizaciones.models import Cliente, PlantillaCotizacion


PLANTILLA_VARIABLES = [
    {
        "id": "n_guardias",
        "tipo": "numero",
        "label": "Cantidad de guardias",
        "requerido": True,
        "valor_default": 2,
        "min": 1,
        "max": 50,
        "opciones": None,
    },
    {
        "id": "turno",
        "tipo": "seleccion",
        "label": "Turno",
        "requerido": True,
        "valor_default": "diurno",
        "min": None,
        "max": None,
        "opciones": ["diurno", "nocturno", "feriado"],
    },
    {
        "id": "zona",
        "tipo": "seleccion",
        "label": "Zona geográfica",
        "requerido": True,
        "valor_default": "GBA",
        "min": None,
        "max": None,
        "opciones": ["GBA", "CABA", "interior"],
    },
    {
        "id": "incluye_equipamiento",
        "tipo": "booleano",
        "label": "¿Incluye equipamiento?",
        "requerido": False,
        "valor_default": False,
        "min": None,
        "max": None,
        "opciones": None,
    },
]

PLANTILLA_TABLA_VALORES = {
    "costo_mo_base": {
        "diurno": 850.0,
        "nocturno": 1100.0,
        "feriado": 1450.0,
    },
    "coef_zona": {
        "GBA": 1.0,
        "CABA": 1.15,
        "interior": 0.90,
    },
    "costo_equipamiento_por_guardia": 120.0,
    "margen": 0.30,
}

# La fórmula usa asteval. Las variables del contexto son:
#   - Los IDs de variables_config (n_guardias, turno, zona, incluye_equipamiento)
#   - tabla_valores (el dict completo)
PLANTILLA_FORMULA = (
    "tabla_valores['costo_mo_base'][turno] * n_guardias "
    "* tabla_valores['coef_zona'][zona] "
    "* (1 + tabla_valores['margen']) "
    "+ (tabla_valores['costo_equipamiento_por_guardia'] * n_guardias "
    "   if incluye_equipamiento else 0)"
)

PLANTILLA_FORMULA_LEGIBLE = (
    "Costo MO (según turno) × Cant. guardias × Coef. zona × (1 + Margen) "
    "+ Costo equipamiento × Cant. guardias (si aplica)"
)


class Command(BaseCommand):
    help = "Crea datos de desarrollo para CotizaRápido"

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("🌱 Seeding datos de desarrollo...\n")

        # --- Empresa ---
        empresa, created = Empresa.objects.get_or_create(
            cuit="20-12345678-9",
            defaults={
                "nombre": "Palavecino Seguridad S.R.L.",
                "plan": Empresa.Plan.BUSINESS,
            }
        )
        self._log(created, "Empresa", empresa.nombre)

        # --- Usuario dueño ---
        duenio, created = Usuario.objects.get_or_create(
            username="duenio@test.com",
            defaults={
                "email": "duenio@test.com",
                "first_name": "Roberto",
                "last_name": "Palavecino",
                "empresa": empresa,
                "rol": Usuario.Rol.DUENIO,
                "is_staff": True,  # Acceso al admin Django
            }
        )
        if created:
            duenio.set_password("admin1234")
            duenio.save()
        self._log(created, "Usuario dueño", duenio.username)

        # --- Usuario vendedor ---
        vendedor, created = Usuario.objects.get_or_create(
            username="vendedor@test.com",
            defaults={
                "email": "vendedor@test.com",
                "first_name": "Marcelo",
                "last_name": "García",
                "empresa": empresa,
                "rol": Usuario.Rol.VENDEDOR,
            }
        )
        if created:
            vendedor.set_password("admin1234")
            vendedor.save()
        self._log(created, "Usuario vendedor", vendedor.username)

        # --- Clientes ---
        for nombre, contacto, email in [
            ("Frigorífico del Sur S.A.", "Juan Moreira", "jmoreira@frigosur.com"),
            ("Logística Patagónica S.R.L.", "Ana Bustamante", "abustamante@logpat.com"),
        ]:
            cliente, created = Cliente.objects.get_or_create(
                empresa=empresa,
                nombre_empresa=nombre,
                defaults={
                    "nombre_contacto": contacto,
                    "email": email,
                }
            )
            self._log(created, "Cliente", nombre)

        # --- Plantilla ---
        plantilla, created = PlantillaCotizacion.objects.get_or_create(
            empresa=empresa,
            nombre="Servicio de Vigilancia",
            defaults={
                "descripcion": "Cotización estándar para servicios de vigilancia privada.",
                "variables_config": PLANTILLA_VARIABLES,
                "tabla_valores": PLANTILLA_TABLA_VALORES,
                "formula_evaluable": PLANTILLA_FORMULA,
                "formula_legible": PLANTILLA_FORMULA_LEGIBLE,
                "activa": True,
            }
        )
        self._log(created, "Plantilla", plantilla.nombre)

        self.stdout.write(self.style.SUCCESS("\n✅ Seed completado.\n"))
        self.stdout.write("   Credenciales de acceso:")
        self.stdout.write("   Dueño:    duenio@test.com   / admin1234")
        self.stdout.write("   Vendedor: vendedor@test.com / admin1234")
        self.stdout.write(f"   Admin Django: http://localhost:8000/admin/\n")

    def _log(self, created: bool, tipo: str, nombre: str):
        if created:
            self.stdout.write(f"   ✔ {tipo} creado: {nombre}")
        else:
            self.stdout.write(f"   · {tipo} ya existía: {nombre}")
