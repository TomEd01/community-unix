import re
import secrets
import string

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import AsistenciaActividad, Folio, InscripcionMacro

CONTENEDOR_GENERAL_TITULO = "Actividades Generales UNIX"
TIPO_LOGRO_ACTIVIDAD = "inscripcion_actividad"
TIPO_LOGRO_EVENTO = "inscripcion_evento"
TIPO_LOGRO_CINCO_EXPOS = "cinco_exposiciones"
MAX_REINTENTOS_COLISION = 10

def _obtener_numero_control_saneado(usuario):
    num_control = None
    if hasattr(usuario, 'alumno'):
        num_control = usuario.alumno.numero_control
    elif hasattr(usuario, 'externo'):
        num_control = usuario.externo.numero_control
    elif hasattr(usuario, 'instructor'):
        num_control = usuario.instructor.numero_control

    limpio = re.sub(r'[^A-Za-z0-9]', '', (num_control or '')).upper()
    return limpio or f"USR{usuario.id}"

def _codigo_hex_8(uuid_val):
    return uuid_val.hex[:8].upper()

def _generar_sufijo_letras(longitud=3):
    return "".join(secrets.choice(string.ascii_uppercase) for _ in range(longitud))

def _generar_sufijo_digitos(longitud=5):
    return "".join(secrets.choice(string.digits) for _ in range(longitud))

def construir_codigo_folio_actividad(usuario, actividad):
    """
    DEC-033 / DEC-042:
    - Hija:          UNIX-{NUM_CONTROL}-{ID_EVENTO_8HEX}-{ID_ACTIVIDAD_8HEX}-{AAA}
    - Independiente: UNIX-{NUM_CONTROL}-IND-{ID_ACTIVIDAD_8HEX}-{AAA}
    """
    num_control = _obtener_numero_control_saneado(usuario)
    es_independiente = (
        not actividad.macro_evento_id
        or (actividad.macro_evento and actividad.macro_evento.titulo == CONTENEDOR_GENERAL_TITULO)
    )
    segmento_evento = "IND" if es_independiente else _codigo_hex_8(actividad.macro_evento_id)
    segmento_act = _codigo_hex_8(actividad.id)
    sufijo = _generar_sufijo_letras(3)
    return f"UNIX-{num_control}-{segmento_evento}-{segmento_act}-{sufijo}"[:80]

def construir_codigo_folio_evento(usuario, macro_evento):
    """
    DEC-033 / DEC-042:
    - Evento Padre: UNIX-EV-{NUM_CONTROL}-{ID_EVENTO_8HEX}-{5DIG}
    """
    num_control = _obtener_numero_control_saneado(usuario)
    segmento_evento = _codigo_hex_8(macro_evento.id)
    sufijo = _generar_sufijo_digitos(5)
    return f"UNIX-EV-{num_control}-{segmento_evento}-{sufijo}"[:80]

def construir_codigo_folio_cinco_exposiciones(usuario):
    """
    DEC-033 / BE-11A:
    - Cinco exposiciones: UNIX-EXP5-{NUM_CONTROL}-{5DIG}
    """
    num_control = _obtener_numero_control_saneado(usuario)
    sufijo = _generar_sufijo_digitos(5)
    return f"UNIX-EXP5-{num_control}-{sufijo}"[:80]

def obtener_o_crear_folio_actividad(usuario, actividad, emitido_por=None):
    """
    Devuelve (folio, creado) garantizando estabilidad (reutiliza el mismo código si ya existe)
    y reintentos con savepoint ante colisión extrema de código.
    """
    existente = Folio.objects.filter(usuario=usuario, actividad=actividad).first()
    if existente is not None:
        return existente, False

    for _ in range(MAX_REINTENTOS_COLISION):
        codigo = construir_codigo_folio_actividad(usuario, actividad)
        try:
            with transaction.atomic():
                folio = Folio.objects.create(
                    codigo=codigo,
                    usuario=usuario,
                    actividad=actividad,
                    macro_evento=None,
                    tipo_logro=TIPO_LOGRO_ACTIVIDAD,
                    emitido_por=emitido_por or usuario,
                )
            return folio, True
        except IntegrityError:
            existente = Folio.objects.filter(usuario=usuario, actividad=actividad).first()
            if existente is not None:
                return existente, False
            continue

    raise RuntimeError("No fue posible generar un código de folio único para la actividad.")

