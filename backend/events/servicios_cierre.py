from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .invitaciones import promover_externos_a_invitado_integracion
from .models import Actividad, AsistenciaActividad, HistorialXP, Notificacion

PENALIZACION_INASISTENCIA_XP = -195
HORAS_VENTANA_CIERRE = 24

def actividad_lista_para_cierre_24h(actividad, ahora=None):
    """Evalúa si un Taller o Foro ya superó las +24 h desde fecha_fin y sigue abierto."""
    if actividad is None:
        return False
    if actividad.tipo not in ('Taller', 'Foro'):
        return False
    if actividad.estado not in ('publicada', 'en_curso', 'finalizada'):
        return False
    if actividad.asistencia_cerrada_at is not None:
        return False
    if actividad.fecha_fin is None:
        return False

    ref = ahora or timezone.now()
    return ref > actividad.fecha_fin + timedelta(hours=HORAS_VENTANA_CIERRE)

def cerrar_asistencia_actividad_si_vencio(actividad, ahora=None):
    """
    DEC-042 / DEC-044 / DEC-045:
    Cierre atómico e idempotente tras +24 h desde actividad.fecha_fin (reloj servidor America/Cancun):
      1. Marca 'por_asistir' -> 'ausente'.
      2. Solo para rol Alumno:
         - 'asistido' -> +puntos_xp en historial_xp (idempotente).
         - 'ausente'  -> -195 XP en historial_xp + notificación interna (idempotentes).
      3. Congela con asistencia_cerrada_at y pasa estado 'publicada'/'en_curso' -> 'finalizada'.
    Devuelve dict resumen si ejecutó el cierre, o None si aún no aplicaba o ya estaba cerrada.
    """
    ref = ahora or timezone.now()
    if not actividad_lista_para_cierre_24h(actividad, ahora=ref):
        return None

    with transaction.atomic():
        act_locked = Actividad.objects.select_for_update().get(id=actividad.id)
        if not actividad_lista_para_cierre_24h(act_locked, ahora=ref):
            return None

        marcadas_ausentes = AsistenciaActividad.objects.filter(
            actividad=act_locked,
            estado='por_asistir',
        ).update(estado='ausente')

        asistencias = list(
            AsistenciaActividad.objects.filter(
                actividad=act_locked,
                estado__in=['asistido', 'ausente'],
            ).select_related('usuario')
        )

        xp_acreditados = 0
        penalizaciones_aplicadas = 0
        notificaciones_enviadas = 0
        puntos_otorgar = act_locked.puntos_xp or 0
        macro_evento_id = act_locked.macro_evento_id

        for asist in asistencias:
            # DEC-024: Nunca acreditar XP ni aplicar penalización a Instructor o Externo
            if (asist.usuario.rol or '').capitalize() != 'Alumno':
                continue

            if asist.estado == 'asistido' and puntos_otorgar > 0:
                _, creado = HistorialXP.objects.get_or_create(
                    clave_idempotencia=f"xp_asistencia:{act_locked.id}:{asist.usuario_id}",
                    defaults={
                        "usuario": asist.usuario,
                        "cantidad": puntos_otorgar,
                        "tipo": "asistencia",
                        "referencia_tipo": "actividad",
                        "referencia_id": act_locked.id,
                        "descripcion": f"Asistencia confirmada en '{act_locked.titulo}'."[:240],
                        "creado_por": None,
                    },
                )
                if creado:
                    xp_acreditados += 1

            elif asist.estado == 'ausente':
                _, creado_pen = HistorialXP.objects.get_or_create(
                    clave_idempotencia=f"penalizacion_inasistencia:{act_locked.id}:{asist.usuario_id}",
                    defaults={
                        "usuario": asist.usuario,
                        "cantidad": PENALIZACION_INASISTENCIA_XP,
                        "tipo": "penalizacion_inasistencia",
                        "referencia_tipo": "actividad",
                        "referencia_id": act_locked.id,
                        "descripcion": (
                            f"Penalización por inasistencia no cancelada en '{act_locked.titulo}' "
                            f"({PENALIZACION_INASISTENCIA_XP} XP)."
                        )[:240],
                        "creado_por": None,
                    },
                )
                if creado_pen:
                    penalizaciones_aplicadas += 1

                _, creada_notif = Notificacion.objects.get_or_create(
                    clave_idempotencia=f"notif_penalizacion:{act_locked.id}:{asist.usuario_id}",
                    defaults={
                        "usuario": asist.usuario,
                        "tipo": "penalizacion",
                        "titulo": f"Penalización por inasistencia: {act_locked.titulo}"[:255],
                        "mensaje": (
                            f"Se aplicó una penalización de {PENALIZACION_INASISTENCIA_XP} XP "
                            f"por inasistencia no cancelada en '{act_locked.titulo}'."
                        ),
                        "leida": False,
                        "actividad_id": act_locked.id,
                        "macro_evento_id": macro_evento_id,
                    },
                )
                if creada_notif:
                    notificaciones_enviadas += 1

        act_locked.asistencia_cerrada_at = ref
        campos_update = ['asistencia_cerrada_at']
        paso_a_finalizada = act_locked.estado in ('publicada', 'en_curso')
        if paso_a_finalizada:
            act_locked.estado = 'finalizada'
            campos_update.append('estado')
        act_locked.save(update_fields=campos_update)

        if paso_a_finalizada:
            promover_externos_a_invitado_integracion([act_locked])

    # Sincroniza la instancia en memoria del llamador
    actividad.asistencia_cerrada_at = act_locked.asistencia_cerrada_at
    actividad.estado = act_locked.estado

    return {
        "actividad_id": str(act_locked.id),
        "titulo": act_locked.titulo,
        "marcadas_ausentes": marcadas_ausentes,
        "xp_acreditados": xp_acreditados,
        "penalizaciones_aplicadas": penalizaciones_aplicadas,
        "notificaciones_enviadas": notificaciones_enviadas,
        "asistencia_cerrada_at": act_locked.asistencia_cerrada_at,
    }

