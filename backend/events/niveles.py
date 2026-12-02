from django.db.models import Sum
from django.utils import timezone

from .models import HistorialXP

DIFICULTADES_CONFIG = {
    'basico': {'etiqueta': 'Básico', 'xp_minimo': 0},
    'intermedio': {'etiqueta': 'Intermedio', 'xp_minimo': 487},
    'avanzado': {'etiqueta': 'Avanzado', 'xp_minimo': 1201},
}


def obtener_info_dificultad(codigo):
    """Normalizo la dificultad y devuelvo su etiqueta y el XP mínimo requerido."""
    limpio = (codigo or 'basico').strip().lower()
    cfg = DIFICULTADES_CONFIG.get(limpio, DIFICULTADES_CONFIG['basico'])
    return {
        "dificultad": limpio if limpio in DIFICULTADES_CONFIG else 'basico',
        "dificultad_etiqueta": cfg['etiqueta'],
        "xp_minimo_requerido": cfg['xp_minimo'],
    }


def obtener_resumen_nivel_usuario(usuario):
    """
    Calculo el nivel dinámicamente desde public.historial_xp.
    - A instructores y externos les asigno bypass sin mostrar la barra de XP.
    - A alumnos les aplico estos rangos: 0-486 Básico, 487-1200 Intermedio y 1201+ Avanzado.
    """
    rol = (usuario.rol or '').capitalize()

    if rol in ('Instructor', 'Externo'):
        return {
            "codigo": "avanzado",
            "etiqueta": "Avanzado",
            "xp_total": 0,
            "xp_siguiente_nivel": None,
            "mostrar_barra_xp": False,
            "bypass_dificultad": True,
        }

    xp_total = HistorialXP.objects.filter(usuario=usuario).aggregate(
        total=Sum('cantidad')
    )['total'] or 0
    xp_total = max(xp_total, 0)

    if xp_total >= 1201:
        codigo, etiqueta, siguiente = 'avanzado', 'Avanzado', None
    elif xp_total >= 487:
        codigo, etiqueta, siguiente = 'intermedio', 'Intermedio', 1201
    else:
        codigo, etiqueta, siguiente = 'basico', 'Básico', 487

    return {
        "codigo": codigo,
        "etiqueta": etiqueta,
        "xp_total": xp_total,
        "xp_siguiente_nivel": siguiente,
        "mostrar_barra_xp": True,
        "bypass_dificultad": False,
    }


def evaluar_elegibilidad_actividad(actividad, usuario, inscritos_actuales, resumen_nivel=None, ya_inscrito=False):
    """Evalúo si el usuario puede inscribirse y devuelvo el motivo si debo bloquearlo."""
    if ya_inscrito:
        return False, "Ya estás inscrito en esta actividad."

    if actividad.estado == 'borrador':
        return False, "Esta actividad aún está en borrador y no admite inscripciones."
    if actividad.estado == 'reclutando':
        return False, "Esta actividad está en reclutamiento de expositores; las inscripciones abrirán al publicarse."
    if actividad.estado == 'finalizada':
        return False, "Esta actividad ya finalizó."
    if actividad.estado == 'cancelada':
        return False, "Esta actividad fue cancelada."
    if actividad.estado not in ('publicada', 'en_curso'):
        return False, "Esta actividad no admite inscripciones en este momento."

    if actividad.fecha_fin and timezone.now() > actividad.fecha_fin:
        return False, "La fecha límite de esta actividad ya venció."

    if actividad.cupo_maximo is not None and inscritos_actuales >= actividad.cupo_maximo:
        return False, "Esta actividad alcanzó su cupo máximo."

    nivel = resumen_nivel or obtener_resumen_nivel_usuario(usuario)
    info_dif = obtener_info_dificultad(getattr(actividad, 'dificultad', 'basico'))

    if not nivel['bypass_dificultad'] and nivel['xp_total'] < info_dif['xp_minimo_requerido']:
        return (
            False,
            f"Necesitas al menos {info_dif['xp_minimo_requerido']} XP "
            f"(nivel {info_dif['dificultad_etiqueta']}) para inscribirte a esta actividad."
        )

    return True, None


def evaluar_elegibilidad_macro_evento(evento, usuario, resumen_nivel=None, ya_inscrito=False):
    """Evalúo si el usuario puede inscribirse al macroevento y devuelvo el motivo si debo bloquearlo."""
    if ya_inscrito:
        return False, "Ya estás inscrito en este evento."

    if evento.estado == 'borrador':
        return False, "Este evento aún está en borrador y no admite inscripciones."
    if evento.estado in ('finalizado', 'archivado'):
        return False, "Este evento ya finalizó."
    if evento.estado != 'publicado':
        return False, "Este evento no admite inscripciones en este momento."

    if evento.fecha_fin and timezone.now() > evento.fecha_fin:
        return False, "La fecha límite de este evento ya venció."

    nivel = resumen_nivel or obtener_resumen_nivel_usuario(usuario)
    info_dif = obtener_info_dificultad(getattr(evento, 'dificultad', 'basico'))

    if not nivel['bypass_dificultad'] and nivel['xp_total'] < info_dif['xp_minimo_requerido']:
        return (
            False,
            f"Necesitas al menos {info_dif['xp_minimo_requerido']} XP "
            f"(nivel {info_dif['dificultad_etiqueta']}) para inscribirte a este evento."
        )

    return True, None