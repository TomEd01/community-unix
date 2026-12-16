from datetime import time

from django.db.models import Sum
from django.utils import timezone

from .models import HistorialXP

DIFICULTADES_CONFIG = {
    'basico': {'etiqueta': 'Básico', 'xp_minimo': 0},
    'intermedio': {'etiqueta': 'Intermedio', 'xp_minimo': 487},
    'avanzado': {'etiqueta': 'Avanzado', 'xp_minimo': 1201},
}

ORDEN_NIVELES = {
    'basico': 0,
    'intermedio': 1,
    'avanzado': 2,
}

TURNOS_ALUMNO_VALIDOS = ('am', 'pm', 'mixto', 'no_definido')

TURNOS_ETIQUETAS = {
    'am': 'AM (05:00 - 14:00)',
    'pm': 'PM (14:00 - 22:00)',
    'mixto': 'Mixto (05:00 - 22:00)',
    'no_definido': 'No definido',
}

HORA_INICIO_AM = time(5, 0)
HORA_LIMITE_AM = time(14, 0)
HORA_FIN_PM = time(22, 0)


def obtener_info_dificultad(codigo):
    """Normalizo la dificultad y devuelvo su etiqueta y el XP mínimo requerido."""
    limpio = (codigo or 'basico').strip().lower()
    cfg = DIFICULTADES_CONFIG.get(limpio, DIFICULTADES_CONFIG['basico'])
    return {
        "dificultad": limpio if limpio in DIFICULTADES_CONFIG else 'basico',
        "dificultad_etiqueta": cfg['etiqueta'],
        "xp_minimo_requerido": cfg['xp_minimo'],
    }


def calcular_nivel_desde_xp(xp_total):
    """
    Devuelve (codigo, etiqueta, xp_siguiente_nivel) para un saldo real de XP.
    DEC-019 / DEC-030: saldos negativos (< 0) conservan nivel operativo 'Básico'.
    """
    if xp_total >= 1201:
        return 'avanzado', 'Avanzado', None
    if xp_total >= 487:
        return 'intermedio', 'Intermedio', 1201
    return 'basico', 'Básico', 487


def obtener_resumen_nivel_usuario(usuario):
    """
    Calcula el nivel dinámicamente desde public.historial_xp:
    - Instructor / Externo: bypass total (sin barra de XP).
    - Alumno: saldo real sin truncar (< 0 y 0-486 Básico | 487-1200 Intermedio | 1201+ Avanzado).
    """
    rol = (usuario.rol or '').capitalize()

    if rol in ('Instructor', 'Externo'):
        return {
            "codigo": "avanzado",
            "etiqueta": "Avanzado",
            "xp_total": 0,
            "xp_es_negativo": False,
            "xp_siguiente_nivel": None,
            "mostrar_barra_xp": False,
            "bypass_dificultad": True,
        }

    xp_total = HistorialXP.objects.filter(usuario=usuario).aggregate(
        total=Sum('cantidad')
    )['total'] or 0

    codigo, etiqueta, siguiente = calcular_nivel_desde_xp(xp_total)

    return {
        "codigo": codigo,
        "etiqueta": etiqueta,
        "xp_total": xp_total,
        "xp_es_negativo": xp_total < 0,
        "xp_siguiente_nivel": siguiente,
        "mostrar_barra_xp": True,
        "bypass_dificultad": False,
    }


def obtener_turno_usuario(usuario):
    """Devuelve el turno del Alumno o None si el usuario tiene bypass (SuperAdmin/Instructor/Externo)."""
    if usuario.is_superuser:
        return None
    if (usuario.rol or '').capitalize() != 'Alumno':
        return None
    if hasattr(usuario, 'alumno'):
        return usuario.alumno.turno or 'no_definido'
    return 'no_definido'


def clasificar_turno_actividad(actividad):
    """Clasifica el turno de una actividad usando su hora de inicio en zona campus (America/Cancun)."""
    if (actividad.tipo or '').lower() == 'curso':
        return {
            "turno_actividad": "todos",
            "turno_actividad_etiqueta": "Disponible en cualquier turno",
        }

    if not actividad.fecha_inicio:
        return {
            "turno_actividad": "no_definido",
            "turno_actividad_etiqueta": "Horario por definir",
        }

    hora_local = timezone.localtime(actividad.fecha_inicio).time()
    if HORA_INICIO_AM <= hora_local < HORA_LIMITE_AM:
        return {
            "turno_actividad": "am",
            "turno_actividad_etiqueta": "Actividad de la mañana (AM)",
        }
    if HORA_LIMITE_AM <= hora_local <= HORA_FIN_PM:
        return {
            "turno_actividad": "pm",
            "turno_actividad_etiqueta": "Actividad de la tarde (PM)",
        }
    return {
        "turno_actividad": "fuera_de_horario",
        "turno_actividad_etiqueta": "Fuera de horario escolar",
    }


