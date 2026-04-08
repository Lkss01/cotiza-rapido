"""
apps/cotizaciones/api/views.py
"""
from decimal import Decimal

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from apps.cotizaciones.models import Cliente, Cotizacion, PlantillaCotizacion
from apps.cotizaciones.formula_engine import calcular_precio, FormulaError

from .mixins import TenantQuerysetMixin
from .permissions import IsDuenioOrReadOnly, IsVendedorOrDuenio
from .serializers import (
    ClienteSerializer,
    CotizacionCreateSerializer,
    CotizacionDetailSerializer,
    CotizacionListSerializer,
    CotizacionPublicaSerializer,
    ContraOfertaSerializer,
    PlantillaDetailSerializer,
    PlantillaListSerializer,
    PreviewPrecioSerializer,
)


# ---------------------------------------------------------------------------
# Clientes
# ---------------------------------------------------------------------------

class ClienteViewSet(TenantQuerysetMixin, ModelViewSet):
    queryset = Cliente.objects.all()
    serializer_class = ClienteSerializer
    permission_classes = [IsDuenioOrReadOnly]

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(nombre_empresa__icontains=search)
        return qs


# ---------------------------------------------------------------------------
# Plantillas
# ---------------------------------------------------------------------------

class PlantillaViewSet(TenantQuerysetMixin, ModelViewSet):
    queryset = PlantillaCotizacion.objects.all()
    permission_classes = [IsDuenioOrReadOnly]

    def get_serializer_class(self):
        if self.action == "list":
            return PlantillaListSerializer
        return PlantillaDetailSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.rol == "vendedor":
            qs = qs.filter(activa=True)
        return qs.order_by("-actualizada_en")

    @action(detail=True, methods=["post"], permission_classes=[IsVendedorOrDuenio], url_path="preview")
    def preview(self, request, pk=None):
        plantilla = self.get_object()
        input_serializer = PreviewPrecioSerializer(data=request.data)
        if not input_serializer.is_valid():
            return Response(input_serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            precio = calcular_precio(
                formula_str=plantilla.formula_evaluable,
                variables_config=plantilla.variables_config,
                tabla_valores=plantilla.tabla_valores,
                valores_ingresados=input_serializer.validated_data["valores_ingresados"],
            )
        except FormulaError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            "precio_calculado": str(precio),
            "plantilla_nombre": plantilla.nombre,
            "plantilla_version": plantilla.version,
        })


# ---------------------------------------------------------------------------
# Cotizaciones (autenticadas)
# ---------------------------------------------------------------------------