def obtener_o_crear_folio_evento(usuario, macro_evento, emitido_por=None):
    """
    Devuelve (folio, creado) para un Evento Padre garantizando unicidad y estabilidad.
    """
    existente = Folio.objects.filter(usuario=usuario, macro_evento=macro_evento).first()
    if existente is not None:
        return existente, False

    for _ in range(MAX_REINTENTOS_COLISION):
        codigo = construir_codigo_folio_evento(usuario, macro_evento)
        try:
            with transaction.atomic():
                folio = Folio.objects.create(
                    codigo=codigo,
                    usuario=usuario,
                    actividad=None,
                    macro_evento=macro_evento,
                    tipo_logro=TIPO_LOGRO_EVENTO,
                    emitido_por=emitido_por or usuario,
                )
            return folio, True
        except IntegrityError:
            existente = Folio.objects.filter(usuario=usuario, macro_evento=macro_evento).first()
            if existente is not None:
                return existente, False
            continue

    raise RuntimeError("No fue posible generar un código de folio único para el Evento Padre.")

def obtener_o_crear_folio_cinco_exposiciones(usuario, emitido_por=None):
    """
    BE-11A / DEC-033:
    Emite o recupera el folio único de 5 exposiciones (exclusivo para rol Alumno).
    Respeta folios_destino_unico_ck (actividad=None, macro_evento=None) y
    uq_folios_cinco_exposiciones_usuario.
    """
    if (usuario.rol or '').capitalize() != 'Alumno':
        raise ValueError("El folio de cinco exposiciones es exclusivo para usuarios con rol Alumno.")

    existente = Folio.objects.filter(
        usuario=usuario,
        tipo_logro=TIPO_LOGRO_CINCO_EXPOS,
        actividad__isnull=True,
        macro_evento__isnull=True,
    ).first()
    if existente is not None:
        return existente, False

    for _ in range(MAX_REINTENTOS_COLISION):
        codigo = construir_codigo_folio_cinco_exposiciones(usuario)
        try:
            with transaction.atomic():
                folio = Folio.objects.create(
                    codigo=codigo,
                    usuario=usuario,
                    actividad=None,
                    macro_evento=None,
                    tipo_logro=TIPO_LOGRO_CINCO_EXPOS,
                    emitido_por=emitido_por or usuario,
                )
            return folio, True
        except IntegrityError:
            existente = Folio.objects.filter(
                usuario=usuario,
                tipo_logro=TIPO_LOGRO_CINCO_EXPOS,
                actividad__isnull=True,
                macro_evento__isnull=True,
            ).first()
            if existente is not None:
                return existente, False
            continue

    raise RuntimeError("No fue posible generar un código de folio único de cinco exposiciones.")

def revocar_folios_actividades(actividad_ids, motivo, ahora=None, excluir_usuario_ids=None):
    """
    FR-134 / DEC-044: Revoca sin borrar los folios activos de una o más actividades canceladas.
    Permite excluir usuarios (ej. alumnos en 'terminado' al cancelar un Curso sin anulación administrativa).
    """
    if not actividad_ids:
        return 0
    motivo_limpio = (motivo or "Actividad cancelada administrativamente.").strip()[:240]
    marca = ahora or timezone.now()
    qs = Folio.objects.filter(
        actividad_id__in=actividad_ids,
        revocado_at__isnull=True,
    )
    if excluir_usuario_ids:
        qs = qs.exclude(usuario_id__in=excluir_usuario_ids)
    return qs.update(
        revocado_at=marca,
        motivo_revocacion=motivo_limpio,
    )

def revocar_folios_macro_evento(macro_evento_id, motivo, ahora=None):
    """
    FR-134: Revoca sin borrar todos los folios activos emitidos para un Evento Padre cancelado.
    """
    motivo_limpio = (motivo or "Evento cancelado administrativamente.").strip()[:240]
    marca = ahora or timezone.now()
    return Folio.objects.filter(
        macro_evento_id=macro_evento_id,
        revocado_at__isnull=True,
    ).update(
        revocado_at=marca,
        motivo_revocacion=motivo_limpio,
    )

