"""
apps/cotizaciones/signals.py

Señales Django para crear EventoCotizacion automáticamente
en cada transición de estado de una Cotizacion.

DISEÑO:
- Al crear una cotización → evento CREADA
- Al cambiar el estado   → evento del tipo correspondiente
- Al crear una ContraOferta → evento CONTRA_OFERTA en la cotización padre
- Si el estado es VISTA_CLIENTE → también actualiza `ultima_vista_cliente`
  en la cotización (desnormalización defensiva, ver análisis de riesgos Sprint 1)

Las señales se conectan en CotizacionesConfig.ready() (apps.py).
"""
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone


# Importaciones lazy para evitar problemas de AppRegistry durante el boot
def get_models():
    from apps.cotizaciones.models import Cotizacion, ContraOferta, EventoCotizacion
    return Cotizacion, ContraOferta, EventoCotizacion


# Guardamos el estado previo antes de cada save para detectar transiciones
@receiver(pre_save, sender="cotizaciones.Cotizacion")
def capturar_estado_previo(sender, instance, **kwargs):
    """
    Guarda el estado actual en un atributo temporal del objeto
    ANTES de que se ejecute el save. Lo usamos en post_save para
    comparar y detectar si hubo una transición de estado.
    """
    if instance.pk:
        try:
            Cotizacion, _, _ = get_models()
            original = Cotizacion.objects.get(pk=instance.pk)
            instance._estado_previo = original.estado
        except Exception:
            instance._estado_previo = None
    else:
        instance._estado_previo = None  # Es una creación nueva


@receiver(post_save, sender="cotizaciones.Cotizacion")
def crear_evento_cotizacion(sender, instance, created, **kwargs):
    """
    Crea un EventoCotizacion cuando:
    - Se crea una cotización nueva (evento CREADA)
    - Cambia el estado de una cotización existente
    """
    _, _, EventoCotizacion = get_models()

    if created:
        EventoCotizacion.objects.create(
            cotizacion=instance,
            tipo=EventoCotizacion.TipoEvento.CREADA,
            usuario=instance.vendedor,
            metadata={
                "plantilla_nombre": instance.plantilla_snapshot.get("nombre", ""),
                "plantilla_version": instance.plantilla_snapshot.get("version", 1),
                "precio_calculado": str(instance.precio_calculado),
            }
        )
        return

    # Detectar transición de estado
    estado_previo = getattr(instance, "_estado_previo", None)
    if estado_previo and estado_previo != instance.estado:
        # Mapeo estado → tipo de evento
        ESTADO_A_EVENTO = {
            "enviada":    EventoCotizacion.TipoEvento.ENVIADA,
            "vista":      EventoCotizacion.TipoEvento.VISTA_CLIENTE,
            "aceptada":   EventoCotizacion.TipoEvento.ACEPTADA,
            "rechazada":  EventoCotizacion.TipoEvento.RECHAZADA,
            "vencida":    EventoCotizacion.TipoEvento.VENCIDA,
            "negociando": EventoCotizacion.TipoEvento.CONTRA_OFERTA,
        }

        tipo_evento = ESTADO_A_EVENTO.get(instance.estado)
        if tipo_evento:
            EventoCotizacion.objects.create(
                cotizacion=instance,
                tipo=tipo_evento,
                usuario=getattr(instance, "_usuario_accion", None),
                metadata={"estado_anterior": estado_previo, "estado_nuevo": instance.estado}
            )

        # Desnormalización: actualizar ultima_vista_cliente sin disparar signals nuevamente
        if instance.estado == "vista":
            Cotizacion, _, _ = get_models()
            Cotizacion.objects.filter(pk=instance.pk).update(
                ultima_vista_cliente=timezone.now()
            )


@receiver(post_save, sender="cotizaciones.ContraOferta")
def crear_evento_contra_oferta(sender, instance, created, **kwargs):
    """
    Cuando se crea una ContraOferta, registra el evento en la cotización
    padre y la mueve al estado 'negociando'.
    """
    if not created:
        return

    Cotizacion, _, EventoCotizacion = get_models()

    EventoCotizacion.objects.create(
        cotizacion=instance.cotizacion,
        tipo=EventoCotizacion.TipoEvento.CONTRA_OFERTA,
        usuario=None,  # Viene del cliente, sin usuario autenticado
        metadata={
            "contra_oferta_id": instance.pk,
            "precio_propuesto": str(instance.precio_propuesto),
            "mensaje": instance.mensaje_cliente,
        }
    )

    # Mover la cotización a estado 'negociando' si está en 'enviada' o 'vista'
    cotizacion = instance.cotizacion
    if cotizacion.estado in ("enviada", "vista"):
        # Usamos update() directo para no re-disparar signals en cadena
        Cotizacion.objects.filter(pk=cotizacion.pk).update(estado="negociando")