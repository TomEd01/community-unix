from datetime import timedelta

from django.utils import timezone

from accounts.models import HorarioClase, Instructor
from .models import ActividadResponsable

LEYENDA_SELECTOR_HORARIO = (
    "Selecciona un horario solo si llevas clase con este instructor; "
    "si no, elige «Participo por cuenta propia»."
)


def obtener_instructores_responsables_actividad(actividad):
    """
    Reúne los IDs de `accounts.Instructor` que son responsables de la actividad
    (instructor principal, instructor de respaldo y filas de actividad_responsables con perfil Instructor).
    """
    instructor_ids = set()
    if actividad.instructor_id:
        instructor_ids.add(actividad.instructor_id)
    if actividad.instructor_respaldo_id:
        instructor_ids.add(actividad.instructor_respaldo_id)

    resp_user_ids = list(
        ActividadResponsable.objects.filter(actividad=actividad).values_list('usuario_id', flat=True)
    )
    if resp_user_ids:
        instructor_ids.update(
            Instructor.objects.filter(usuario_id__in=resp_user_ids).values_list('id', flat=True)
        )
    return instructor_ids


def obtener_vinculo_academico_activo(usuario):
    """
    Lee el HorarioClase vigente del Alumno en Mis clases (accounts_vinculoalumno)
    sin modificar nunca dicho registro.
    """
    if (usuario.rol or '').capitalize() != 'Alumno' or not hasattr(usuario, 'alumno'):
        return None
    vinculo = getattr(usuario.alumno, 'vinculo', None)
    if vinculo is None or not vinculo.horario_clase_id:
        return None
    return (
        HorarioClase.objects.select_related('instructor__usuario')
        .filter(id=vinculo.horario_clase_id)
        .first()
    )


def extraer_snapshot_academico(horario_academico):
    """Construye el diccionario de fotografía histórica académica para AsistenciaActividad."""
    if horario_academico is None:
        return {
            "horario_academico": None,
            "instructor_academico": None,
            "instructor_academico_nombre": None,
            "materia_academica": None,
            "horario_academico_texto": None,
        }
    return {
        "horario_academico": horario_academico,
        "instructor_academico": horario_academico.instructor.usuario,
        "instructor_academico_nombre": horario_academico.instructor.usuario.nombre_completo,
        "materia_academica": horario_academico.materia,
        "horario_academico_texto": horario_academico.horario,
    }


def extraer_snapshot_lista(horario_lista, por_cuenta_propia=False):
    """Construye el diccionario de lista operativa para AsistenciaActividad."""
    if por_cuenta_propia or horario_lista is None:
        return {
            "por_cuenta_propia": True,
            "horario_lista": None,
            "instructor_lista": None,
            "instructor_lista_nombre": None,
            "materia_lista": None,
            "horario_lista_texto": None,
        }
    return {
        "por_cuenta_propia": False,
        "horario_lista": horario_lista,
        "instructor_lista": horario_lista.instructor.usuario,
        "instructor_lista_nombre": horario_lista.instructor.usuario.nombre_completo,
        "materia_lista": horario_lista.materia,
        "horario_lista_texto": horario_lista.horario,
    }


def serializar_opcion_horario(hc):
    nombre_inst = hc.instructor.usuario.nombre_completo
    return {
        "horario_lista_id": hc.id,
        "id": hc.id,
        "instructor_id": hc.instructor_id,
        "instructor_usuario_id": hc.instructor.usuario_id,
        "instructor_nombre": nombre_inst,
        "materia": hc.materia,
        "horario": hc.horario,
        "etiqueta": f"{hc.materia} - {hc.horario} - {nombre_inst}",
    }


