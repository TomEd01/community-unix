from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from .models import (
    Actividad,
    ActividadExpositor,
    AsistenciaActividad,
    InscripcionMacro,
    MacroEvento,
    Notificacion,
)

CONTENEDOR_GENERAL_TITULO = "Actividades Generales UNIX"
VENTANA_RECORDATORIO_EVENTO_HORAS = 24
VENTANA_RECORDATORIO_ACTIVIDAD_HORAS = 1


def _formatear_fecha_local(dt):
    local_dt = timezone.localtime(dt)
    return local_dt.strftime("%d/%m/%Y a las %H:%M")


def _crear_notificacion_recordatorio(
    usuario,
    tipo,
    titulo,
    mensaje,
    clave_idempotencia,
    actividad=None,
    macro_evento=None,
):
    """
    Inserta una notificación de recordatorio con protección transaccional ante
    ejecuciones concurrentes (notificaciones_clave_idempotencia_uq).
    Devuelve True si se creó en esta ejecución, False si ya existía.
    """
    try:
        with transaction.atomic():
            _, creada = Notificacion.objects.get_or_create(
                clave_idempotencia=clave_idempotencia,
                defaults={
                    "usuario": usuario,
                    "tipo": tipo,
                    "titulo": titulo[:255],
                    "mensaje": mensaje,
                    "leida": False,
                    "actividad": actividad,
                    "macro_evento": macro_evento,
                },
            )
            return creada
    except IntegrityError:
        return False


def _procesar_recordatorio_evento_para_usuario(evento, usuario):
    fecha_txt = _formatear_fecha_local(evento.fecha_inicio)
    lugar_txt = f" en {evento.lugar}" if evento.lugar else ""
    return _crear_notificacion_recordatorio(
        usuario=usuario,
        tipo="recordatorio_evento",
        titulo=f"Recordatorio: '{evento.titulo}' inicia pronto",
        mensaje=(
            f"El evento '{evento.titulo}' comenzará el {fecha_txt} (hora Cancún){lugar_txt}. "
            "Revisa tus actividades inscritas y tu folio antes de asistir."
        ),
        clave_idempotencia=f"rec:evento:24h:{evento.id}:{usuario.id}",
        actividad=None,
        macro_evento=evento,
    )


def _procesar_recordatorio_actividad_para_usuario(actividad, usuario, rol_participacion):
    tipo_notif = "recordatorio_taller" if actividad.tipo == "Taller" else "recordatorio_foro"
    fecha_txt = _formatear_fecha_local(actividad.fecha_inicio)
    lugar_txt = f" en {actividad.lugar}" if actividad.lugar else ""
    macro_real = (
        actividad.macro_evento
        if (actividad.macro_evento_id and actividad.macro_evento.titulo != CONTENEDOR_GENERAL_TITULO)
        else None
    )

    if rol_participacion == "expositor":
        titulo = f"Recordatorio como expositor: '{actividad.titulo}' inicia en menos de 1 hora"
        mensaje = (
            f"Tu participación como expositor en {actividad.tipo} '{actividad.titulo}' "
            f"inicia el {fecha_txt} (hora Cancún){lugar_txt}. Prepara tu presentación con anticipación."
        )
    else:
        titulo = f"Recordatorio: '{actividad.titulo}' inicia en menos de 1 hora"
        mensaje = (
            f"Tu actividad ({actividad.tipo}) '{actividad.titulo}' en calidad de asistente "
            f"inicia el {fecha_txt} (hora Cancún){lugar_txt}. Recuerda hacer check-in dentro de los primeros 15 minutos."
        )

    return _crear_notificacion_recordatorio(
        usuario=usuario,
        tipo=tipo_notif,
        titulo=titulo,
        mensaje=mensaje,
        clave_idempotencia=f"rec:actividad:1h:{actividad.id}:{usuario.id}",
        actividad=actividad,
        macro_evento=macro_real,
    )


def _actividad_padre_valido_para_recordatorio(actividad):
    if not actividad.macro_evento_id:
        return True
    if actividad.macro_evento.titulo == CONTENEDOR_GENERAL_TITULO:
        return True
    return actividad.macro_evento.estado not in ("borrador", "cancelado")


