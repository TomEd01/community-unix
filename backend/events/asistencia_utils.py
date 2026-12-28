import math
from datetime import timedelta

from django.utils import timezone

RADIO_TIERRA_METROS = 6371000.0
VENTANA_CHECKIN_MINUTOS = 15
VENTANA_CORRECCION_HORAS = 24
MAX_INTENTOS_PIN = 3
MAX_INTENTOS_GPS = 3

def calcular_distancia_haversine_m(lat1, lon1, lat2, lon2):
    """Calcula la distancia geodésica en metros entre dos coordenadas (lat, lon)."""
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    delta_phi = math.radians(float(lat2) - float(lat1))
    delta_lambda = math.radians(float(lon2) - float(lon1))

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(1.0 - a, 0.0)))
    return RADIO_TIERRA_METROS * c


def evaluar_ventana_checkin(actividad, ahora=None):
    """
    Evalúa la ventana estricta de 15 minutos desde fecha_inicio en reloj servidor (America/Cancun).
    Devuelve (abierta: bool, codigo_error: str | None, mensaje: str | None).
    """
    ref = ahora or timezone.now()

    if actividad.asistencia_cerrada_at is not None:
        return (
            False,
            "ventana_checkin_cerrada",
            "La lista de asistencia de esta actividad ya fue cerrada.",
        )

    if actividad.estado in ('borrador', 'reclutando', 'cancelada'):
        return (
            False,
            "ventana_checkin_cerrada",
            "Esta actividad no está habilitada para check-in presencial.",
        )

    if actividad.fecha_inicio is None:
        return (
            False,
            "ventana_checkin_cerrada",
            "Esta actividad no tiene fecha de inicio configurada para check-in.",
        )

    if ref < actividad.fecha_inicio:
        return (
            False,
            "checkin_no_iniciado",
            "El check-in aún no ha iniciado; podrás registrarte al comenzar la actividad.",
        )

    limite_checkin = actividad.fecha_inicio + timedelta(minutes=VENTANA_CHECKIN_MINUTOS)
    if ref > limite_checkin:
        return (
            False,
            "ventana_checkin_cerrada",
            "La ventana de 15 minutos para el check-in automático ya cerró. Solicita revisión manual dentro de las 24 horas posteriores al cierre.",
        )

    return True, None, None

def evaluar_ventana_correccion_24h(actividad, ahora=None):
    """
    True si la lista no se ha cerrado y sigue vigente la ventana de +24 h tras fecha_fin.
    """
    if actividad.asistencia_cerrada_at is not None:
        return False
    if actividad.fecha_fin is None:
        return False
    ref = ahora or timezone.now()
    return ref <= actividad.fecha_fin + timedelta(hours=VENTANA_CORRECCION_HORAS)

def construir_checkin_estado(asistencia, actividad, ahora=None):
    """
    Devuelve el estado estructurado del check-in presencial (PIN -> GPS)
    para reanudación sin volver a pedir PIN, o None para Cursos / sin inscripción activa.
    """
    if (
        asistencia is None
        or actividad is None
        or actividad.tipo == 'Curso'
        or asistencia.estado == 'cancelada'
    ):
        return None

    ref = ahora or timezone.now()
    asistencia_confirmada = asistencia.estado == 'asistido'
    pin_validado = asistencia.pin_validado_at is not None
    gps_validado = asistencia.gps_validado_at is not None

    intentos_pin_usados = int(asistencia.intentos_pin or 0)
    intentos_pin_restantes = max(0, MAX_INTENTOS_PIN - intentos_pin_usados)
    intentos_gps_usados = int(asistencia.intentos_gps or 0)
    intentos_gps_restantes = max(0, MAX_INTENTOS_GPS - intentos_gps_usados)

    fecha_inicio = actividad.fecha_inicio
    limite_checkin = (
        fecha_inicio + timedelta(minutes=VENTANA_CHECKIN_MINUTOS)
        if fecha_inicio is not None
        else None
    )

    ventana_checkin_abierta = (
        actividad.asistencia_cerrada_at is None
        and actividad.estado not in ('borrador', 'reclutando', 'cancelada')
        and fecha_inicio is not None
        and fecha_inicio <= ref <= limite_checkin
    )

    ventana_vencida = limite_checkin is not None and ref > limite_checkin
    pasa_a_revision_manual = (
        not asistencia_confirmada
        and actividad.asistencia_cerrada_at is None
        and (
            (not pin_validado and intentos_pin_usados >= MAX_INTENTOS_PIN)
            or (pin_validado and intentos_gps_usados >= MAX_INTENTOS_GPS)
            or ventana_vencida
        )
    )

    if asistencia_confirmada:
        siguiente_paso = "confirmado"
    elif actividad.asistencia_cerrada_at is not None or fecha_inicio is None or ref < fecha_inicio:
        siguiente_paso = "no_disponible"
    elif pasa_a_revision_manual:
        siguiente_paso = "revision_manual"
    elif ventana_checkin_abierta and pin_validado and intentos_gps_usados < MAX_INTENTOS_GPS:
        siguiente_paso = "gps"
    elif ventana_checkin_abierta and not pin_validado and intentos_pin_usados < MAX_INTENTOS_PIN:
        siguiente_paso = "pin"
    else:
        siguiente_paso = "no_disponible"

    return {
        "pin_validado": pin_validado,
        "pin_validado_at": asistencia.pin_validado_at,
        "intentos_pin_usados": intentos_pin_usados,
        "intentos_pin_restantes": intentos_pin_restantes,
        "gps_validado": gps_validado,
        "gps_validado_at": asistencia.gps_validado_at,
        "intentos_gps_usados": intentos_gps_usados,
        "intentos_gps_restantes": intentos_gps_restantes,
        "distancia_metros": asistencia.distancia_metros,
        "asistencia_confirmada": asistencia_confirmada,
        "ventana_checkin_abierta": ventana_checkin_abierta,
        "pasa_a_revision_manual": pasa_a_revision_manual,
        "siguiente_paso": siguiente_paso,
    }