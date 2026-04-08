"""
apps/cotizaciones/api/serializers.py
"""
from rest_framework import serializers

from apps.cotizaciones.models import (
    Cliente,
    ContraOferta,
    Cotizacion,
    EventoCotizacion,
    PlantillaCotizacion,
)
from apps.cotizaciones.formula_engine import (
    validar_formula_sintaxis,
    FormulaSintaxisError,
)

# ---------------------------------------------------------------------------
# Helpers de validación JSONB (sin cambios respecto al Sprint 2)
# ---------------------------------------------------------------------------

TIPOS_VARIABLE_VALIDOS = {"numero", "seleccion", "booleano"}


def _validar_variable_config(variable: dict, index: int) -> None:
    errores = {}
    for campo in ("id", "tipo", "label"):
        if not variable.get(campo):
            errores[campo] = f"El campo '{campo}' es obligatorio."
    tipo = variable.get("tipo")
    if tipo and tipo not in TIPOS_VARIABLE_VALIDOS:
        errores["tipo"] = f"Tipo inválido: '{tipo}'."
    if tipo == "seleccion":
        opciones = variable.get("opciones")
        if not opciones or not isinstance(opciones, list) or len(opciones) < 2:
            errores["opciones"] = "Las variables de selección necesitan al menos 2 opciones."
    var_id = variable.get("id", "")
    if var_id and not var_id.replace("_", "").isalnum():
        errores["id"] = f"El ID '{var_id}' solo puede tener letras, números y guiones bajos."
    if var_id and var_id[0].isdigit():
        errores["id"] = f"El ID '{var_id}' no puede comenzar con un número."
    if errores:
        raise serializers.ValidationError({f"variables_config[{index}]": errores})


# ---------------------------------------------------------------------------
# Cliente
# ---------------------------------------------------------------------------

class ClienteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cliente
        fields = ["id", "nombre_empresa", "nombre_contacto", "email", "telefono", "notas", "creado_en"]
        read_only_fields = ["id", "creado_en"]


# ---------------------------------------------------------------------------
# Plantilla
# ---------------------------------------------------------------------------

class PlantillaListSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlantillaCotizacion
        fields = ["id", "nombre", "descripcion", "activa", "version", "creada_en", "actualizada_en"]
        read_only_fields = ["id", "version", "creada_en", "actualizada_en"]


class PlantillaDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlantillaCotizacion
        fields = [
            "id", "nombre", "descripcion", "activa",
            "variables_config", "tabla_valores",
            "formula_evaluable", "formula_legible",
            "version", "creada_en", "actualizada_en",
        ]
        read_only_fields = ["id", "version", "creada_en", "actualizada_en"]

    def validate_variables_config(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("variables_config debe ser un array JSON.")
        if len(value) == 0:
            raise serializers.ValidationError("La plantilla debe tener al menos una variable.")
        ids_vistos = set()
        for i, variable in enumerate(value):
            if not isinstance(variable, dict):
                raise serializers.ValidationError(f"variables_config[{i}] debe ser un objeto JSON.")
            _validar_variable_config(variable, i)
            var_id = variable.get("id")
            if var_id in ids_vistos:
                raise serializers.ValidationError(f"El ID '{var_id}' está duplicado.")
            ids_vistos.add(var_id)
        return value

    def validate_tabla_valores(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("tabla_valores debe ser un objeto JSON.")
        return value

    def validate(self, data):
        formula = data.get("formula_evaluable", getattr(self.instance, "formula_evaluable", None))
        variables = data.get("variables_config", getattr(self.instance, "variables_config", None))
        tabla = data.get("tabla_valores", getattr(self.instance, "tabla_valores", None))
        if formula and variables and tabla is not None:
            try:
                validar_formula_sintaxis(formula, variables, tabla)
            except FormulaSintaxisError as e:
                raise serializers.ValidationError({"formula_evaluable": str(e)})
        return data


# ---------------------------------------------------------------------------
# Preview
# ---------------------------------------------------------------------------

class PreviewPrecioSerializer(serializers.Serializer):
    valores_ingresados = serializers.DictField(child=serializers.JSONField())


# ---------------------------------------------------------------------------
# Evento (solo lectura, para el historial de la cotización)
# ---------------------------------------------------------------------------

class EventoSerializer(serializers.ModelSerializer):
    tipo_display = serializers.CharField(source="get_tipo_display", read_only=True)

    class Meta:
        model = EventoCotizacion
        fields = ["id", "tipo", "tipo_display", "metadata", "ocurrido_en"]


# ---------------------------------------------------------------------------
# ContraOferta
# ---------------------------------------------------------------------------

class ContraOfertaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContraOferta
        fields = [
            "id", "valores_propuestos", "precio_propuesto",
            "mensaje_cliente", "estado", "creada_en",
        ]
        read_only_fields = ["id", "estado", "creada_en"]


# ---------------------------------------------------------------------------
# Cotizacion — Creación (vendedor)
# ---------------------------------------------------------------------------

class CotizacionCreateSerializer(serializers.ModelSerializer):
    """
    Usado por el vendedor para crear una cotización.

    RESPONSABILIDADES DE ESTE SERIALIZER:
    1. Validar que la plantilla pertenece al mismo tenant (se hace en validate).
    2. Validar los valores_ingresados contra la plantilla.
    3. Calcular el precio via formula_engine.
    4. Construir y guardar el snapshot de la plantilla.

    El precio_calculado y plantilla_snapshot son de solo lectura —
    los calculamos nosotros en el view, no los recibe el cliente.
    """

    class Meta:
        model = Cotizacion
        fields = [
            "plantilla",
            "cliente",
            "nombre_cliente_snapshot",
            "email_cliente_snapshot",
            "valores_ingresados",
            "notas_internas",
            "vence_en",
        ]

    def validate_plantilla(self, plantilla):
        """Verifica que la plantilla pertenezca al tenant del usuario."""
        request = self.context["request"]
        if plantilla.empresa != request.user.empresa:
            raise serializers.ValidationError(
                "La plantilla no pertenece a tu empresa."
            )
        if not plantilla.activa:
            raise serializers.ValidationError(
                "No se pueden crear cotizaciones con plantillas inactivas."
            )
        return plantilla


# ---------------------------------------------------------------------------
# Cotizacion — Lectura (detalle completo)
# ---------------------------------------------------------------------------

class CotizacionDetailSerializer(serializers.ModelSerializer):
    """
    Serializer de lectura. Incluye eventos y contra-ofertas anidados.
    También expone precio_a_mostrar como campo calculado.
    """
    eventos = EventoSerializer(many=True, read_only=True)
    contra_ofertas = ContraOfertaSerializer(many=True, read_only=True)
    precio_a_mostrar = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True
    )
    estado_display = serializers.CharField(source="get_estado_display", read_only=True)
    vendedor_nombre = serializers.CharField(
        source="vendedor.get_full_name", read_only=True
    )

    class Meta:
        model = Cotizacion
        fields = [
            "id",
            "plantilla",
            "vendedor_nombre",
            "cliente",
            "nombre_cliente_snapshot",
            "email_cliente_snapshot",
            "plantilla_snapshot",
            "valores_ingresados",
            "precio_calculado",
            "precio_final",
            "precio_a_mostrar",
            "notas_precio",
            "estado",
            "estado_display",
            "token_publico",
            "vence_en",
            "ultima_vista_cliente",
            "notas_internas",
            "creada_en",
            "actualizada_en",
            "eventos",
            "contra_ofertas",
        ]
        read_only_fields = fields  # Este serializer es solo lectura


# ---------------------------------------------------------------------------
# Cotizacion — Lista (liviana, para el dashboard/pipeline)
# ---------------------------------------------------------------------------

class CotizacionListSerializer(serializers.ModelSerializer):
    precio_a_mostrar = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True
    )
    estado_display = serializers.CharField(source="get_estado_display", read_only=True)

    class Meta:
        model = Cotizacion
        fields = [
            "id",
            "nombre_cliente_snapshot",
            "precio_a_mostrar",
            "estado",
            "estado_display",
            "ultima_vista_cliente",
            "vence_en",
            "creada_en",
        ]


# ---------------------------------------------------------------------------
# Portal público del cliente (sin datos internos)
# ---------------------------------------------------------------------------

class CotizacionPublicaSerializer(serializers.ModelSerializer):
    """
    Lo que ve el cliente en su portal público.
    NO incluye: notas_internas, token_publico, vendedor, ni eventos internos.
    SÍ incluye: snapshot de la plantilla (para renderizar el detalle),
    valores ingresados, precio y contra-ofertas recibidas.
    """
    precio_a_mostrar = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True
    )
    estado_display = serializers.CharField(source="get_estado_display", read_only=True)
    contra_ofertas = ContraOfertaSerializer(many=True, read_only=True)

    class Meta:
        model = Cotizacion
        fields = [
            "id",
            "nombre_cliente_snapshot",
            "plantilla_snapshot",
            "valores_ingresados",
            "precio_calculado",
            "precio_final",
            "precio_a_mostrar",
            "estado",
            "estado_display",
            "vence_en",
            "creada_en",
            "contra_ofertas",
        ]