def actividad_es_visible_para_turno(actividad, usuario, turno_usuario=None):
    """
    DEC-023 / FR-065 / FR-067:
    - SuperAdmin, Instructor y Externo: bypass total.
    - Cursos asíncronos: siempre visibles para todos los turnos.
    - Alumno con turno 'no_definido': ve todas las actividades (para mostrar banner en Flutter).
    - Alumno con 'am' (05:00-14:00), 'pm' (14:00-22:00) o 'mixto' (05:00-22:00):
      filtra Talleres/Foros presenciales por hora de inicio en zona America/Cancun.
    """
    if usuario is None or usuario.is_superuser:
        return True

    if (usuario.rol or '').capitalize() in ('Instructor', 'Externo'):
        return True

    if (actividad.tipo or '').lower() == 'curso':
        return True

    turno_usr = turno_usuario if turno_usuario is not None else obtener_turno_usuario(usuario)
    if not turno_usr or turno_usr == 'no_definido':
        return True

    if not actividad.fecha_inicio:
        return True

    hora_local = timezone.localtime(actividad.fecha_inicio).time()
    if turno_usr == 'am':
        return HORA_INICIO_AM <= hora_local < HORA_LIMITE_AM
    if turno_usr == 'pm':
        return HORA_LIMITE_AM <= hora_local <= HORA_FIN_PM
    if turno_usr == 'mixto':
        return HORA_INICIO_AM <= hora_local <= HORA_FIN_PM

    return True


def evaluar_elegibilidad_actividad_detallada(actividad, usuario, inscritos_actuales, resumen_nivel=None, ya_inscrito=False):
    """
    Devuelve (puede_inscribirse, motivo_bloqueo, bloqueado_por_dificultad).
    `bloqueado_por_dificultad` solo es True cuando la actividad admite inscripción
    pero el nivel/XP del Alumno es inferior a la dificultad requerida.
    """
    if ya_inscrito:
        return False, "Ya estás inscrito en esta actividad.", False

    if actividad.estado == 'borrador':
        return False, "Esta actividad aún está en borrador y no admite inscripciones.", False
    if actividad.estado == 'reclutando':
        return False, "Esta actividad está en reclutamiento de expositores; las inscripciones abrirán al publicarse.", False
    if actividad.estado == 'finalizada':
        return False, "Esta actividad ya finalizó.", False
    if actividad.estado == 'cancelada':
        return False, "Esta actividad fue cancelada.", False
    if actividad.estado not in ('publicada', 'en_curso'):
        return False, "Esta actividad no admite inscripciones en este momento.", False

    if actividad.fecha_fin and timezone.now() > actividad.fecha_fin:
        return False, "La fecha límite de esta actividad ya venció.", False

    if actividad.cupo_maximo is not None and inscritos_actuales >= actividad.cupo_maximo:
        return False, "Esta actividad alcanzó su cupo máximo.", False

    nivel = resumen_nivel or obtener_resumen_nivel_usuario(usuario)
    info_dif = obtener_info_dificultad(getattr(actividad, 'dificultad', 'basico'))

    nivel_usuario_orden = ORDEN_NIVELES.get(nivel['codigo'], 0)
    nivel_requerido_orden = ORDEN_NIVELES.get(info_dif['dificultad'], 0)

    if not nivel['bypass_dificultad'] and nivel_usuario_orden < nivel_requerido_orden:
        return (
            False,
            f"Necesitas al menos {info_dif['xp_minimo_requerido']} XP "
            f"(nivel {info_dif['dificultad_etiqueta']}) para inscribirte a esta actividad.",
            True,
        )

    return True, None, False


def evaluar_elegibilidad_actividad(actividad, usuario, inscritos_actuales, resumen_nivel=None, ya_inscrito=False):
    """Wrapper compatible hacia atrás que devuelve (puede_inscribirse, motivo_bloqueo)."""
    puede, motivo, _ = evaluar_elegibilidad_actividad_detallada(
        actividad,
        usuario,
        inscritos_actuales,
        resumen_nivel=resumen_nivel,
        ya_inscrito=ya_inscrito,
    )
    return puede, motivo


def evaluar_elegibilidad_macro_evento(evento, usuario, resumen_nivel=None, ya_inscrito=False):
    """
    DEC-029: la dificultad del Evento Padre es solo informativa (no bloquea por XP).
    DEC-040: en 'reclutando' solo se descubren convocatorias; la inscripción abre en 'publicado'.
    """
    if ya_inscrito:
        return False, "Ya estás inscrito en este evento."

    if evento.estado == 'borrador':
        return False, "Este evento aún está en borrador y no admite inscripciones."
    if evento.estado == 'reclutando':
        return False, "Este evento está en convocatoria de expositores; la inscripción general abrirá al publicarse."
    if evento.estado == 'finalizado':
        return False, "Este evento ya finalizó."
    if evento.estado == 'cancelado':
        return False, "Este evento fue cancelado."
    if evento.estado != 'publicado':
        return False, "Este evento no admite inscripciones en este momento."

    if evento.fecha_fin and timezone.now() > evento.fecha_fin:
        return False, "La fecha límite de este evento ya venció."

    return True, None