def derivar_estado_inscripcion_macro(inscripcion, macro_evento, ahora=None):
    """Deriva 'participando' automáticamente cuando llega fecha_inicio del Evento Padre."""
    if inscripcion is None:
        return 'reservada'
    if inscripcion.estado == 'cancelada':
        return 'cancelada'
    referencia = ahora or timezone.now()
    if (
        inscripcion.estado == 'reservada'
        and macro_evento
        and macro_evento.fecha_inicio
        and referencia >= macro_evento.fecha_inicio
    ):
        return 'participando'
    return inscripcion.estado

def obtener_tipo_folio(folio):
    if folio.tipo_logro == TIPO_LOGRO_CINCO_EXPOS:
        return 'cinco_exposiciones'
    if folio.actividad_id is not None:
        return 'actividad'
    if folio.macro_evento_id is not None:
        return 'evento_padre'
    return 'desconocido'

def resolver_estado_folio(folio, asistencia=None, inscripcion_macro=None, ahora=None):
    """
    Devuelve (estado_actual, valido).
    - Si tiene revocado_at -> ('revocado', False).
    - Para actividad -> estado vivo en asistencias_actividad (valido=False si 'cancelada').
    - Para evento_padre -> estado vivo en inscripciones_macro con transición a 'participando'.
    - Para cinco_exposiciones -> ('otorgado', True).
    """
    if folio.revocado_at is not None:
        return 'revocado', False

    tipo_folio = obtener_tipo_folio(folio)
    if tipo_folio == 'actividad':
        if asistencia is None:
            asistencia = AsistenciaActividad.objects.filter(
                usuario_id=folio.usuario_id,
                actividad_id=folio.actividad_id,
            ).first()
        estado = asistencia.estado if asistencia else 'por_asistir'
        return estado, (estado != 'cancelada')

    if tipo_folio == 'evento_padre':
        if inscripcion_macro is None:
            inscripcion_macro = InscripcionMacro.objects.filter(
                usuario_id=folio.usuario_id,
                macro_evento_id=folio.macro_evento_id,
            ).first()
        estado = derivar_estado_inscripcion_macro(inscripcion_macro, folio.macro_evento, ahora=ahora)
        return estado, (estado != 'cancelada')

    return 'vigente', True

def serializar_folio(folio, incluir_miembro=False, asistencia=None, inscripcion_macro=None, ahora=None):
    tipo_folio = obtener_tipo_folio(folio)
    estado_actual, valido = resolver_estado_folio(
        folio,
        asistencia=asistencia,
        inscripcion_macro=inscripcion_macro,
        ahora=ahora,
    )

    evento_obj = None
    if folio.macro_evento_id:
        evento_obj = folio.macro_evento
    elif folio.actividad_id and folio.actividad.macro_evento_id:
        if folio.actividad.macro_evento.titulo != CONTENEDOR_GENERAL_TITULO:
            evento_obj = folio.actividad.macro_evento

    data = {
        "folio_id": str(folio.id),
        "codigo": folio.codigo,
        "valido": valido,
        "tipo_folio": tipo_folio,
        "tipo_logro": folio.tipo_logro,
        "estado_actual": estado_actual,
        "macro_evento_id": str(evento_obj.id) if evento_obj else None,
        "evento_titulo": evento_obj.titulo if evento_obj else None,
        "actividad_id": str(folio.actividad_id) if folio.actividad_id else None,
        "actividad_titulo": folio.actividad.titulo if folio.actividad_id else None,
        "emitido_at": folio.emitido_at,
        "revocado_at": folio.revocado_at,
        "motivo_revocacion": folio.motivo_revocacion,
    }

    if incluir_miembro:
        data.update({
            "nombre_miembro": folio.usuario.nombre_completo,
            "numero_control": _obtener_numero_control_saneado(folio.usuario),
            "rol_miembro": folio.usuario.rol,
        })

    return data