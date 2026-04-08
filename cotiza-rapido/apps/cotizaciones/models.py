"""
apps/cotizaciones/models.py
Plantillas dinámicas, Cotizaciones con snapshot inmutable,
Contra-ofertas y log de eventos.
"""
import uuid

from django.db import models
from django.utils import timezone

from apps.empresas.models import Empresa, Usuario


class Cliente(models.Model):
    """Directorio de clientes del tenant."""

    empresa = models.ForeignKey(
        Empresa, on_delete=models.CASCADE, related_name="clientes"
    )
    nombre_empresa = models.CharField(max_length=200)
    nombre_contacto = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    telefono = models.CharField(max_length=30, blank=True)
    notas = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Cliente"
        verbose_name_plural = "Clientes"
        ordering = ["nombre_empresa"]
        constraints = [
            models.UniqueConstraint(
                fields=["empresa", "nombre_empresa"],
                name="unique_cliente_por_empresa"
            )
        ]

    def __str__(self):
        return f"{self.nombre_empresa}"


class PlantillaCotizacion(models.Model):
    """
    Define la estructura dinámica de un tipo de presupuesto.
    Contiene variables configurables (JSONB) y la fórmula de precio.

    variables_config — Array de objetos, uno por campo del formulario:
    [
      {
        "id": "n_guardias",        # Usado en la fórmula. Snake_case, sin espacios.
        "tipo": "numero",          # "numero" | "seleccion" | "booleano"
        "label": "Cant. guardias", # Lo que ve el vendedor
        "requerido": true,
        "valor_default": 1,
        "min": 1,                  # Solo tipo "numero"
        "max": 50,                 # Solo tipo "numero"
        "opciones": null           # Solo tipo "seleccion": ["diurno", "nocturno"]
      }
    ]

    tabla_valores — Dict de coeficientes y constantes usadas en la fórmula:
    {
      "costo_mo_base": {"diurno": 850.0, "nocturno": 1100.0, "feriado": 1450.0},
      "coef_zona":     {"GBA": 1.0, "CABA": 1.15, "interior": 0.90},
      "margen":        0.30
    }

    formula_evaluable — Expresión evaluada con asteval (safe eval).
      Usa los IDs de variables_config como variables y las claves de
      tabla_valores como dict. Ejemplo:
      "tabla_valores['costo_mo_base'][turno] * n_guardias * tabla_valores['coef_zona'][zona] * (1 + tabla_valores['margen'])"

    formula_legible — Versión en lenguaje natural para el dueño, sin sintaxis Python.
      Ejemplo: "Costo MO (según turno) × Cant. guardias × Coef. zona × (1 + Margen)"
    """

    empresa = models.ForeignKey(
        Empresa, on_delete=models.CASCADE, related_name="plantillas"
    )
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)
    activa = models.BooleanField(default=True)

    variables_config = models.JSONField(
        default=list,
        help_text="Array JSON con la definición de cada variable del formulario."
    )
    tabla_valores = models.JSONField(
        default=dict,
        help_text="Dict JSON con coeficientes y constantes para la fórmula."
    )
    formula_evaluable = models.TextField(
        help_text="Fórmula evaluada con asteval. Usa los IDs de variables_config."
    )
    formula_legible = models.TextField(
        blank=True,
        help_text="Versión legible de la fórmula para mostrar al dueño."
    )

    # Se incrementa automáticamente si cambia formula_evaluable o tabla_valores.
    # Las cotizaciones guardan este número en su snapshot para trazabilidad.
    version = models.PositiveIntegerField(default=1)

    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Plantilla de Cotización"
        verbose_name_plural = "Plantillas de Cotización"
        ordering = ["-creada_en"]

    def __str__(self):
        return f"{self.nombre} v{self.version} — {self.empresa.nombre}"

    def save(self, *args, **kwargs):
        """Incrementa versión si cambian los campos que afectan el cálculo."""
        if self.pk:
            original = PlantillaCotizacion.objects.filter(pk=self.pk).first()
            if original:
                if (
                    original.formula_evaluable != self.formula_evaluable
                    or original.tabla_valores != self.tabla_valores
                ):
                    self.version += 1
        super().save(*args, **kwargs)

    def build_snapshot(self) -> dict:
        """
        Retorna un dict con el estado actual de la plantilla.
        Se llama al crear una Cotización para guardar el snapshot inmutable.
        """
        return {
            "id": self.pk,
            "nombre": self.nombre,
            "version": self.version,
            "variables_config": self.variables_config,
            "tabla_valores": self.tabla_valores,
            "formula_evaluable": self.formula_evaluable,
            "formula_legible": self.formula_legible,
        }