def generar_recordatorios_pendientes(ahora=None):
    """
    BE-12 / DEC-035 / DEC-046:
    Barre eventos publicados a <= 24 h de iniciar y Talleres/Foros publicados a <= 1 h
    (audiencia unificada: asistentes inscritos activos + expositores aprobados).
    """
    ref = ahora or timezone.now()
    limite_evento = ref + timedelta(hours=VENTANA_RECORDATORIO_EVENTO_HORAS)
    limite_actividad = ref + timedelta(hours=VENTANA_RECORDATORIO_ACTIVIDAD_HORAS)

    eventos_procesados = 0
    actividades_procesadas = 0
    notificaciones_creadas = 0

    # Eventos Padre publicados dentro de (ref, ref + 24h]
    eventos = list(
        MacroEvento.objects.filter(
            estado="publicado",
            fecha_inicio__isnull=False,
            fecha_inicio__gt=ref,
            fecha_inicio__lte=limite_evento,
        )
        .exclude(titulo=CONTENEDOR_GENERAL_TITULO)
        .order_by("fecha_inicio")
    )

    for evento in eventos:
        eventos_procesados += 1
        inscripciones = (
            InscripcionMacro.objects.filter(
                macro_evento=evento,
                estado__in=["reservada", "participando"],
                usuario__is_active=True,
            )
            .select_related("usuario")
        )
        for insc in inscripciones:
            if _procesar_recordatorio_evento_para_usuario(evento, insc.usuario):
                notificaciones_creadas += 1

    # Talleres y Foros publicados dentro de (ref, ref + 1h]
    actividades = list(
        Actividad.objects.filter(
            tipo__in=["Taller", "Foro"],
            estado="publicada",
            fecha_inicio__isnull=False,
            fecha_inicio__gt=ref,
            fecha_inicio__lte=limite_actividad,
        )
        .select_related("macro_evento")
        .order_by("fecha_inicio")
    )

    for act in actividades:
        if not _actividad_padre_valido_para_recordatorio(act):
            continue
        actividades_procesadas += 1

        audiencia = {}
        # Prioridad al contexto de expositor si el usuario aparece en ambas tablas
        expositores = (
            ActividadExpositor.objects.filter(
                actividad=act,
                usuario__is_active=True,
            )
            .select_related("usuario")
        )
        for exp in expositores:
            audiencia[exp.usuario_id] = (exp.usuario, "expositor")

        asistentes = (
            AsistenciaActividad.objects.filter(
                actividad=act,
                usuario__is_active=True,
            )
            .exclude(estado="cancelada")
            .select_related("usuario")
        )
        for asist in asistentes:
            if asist.usuario_id not in audiencia:
                audiencia[asist.usuario_id] = (asist.usuario, "asistente")

        for usuario_obj, rol_part in audiencia.values():
            if _procesar_recordatorio_actividad_para_usuario(act, usuario_obj, rol_part):
                notificaciones_creadas += 1

    return {
        "eventos_procesados": eventos_procesados,
        "actividades_procesadas": actividades_procesadas,
        "notificaciones_creadas": notificaciones_creadas,
    }


def generar_recordatorios_pendientes_de_usuario(usuario, ahora=None):
    """
    Disparo perezoso acotado a un solo usuario activo (invocado en GET /api/notificaciones/
    y GET /api/mis-inscripciones/). Devuelve el número de notificaciones creadas.
    """
    if usuario is None or not usuario.is_active:
        return 0

    ref = ahora or timezone.now()
    limite_evento = ref + timedelta(hours=VENTANA_RECORDATORIO_EVENTO_HORAS)
    limite_actividad = ref + timedelta(hours=VENTANA_RECORDATORIO_ACTIVIDAD_HORAS)
    creadas = 0

    # Eventos Padre en ventana 24 h donde el usuario está inscrito activo
    eventos = MacroEvento.objects.filter(
        estado="publicado",
        fecha_inicio__isnull=False,
        fecha_inicio__gt=ref,
        fecha_inicio__lte=limite_evento,
        inscritos__usuario=usuario,
        inscritos__estado__in=["reservada", "participando"],
    ).exclude(titulo=CONTENEDOR_GENERAL_TITULO).distinct()

    for evento in eventos:
        if _procesar_recordatorio_evento_para_usuario(evento, usuario):
            creadas += 1

    # Talleres/Foros en ventana 1 h donde el usuario es expositor aprobado o asistente activo
    acts_expositor = list(
        Actividad.objects.filter(
            tipo__in=["Taller", "Foro"],
            estado="publicada",
            fecha_inicio__isnull=False,
            fecha_inicio__gt=ref,
            fecha_inicio__lte=limite_actividad,
            expositores_asignados__usuario=usuario,
        )
        .select_related("macro_evento")
        .distinct()
    )
    ids_expositor = set()
    for act in acts_expositor:
        if not _actividad_padre_valido_para_recordatorio(act):
            continue
        ids_expositor.add(act.id)
        if _procesar_recordatorio_actividad_para_usuario(act, usuario, "expositor"):
            creadas += 1

    acts_asistente = list(
        Actividad.objects.filter(
            tipo__in=["Taller", "Foro"],
            estado="publicada",
            fecha_inicio__isnull=False,
            fecha_inicio__gt=ref,
            fecha_inicio__lte=limite_actividad,
            asistencias__usuario=usuario,
        )
        .filter(~Q(asistencias__estado="cancelada"))
        .select_related("macro_evento")
        .distinct()
    )
    for act in acts_asistente:
        if act.id in ids_expositor or not _actividad_padre_valido_para_recordatorio(act):
            continue
        if _procesar_recordatorio_actividad_para_usuario(act, usuario, "asistente"):
            creadas += 1

    return creadas