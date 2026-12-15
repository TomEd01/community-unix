import hashlib
import hmac
import secrets
from datetime import timedelta

from django.utils import timezone

from accounts.models import Externo
from .models import ActividadExpositor, InvitacionExpositor, Notificacion

ESTADOS_EXTERNO_ETIQUETAS = {
    'en_espera_asignacion': 'En espera de asignación',
    'asignado': 'Asignado',
    'invitado_integracion': 'Invitación a integrarse',
    'integrado': 'Integrado',
}

MENSAJES_ESTADO_EXTERNO = {
    'en_espera_asignacion': (
        "¡Bienvenido a Comunidad UNIX! Tu perfil está preparado. "
        "Estamos esperando que te asignen una actividad."
    ),
    'asignado': (
        "Tienes una actividad asignada como expositor. "
        "Al finalizarla podrás incorporarte al catálogo completo de la comunidad."
    ),
    'invitado_integracion': (
        "¡Terminaste tu actividad! Ahora puedes incorporarte a la comunidad "
        "y explorar todo el catálogo de actividades."
    ),
    'integrado': None,
}

ESTADOS_EXTERNO_CON_CATALOGO = ('invitado_integracion', 'integrado')


def obtener_estado_externo_payload(externo):
    """Devuelve el bloque de estado y permisos de catálogo para un perfil Externo."""
    estado = (externo.estado_integracion or 'en_espera_asignacion').strip().lower()
    if estado not in ESTADOS_EXTERNO_ETIQUETAS:
        estado = 'en_espera_asignacion'
    return {
        "estado_integracion": estado,
        "estado_integracion_etiqueta": ESTADOS_EXTERNO_ETIQUETAS[estado],
        "puede_ver_catalogo": estado in ESTADOS_EXTERNO_CON_CATALOGO,
        "mensaje_estado_externo": MENSAJES_ESTADO_EXTERNO[estado],
    }


def hashear_token_invitacion(raw_token):
    """Calcula el hash SHA-256 en hexadecimal minúsculas (64 caracteres)."""
    return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()


def generar_token_invitacion():
    """Genera un token criptográfico de 256 bits (secrets) y su huella SHA-256."""
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hashear_token_invitacion(raw_token)


def verificar_hash_token(token_recibido, hash_almacenado):
    """Comparación en tiempo constante contra Timing Attacks."""
    return hmac.compare_digest(hashear_token_invitacion(token_recibido), hash_almacenado)


def calcular_expiracion_invitacion(horas_vigencia=168):
    return timezone.now() + timedelta(hours=horas_vigencia)


def caducar_invitaciones_activas_de_actividades(actividad_ids):
    """
    DEC-040: Marca como 'caducada' cualquier invitación pendiente o reclamada
    cuando el Evento Padre o la actividad independiente salen de 'reclutando'.
    """
    if not actividad_ids:
        return 0
    return InvitacionExpositor.objects.filter(
        actividad_id__in=actividad_ids,
        estado__in=['pendiente', 'reclamada'],
    ).update(estado='caducada')


def promover_externos_a_invitado_integracion(actividades):
    """
    Al finalizar una actividad, promueve a 'invitado_integracion'
    a los Externos que fueron expositores asignados y les registra notificación idempotente.
    """
    lista_acts = list(actividades)
    if not lista_acts:
        return 0

    mapa_acts = {act.id: act for act in lista_acts}
    expositores_ext = list(
        ActividadExpositor.objects.filter(
            actividad_id__in=list(mapa_acts.keys()),
            usuario__rol__iexact='Externo',
        ).select_related('usuario')
    )
    if not expositores_ext:
        return 0

    promovidos = 0
    for exp in expositores_ext:
        actualizados = Externo.objects.filter(
            usuario_id=exp.usuario_id,
            estado_integracion__in=['en_espera_asignacion', 'asignado'],
        ).update(estado_integracion='invitado_integracion')

        if actualizados:
            promovidos += actualizados
            act = mapa_acts[exp.actividad_id]
            Notificacion.objects.get_or_create(
                clave_idempotencia=f"ext-integracion:{act.id}:{exp.usuario_id}",
                defaults={
                    "usuario": exp.usuario,
                    "tipo": "invitacion_integracion",
                    "titulo": "¡Ya puedes integrarte a Comunidad UNIX!",
                    "mensaje": MENSAJES_ESTADO_EXTERNO['invitado_integracion'],
                    "leida": False,
                    "actividad": act,
                    "macro_evento": act.macro_evento if act.macro_evento_id else None,
                },
            )
    return promovidos