class Cotizacion(models.Model):
    """
    Documento generado por un vendedor a partir de una plantilla.

    TRAZABILIDAD INMUTABLE:
    - `plantilla` (FK SET_NULL): mantiene referencia al origen para analytics.
    - `plantilla_snapshot` (JSONB): copia inmutable de la plantilla al momento
      de creación. Es la fuente de verdad. Nunca se recalcula.
    - `valores_ingresados` (JSONB): los inputs del vendedor, también inmutables.

    El UUID como PK evita enumeración de recursos en URLs públicas.
    El `token_publico` es el que viaja en el link al cliente (separado del PK
    para poder revocarlo sin cambiar la URL del documento).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    empresa = models.ForeignKey(
        Empresa, on_delete=models.CASCADE, related_name="cotizaciones"
    )
    plantilla = models.ForeignKey(
        PlantillaCotizacion,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="cotizaciones"
    )
    vendedor = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="cotizaciones_creadas"
    )
    cliente = models.ForeignKey(
        Cliente,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="cotizaciones"
    )

    # Snapshot del cliente al momento de envío
    nombre_cliente_snapshot = models.CharField(max_length=200, blank=True)
    email_cliente_snapshot = models.EmailField(blank=True)

    # Snapshot completo de la plantilla (inmutable desde la creación)
    plantilla_snapshot = models.JSONField(
        default=dict,
        help_text="Copia inmutable de PlantillaCotizacion.build_snapshot() al crear."
    )

    # Inputs del vendedor (inmutables)
    valores_ingresados = models.JSONField(
        default=dict,
        help_text="Dict con los valores elegidos por el vendedor. Ej: {'n_guardias': 3, 'turno': 'nocturno'}"
    )

    # Precio calculado al momento de creación. NO se recalcula.
    precio_calculado = models.DecimalField(max_digits=14, decimal_places=2)

    # Ajuste manual opcional del vendedor (descuento/markup)
    precio_final = models.DecimalField(
        max_digits=14, decimal_places=2,
        null=True, blank=True,
        help_text="Si es NULL, se usa precio_calculado como precio final."
    )
    notas_precio = models.TextField(blank=True)

    class Estado(models.TextChoices):
        BORRADOR   = "borrador",   "Borrador"
        ENVIADA    = "enviada",    "Enviada al cliente"
        VISTA      = "vista",      "Vista por el cliente"
        NEGOCIANDO = "negociando", "En negociación"
        ACEPTADA   = "aceptada",   "Aceptada"
        RECHAZADA  = "rechazada",  "Rechazada"
        VENCIDA    = "vencida",    "Vencida"

    estado = models.CharField(
        max_length=20, choices=Estado.choices, default=Estado.BORRADOR
    )

    # Token para el portal público del cliente (sin autenticación)
    token_publico = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    vence_en = models.DateTimeField(null=True, blank=True)
    pdf = models.FileField(upload_to="cotizaciones/pdfs/", blank=True, null=True)
    notas_internas = models.TextField(blank=True)

    # Desnormalización defensiva: última vez que el cliente abrió el link.
    # Se actualiza via señal al crear un EventoCotizacion de tipo VISTA_CLIENTE.
    # Evita el subquery correlacionado en el dashboard (ver análisis de riesgos).
    ultima_vista_cliente = models.DateTimeField(null=True, blank=True)

    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Cotización"
        verbose_name_plural = "Cotizaciones"
        ordering = ["-creada_en"]
        indexes = [
            models.Index(
                fields=["empresa", "estado", "-creada_en"],
                name="idx_cotizacion_empresa_estado"
            ),
            models.Index(
                fields=["vendedor", "estado"],
                name="idx_cotizacion_vendedor"
            ),
            models.Index(
                fields=["token_publico"],
                name="idx_cotizacion_token"
            ),
        ]

    def __str__(self):
        return f"Cot. {self.nombre_cliente_snapshot} — ${self.precio_a_mostrar} [{self.get_estado_display()}]"

    @property
    def precio_a_mostrar(self):
        return self.precio_final if self.precio_final is not None else self.precio_calculado


class ContraOferta(models.Model):
    """
    Propuesta alternativa del cliente desde el portal público.
    No modifica la cotización original — es un registro separado
    que el vendedor puede aceptar o rechazar.
    """

    cotizacion = models.ForeignKey(
        Cotizacion, on_delete=models.CASCADE, related_name="contra_ofertas"
    )
    valores_propuestos = models.JSONField(default=dict)
    precio_propuesto = models.DecimalField(max_digits=14, decimal_places=2)
    mensaje_cliente = models.TextField(blank=True)

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        ACEPTADA  = "aceptada",  "Aceptada"
        RECHAZADA = "rechazada", "Rechazada"

    estado = models.CharField(
        max_length=20, choices=Estado.choices, default=Estado.PENDIENTE
    )
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Contra-oferta"
        verbose_name_plural = "Contra-ofertas"
        ordering = ["-creada_en"]

    def __str__(self):
        return f"ContraOferta ${self.precio_propuesto} — {self.cotizacion}"


class EventoCotizacion(models.Model):
    """
    Log de auditoría append-only. Solo inserts, nunca updates.
    Registra el ciclo de vida completo del documento.

    metadata — Dict con contexto del evento:
      VISTA_CLIENTE:    {"ip": "...", "user_agent": "..."}
      PRECIO_AJUSTADO:  {"precio_anterior": 1200, "precio_nuevo": 1050, "motivo": "..."}
      CONTRA_OFERTA:    {"contra_oferta_id": 42}
    """

    cotizacion = models.ForeignKey(
        Cotizacion, on_delete=models.CASCADE, related_name="eventos"
    )

    class TipoEvento(models.TextChoices):
        CREADA          = "creada",          "Cotización creada"
        ENVIADA         = "enviada",         "Enviada al cliente"
        VISTA_CLIENTE   = "vista_cliente",   "Abierta por el cliente"
        DESCARGADA_PDF  = "descargada_pdf",  "PDF descargado"
        CONTRA_OFERTA   = "contra_oferta",   "Contra-oferta recibida"
        ACEPTADA        = "aceptada",        "Aceptada"
        RECHAZADA       = "rechazada",       "Rechazada"
        PRECIO_AJUSTADO = "precio_ajustado", "Precio ajustado manualmente"
        VENCIDA         = "vencida",         "Vencida automáticamente"

    tipo = models.CharField(max_length=30, choices=TipoEvento.choices)
    metadata = models.JSONField(default=dict)
    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="eventos_generados",
        help_text="NULL si el evento fue generado por el cliente o un proceso automático."
    )
    ocurrido_en = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Evento de Cotización"
        verbose_name_plural = "Eventos de Cotizaciones"
        ordering = ["ocurrido_en"]
        indexes = [
            models.Index(
                fields=["cotizacion", "tipo"],
                name="idx_evento_cotizacion_tipo"
            ),
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} — {self.ocurrido_en:%d/%m/%Y %H:%M}"
