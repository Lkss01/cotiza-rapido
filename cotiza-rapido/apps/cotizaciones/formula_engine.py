"""
apps/cotizaciones/formula_engine.py

Motor de evaluación de fórmulas matemáticas usando asteval.

SEGURIDAD:
- asteval usa un intérprete AST propio, sin acceso a builtins de Python.
- No puede importar módulos, ejecutar comandos, ni acceder al filesystem.
- Intentos como __import__('os') o open('/etc/passwd') son ignorados silenciosamente
  o levantan NameNotDefined.

CONTRATO DE LA FUNCIÓN PRINCIPAL:
    calcular_precio(formula_str, variables_config, tabla_valores, valores_ingresados)
    -> Decimal

    Levanta FormulaError (subclase de ValueError) si algo falla.
    Nunca retorna None — o retorna Decimal o levanta excepción.
"""
import logging
from decimal import Decimal, InvalidOperation
from typing import Any

from asteval import Interpreter, make_symbol_table

logger = logging.getLogger(__name__)


class FormulaError(ValueError):
    """Error base para problemas en la evaluación de fórmulas."""
    pass


class VariableFaltanteError(FormulaError):
    """Una variable requerida no fue provista en valores_ingresados."""
    pass


class FormulaSintaxisError(FormulaError):
    """La fórmula tiene errores de sintaxis o referencia a símbolos inválidos."""
    pass


class ResultadoInvalidoError(FormulaError):
    """La fórmula evaluó correctamente pero el resultado no es un número válido."""
    pass


def _validar_valores_ingresados(
    variables_config: list[dict],
    valores_ingresados: dict[str, Any]
) -> None:
    """
    Verifica que todos los campos requeridos estén presentes y que los valores
    de selección sean válidos según el config.

    Levanta VariableFaltanteError si falla la validación.
    """
    for variable in variables_config:
        var_id = variable["id"]
        requerido = variable.get("requerido", True)

        if requerido and var_id not in valores_ingresados:
            raise VariableFaltanteError(
                f"La variable requerida '{var_id}' ({variable.get('label', '')}) "
                f"no fue provista."
            )

        if var_id in valores_ingresados:
            valor = valores_ingresados[var_id]
            tipo = variable.get("tipo")

            # Validar que los valores de selección sean opciones válidas
            if tipo == "seleccion":
                opciones = variable.get("opciones") or []
                if valor not in opciones:
                    raise VariableFaltanteError(
                        f"El valor '{valor}' no es válido para '{var_id}'. "
                        f"Opciones permitidas: {opciones}"
                    )

            # Validar rango para tipo número
            if tipo == "numero":
                min_val = variable.get("min")
                max_val = variable.get("max")
                try:
                    valor_num = float(valor)
                except (TypeError, ValueError):
                    raise VariableFaltanteError(
                        f"El valor de '{var_id}' debe ser numérico."
                    )
                if min_val is not None and valor_num < min_val:
                    raise VariableFaltanteError(
                        f"'{var_id}' debe ser mayor o igual a {min_val}."
                    )
                if max_val is not None and valor_num > max_val:
                    raise VariableFaltanteError(
                        f"'{var_id}' debe ser menor o igual a {max_val}."
                    )


def calcular_precio(
    formula_str: str,
    variables_config: list[dict],
    tabla_valores: dict,
    valores_ingresados: dict[str, Any],
) -> Decimal:
    """
    Evalúa la fórmula con los valores provistos y retorna el precio como Decimal.

    Parámetros:
        formula_str:       La fórmula evaluable almacenada en PlantillaCotizacion.
        variables_config:  El array de definición de variables (para validación).
        tabla_valores:     El dict de coeficientes (disponible en la fórmula como 'tabla_valores').
        valores_ingresados: Los valores que eligió el vendedor. Ej: {'turno': 'nocturno', 'n_guardias': 3}

    Retorna:
        Decimal con el precio calculado, redondeado a 2 decimales.

    Levanta:
        VariableFaltanteError   — si falta un campo requerido o el valor es inválido.
        FormulaSintaxisError    — si la fórmula tiene errores de sintaxis o referencias inválidas.
        ResultadoInvalidoError  — si el resultado no es un número positivo.
    """
    # 1. Validar que los inputs son completos y coherentes
    _validar_valores_ingresados(variables_config, valores_ingresados)

    # 2. Construir el contexto de evaluación
    # tabla_valores está disponible como variable en la fórmula.
    # Los valores ingresados se "desestructuran" como variables directas.
    contexto = {
        "tabla_valores": tabla_valores,
        **valores_ingresados,  # n_guardias, turno, zona, incluye_equipamiento, etc.
    }

    # 3. Crear el intérprete asteval con el contexto
    # usersyms restringe los símbolos disponibles solo a lo que nosotros definimos.
    aeval = Interpreter(
        usersyms=make_symbol_table(**contexto),
        err_writer=None,  # Suprimimos stderr de asteval
        minimal=False,    # Necesitamos soporte de condicionales (if/else inline)
    )

    # 4. Evaluar la fórmula
    resultado = aeval(formula_str)

    # 5. Verificar errores del intérprete
    if aeval.error:
        errores = [str(e.get_error()) for e in aeval.error]
        logger.warning(
            "Error al evaluar fórmula: %s | Contexto: %s | Errores: %s",
            formula_str, valores_ingresados, errores
        )
        raise FormulaSintaxisError(
            f"Error en la fórmula: {'; '.join(errores)}"
        )

    # 6. Validar que el resultado es un número útil
    if resultado is None:
        raise ResultadoInvalidoError(
            "La fórmula no retornó ningún valor. Verificá la sintaxis."
        )

    try:
        precio = Decimal(str(resultado)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError):
        raise ResultadoInvalidoError(
            f"El resultado de la fórmula no es un número válido: '{resultado}'"
        )

    if precio <= 0:
        raise ResultadoInvalidoError(
            f"El precio calculado debe ser mayor a cero. Resultado: {precio}"
        )

    return precio


def validar_formula_sintaxis(
    formula_str: str,
    variables_config: list[dict],
    tabla_valores: dict,
) -> None:
    """
    Valida que una fórmula sea sintácticamente correcta antes de guardarla.
    Usa valores default de cada variable para la prueba.

    Levanta FormulaSintaxisError si la fórmula no es válida.
    Se llama desde el serializer en el validate() de PlantillaCotizacion.
    """
    valores_prueba = {}
    for variable in variables_config:
        var_id = variable["id"]
        default = variable.get("valor_default")

        if default is None:
            # Si no hay default, usamos un valor neutro según el tipo
            tipo = variable.get("tipo", "numero")
            if tipo == "numero":
                min_val = variable.get("min", 1)
                default = min_val
            elif tipo == "seleccion":
                opciones = variable.get("opciones") or []
                default = opciones[0] if opciones else ""
            elif tipo == "booleano":
                default = False

        valores_prueba[var_id] = default

    try:
        calcular_precio(formula_str, variables_config, tabla_valores, valores_prueba)
    except (VariableFaltanteError, ResultadoInvalidoError, FormulaSintaxisError) as e:
        raise FormulaSintaxisError(
            f"La fórmula no es válida: {e}"
        )