def evaluar_opciones_lista_actividad(actividad, usuario):
    """
    Aplica las 3 reglas de DEC-042 sin modificar accounts_vinculoalumno:
    - Regla 1 (automatico_mi_clase): Alumno con vínculo vigente cuyo instructor es responsable.
    - Regla 2 (seleccionar_horario): Responsables tienen horarios registrados en accounts_horarioclase.
    - Regla 3 (lista_general_directa): Curso, Instructor/Externo o responsables sin horarios.
    """
    rol = (usuario.rol or '').capitalize()
    instructores_resp_ids = obtener_instructores_responsables_actividad(actividad)
    horarios_resp = (
        list(
            HorarioClase.objects.filter(instructor_id__in=instructores_resp_ids)
            .select_related('instructor__usuario')
            .order_by('instructor__usuario__nombre_completo', 'materia', 'horario')
        )
        if instructores_resp_ids
        else []
    )
    opciones = [serializar_opcion_horario(hc) for hc in horarios_resp]

    if actividad.tipo == 'Curso' or rol != 'Alumno':
        return {
            "actividad_id": str(actividad.id),
            "modo": "lista_general_directa",
            "requiere_modal": False,
            "por_cuenta_propia": True,
            "permite_por_cuenta_propia": True,
            "mi_clase_vinculada": None,
            "opciones_horario": [],
            "leyenda": None,
        }

    horario_vigente = obtener_vinculo_academico_activo(usuario)
    mi_clase_data = serializar_opcion_horario(horario_vigente) if horario_vigente else None

    if horario_vigente is not None and horario_vigente.instructor_id in instructores_resp_ids:
        return {
            "actividad_id": str(actividad.id),
            "modo": "automatico_mi_clase",
            "requiere_modal": False,
            "por_cuenta_propia": False,
            "permite_por_cuenta_propia": True,
            "mi_clase_vinculada": mi_clase_data,
            "opciones_horario": opciones,
            "leyenda": None,
        }

    if opciones:
        return {
            "actividad_id": str(actividad.id),
            "modo": "seleccionar_horario",
            "requiere_modal": True,
            "por_cuenta_propia": False,
            "permite_por_cuenta_propia": True,
            "mi_clase_vinculada": mi_clase_data,
            "opciones_horario": opciones,
            "leyenda": LEYENDA_SELECTOR_HORARIO,
        }

    return {
        "actividad_id": str(actividad.id),
        "modo": "lista_general_directa",
        "requiere_modal": False,
        "por_cuenta_propia": True,
        "permite_por_cuenta_propia": True,
        "mi_clase_vinculada": mi_clase_data,
        "opciones_horario": [],
        "leyenda": None,
    }


def serializar_lista_asignada(asistencia):
    """Resumen limpio de la lista operativa asignada a una inscripción."""
    if asistencia.por_cuenta_propia or (
        asistencia.instructor_lista_id is None and not asistencia.instructor_lista_nombre
    ):
        return {
            "tipo": "lista_general",
            "por_cuenta_propia": True,
            "horario_lista_id": None,
            "instructor_usuario_id": None,
            "instructor_nombre": None,
            "materia": None,
            "horario": None,
            "etiqueta": "Lista general (por cuenta propia)",
        }

    return {
        "tipo": "lista_especifica",
        "por_cuenta_propia": False,
        "horario_lista_id": asistencia.horario_lista_id,
        "instructor_usuario_id": asistencia.instructor_lista_id,
        "instructor_nombre": asistencia.instructor_lista_nombre,
        "materia": asistencia.materia_lista,
        "horario": asistencia.horario_lista_texto,
        "etiqueta": f"{asistencia.materia_lista or ''} - {asistencia.horario_lista_texto or ''} - {asistencia.instructor_lista_nombre or ''}".strip(" -"),
    }


def calcular_banderas_inscripcion_actividad(asistencia, actividad, ahora=None):
    """Calcula banderas de UI en tiempo real con hora servidor America/Cancun."""
    ref = ahora or timezone.now()
    es_presencial = actividad.tipo != 'Curso'
    antes_de_inicio = actividad.fecha_inicio is None or ref < actividad.fecha_inicio

    puede_cancelar = (
        es_presencial
        and asistencia.estado == 'por_asistir'
        and actividad.estado == 'publicada'
        and actividad.asistencia_cerrada_at is None
        and antes_de_inicio
    )
    puede_cambiar_lista = puede_cancelar
    puede_hacer_checkin = (
        es_presencial
        and asistencia.estado == 'por_asistir'
        and actividad.asistencia_cerrada_at is None
        and actividad.fecha_inicio is not None
        and actividad.fecha_inicio <= ref <= actividad.fecha_inicio + timedelta(minutes=15)
    )
    return {
        "puede_cancelar": puede_cancelar,
        "puede_cambiar_lista": puede_cambiar_lista,
        "puede_hacer_checkin": puede_hacer_checkin,
    }