def cerrar_asistencias_vencidas_de_usuario(usuario, ahora=None):
    """Disparo perezoso para /api/mi-historial-xp/ sobre actividades vencidas del usuario."""
    ref = ahora or timezone.now()
    limite = ref - timedelta(hours=HORAS_VENTANA_CIERRE)
    candidatas = (
        Actividad.objects.filter(
            asistencias__usuario=usuario,
            tipo__in=['Taller', 'Foro'],
            estado__in=['publicada', 'en_curso', 'finalizada'],
            asistencia_cerrada_at__isnull=True,
            fecha_fin__isnull=False,
            fecha_fin__lt=limite,
        )
        .exclude(asistencias__estado='cancelada')
        .distinct()
    )
    resultados = []
    for act in candidatas:
        res = cerrar_asistencia_actividad_si_vencio(act, ahora=ref)
        if res is not None:
            resultados.append(res)
    return resultados

def cerrar_todas_asistencias_vencidas(ahora=None):
    """Barrido global invocado por el management command cerrar_asistencias_vencidas."""
    ref = ahora or timezone.now()
    limite = ref - timedelta(hours=HORAS_VENTANA_CIERRE)
    candidatas = Actividad.objects.filter(
        tipo__in=['Taller', 'Foro'],
        estado__in=['publicada', 'en_curso', 'finalizada'],
        asistencia_cerrada_at__isnull=True,
        fecha_fin__isnull=False,
        fecha_fin__lt=limite,
    ).order_by('fecha_fin')

    resultados = []
    for act in candidatas:
        res = cerrar_asistencia_actividad_si_vencio(act, ahora=ref)
        if res is not None:
            resultados.append(res)
    return resultados