class CotizacionViewSet(TenantQuerysetMixin, ModelViewSet):
    """
    Endpoint principal de cotizaciones para usuarios autenticados.

    - GET  /api/cotizaciones/          → lista del pipeline (liviana)
    - POST /api/cotizaciones/          → crear nueva cotización
    - GET  /api/cotizaciones/{id}/     → detalle completo con eventos
    - POST /api/cotizaciones/{id}/enviar/   → cambia estado a 'enviada'
    - POST /api/cotizaciones/{id}/aceptar/ → cambia estado a 'aceptada'
    - POST /api/cotizaciones/{id}/rechazar/ → cambia estado a 'rechazada'
    """
    permission_classes = [IsVendedorOrDuenio]
    http_method_names = ["get", "post", "head", "options"]  # Sin PUT/PATCH/DELETE en MVP

    def get_queryset(self):
        from apps.cotizaciones.models import Cotizacion
        qs = Cotizacion.objects.filter(empresa=self.request.user.empresa)
        if self.request.user.rol == "vendedor":
            qs = qs.filter(vendedor=self.request.user)
        qs = qs.select_related("cliente", "vendedor", "plantilla")
        estado = self.request.query_params.get("estado")
        if estado:
            qs = qs.filter(estado=estado)
        return qs.order_by("-creada_en")

    def get_serializer_class(self):
        if self.action == "create":
            return CotizacionCreateSerializer
        if self.action == "list":
            return CotizacionListSerializer
        return CotizacionDetailSerializer

    def create(self, request, *args, **kwargs):
        """
        Flujo de creación:
        1. Validar inputs via serializer
        2. Calcular precio con formula_engine
        3. Construir snapshot de la plantilla
        4. Poblar campos del cliente si se seleccionó uno existente
        5. Guardar — la signal post_save crea el EventoCotizacion CREADA
        """
        serializer = CotizacionCreateSerializer(
            data=request.data,
            context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        plantilla: PlantillaCotizacion = data["plantilla"]
        valores_ingresados: dict = data["valores_ingresados"]

        # Calcular precio
        try:
            precio = calcular_precio(
                formula_str=plantilla.formula_evaluable,
                variables_config=plantilla.variables_config,
                tabla_valores=plantilla.tabla_valores,
                valores_ingresados=valores_ingresados,
            )
        except FormulaError as e:
            return Response(
                {"valores_ingresados": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Poblar snapshot del cliente si se seleccionó uno
        cliente = data.get("cliente")
        nombre_cliente = data.get("nombre_cliente_snapshot", "")
        email_cliente = data.get("email_cliente_snapshot", "")

        if cliente and not nombre_cliente:
            nombre_cliente = cliente.nombre_empresa
        if cliente and not email_cliente:
            email_cliente = cliente.email

        # Crear la cotización
        cotizacion = Cotizacion.objects.create(
            empresa=request.user.empresa,
            plantilla=plantilla,
            vendedor=request.user,
            cliente=cliente,
            nombre_cliente_snapshot=nombre_cliente,
            email_cliente_snapshot=email_cliente,
            plantilla_snapshot=plantilla.build_snapshot(),
            valores_ingresados=valores_ingresados,
            precio_calculado=precio,
            notas_internas=data.get("notas_internas", ""),
            vence_en=data.get("vence_en"),
        )

        output = CotizacionDetailSerializer(cotizacion, context={"request": request})
        return Response(output.data, status=status.HTTP_201_CREATED)

    def _cambiar_estado(self, request, pk, nuevo_estado):
        """Helper para las acciones de transición de estado."""
        from apps.cotizaciones.models import Cotizacion
        cotizacion = get_object_or_404(
            Cotizacion, pk=pk, empresa=request.user.empresa
        )
        cotizacion._usuario_accion = request.user  # Para la signal
        cotizacion.estado = nuevo_estado
        cotizacion.save()
        return Response(
            CotizacionDetailSerializer(cotizacion).data,
            status=status.HTTP_200_OK
        )

    @action(detail=True, methods=["post"], url_path="enviar")
    def enviar(self, request, pk=None):
        return self._cambiar_estado(request, pk, Cotizacion.Estado.ENVIADA)

    @action(detail=True, methods=["post"], url_path="aceptar")
    def aceptar(self, request, pk=None):
        return self._cambiar_estado(request, pk, Cotizacion.Estado.ACEPTADA)

    @action(detail=True, methods=["post"], url_path="rechazar")
    def rechazar(self, request, pk=None):
        return self._cambiar_estado(request, pk, Cotizacion.Estado.RECHAZADA)


# ---------------------------------------------------------------------------
# Portal Público del Cliente (sin autenticación)
# ---------------------------------------------------------------------------

class CotizacionPublicaView(APIView):
    """
    GET  /api/public/cotizacion/{token}/
    Retorna los datos de la cotización visibles para el cliente.
    Al acceder, marca la cotización como 'vista' si estaba 'enviada'.

    POST /api/public/cotizacion/{token}/contra-oferta/
    El cliente propone valores alternativos. No requiere login.
    """
    permission_classes = [AllowAny]

    def _get_cotizacion(self, token):
        return get_object_or_404(Cotizacion, token_publico=token)

    def get(self, request, token):
        cotizacion = self._get_cotizacion(token)

        # Marcar como vista si corresponde (trigger para la signal)
        if cotizacion.estado == Cotizacion.Estado.ENVIADA:
            cotizacion._usuario_accion = None  # Acción del cliente, sin usuario
            cotizacion.estado = Cotizacion.Estado.VISTA
            cotizacion.save()

        serializer = CotizacionPublicaSerializer(cotizacion)
        return Response(serializer.data)


class ContraOfertaPublicaView(APIView):
    """
    POST /api/public/cotizacion/{token}/contra-oferta/
    El cliente envía una contra-oferta desde su portal.
    """
    permission_classes = [AllowAny]

    def post(self, request, token):
        cotizacion = get_object_or_404(Cotizacion, token_publico=token)

        # Solo se puede contraofertar si está enviada, vista o negociando
        estados_validos = {
            Cotizacion.Estado.ENVIADA,
            Cotizacion.Estado.VISTA,
            Cotizacion.Estado.NEGOCIANDO,
        }
        if cotizacion.estado not in estados_validos:
            return Response(
                {"error": "Esta cotización no está disponible para negociación."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ContraOfertaSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        contra_oferta = serializer.save(cotizacion=cotizacion)
        # La signal post_save de ContraOferta crea el EventoCotizacion
        # y mueve la cotización a estado 'negociando' automáticamente.

        return Response(
            ContraOfertaSerializer(contra_oferta).data,
            status=status.HTTP_201_CREATED,
        )