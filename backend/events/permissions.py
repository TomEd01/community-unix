from datetime import timedelta

from django.utils import timezone
from rest_framework.permissions import BasePermission

from .models import ActividadExpositor, ActividadResponsable


def es_responsable_de_actividad(user, actividad):
    """True si el usuario es instructor asignado, respaldo o responsable (titular/colaborador)."""
    if not user or not user.is_authenticated:
        return False
    if actividad.instructor and actividad.instructor.usuario_id == user.id:
        return True
    if actividad.instructor_respaldo and actividad.instructor_respaldo.usuario_id == user.id:
        return True
    resp_list = getattr(actividad, 'responsables_list', None)
    if resp_list is not None:
        return any(r.usuario_id == user.id for r in resp_list)
    return ActividadResponsable.objects.filter(actividad=actividad, usuario_id=user.id).exists()


def puede_gestionar_actividad(user, actividad):
    """Super Admin o responsable autorizado de la actividad."""
    return bool(user and user.is_authenticated and (user.is_superuser or es_responsable_de_actividad(user, actividad)))


def es_expositor_aprobado(user, actividad):
    """True si el usuario está asignado en actividad_expositores para esta actividad."""
    if not user or not user.is_authenticated:
        return False
    exp_list = getattr(actividad, 'expositores_asignados_list', None)
    if exp_list is not None:
        return any(e.usuario_id == user.id for e in exp_list)
    return ActividadExpositor.objects.filter(actividad=actividad, usuario_id=user.id).exists()


def ventana_operativa_24h_abierta(actividad, ahora=None):
    """
    True mientras la lista no se haya cerrado y no hayan transcurrido más de 24 horas
    desde actividad.fecha_fin (reloj servidor America/Cancun).
    """
    if actividad.asistencia_cerrada_at is not None:
        return False
    if actividad.fecha_fin is None:
        return True
    referencia = ahora or timezone.now()
    return referencia <= actividad.fecha_fin + timedelta(hours=24)


def puede_ver_pin_actividad(user, actividad, ahora=None):
    """
    FR-081 / DEC-044:
    - Super Admin y responsables: siempre pueden consultar el PIN.
    - Expositor aprobado: solo mientras la ventana operativa de +24 h permanezca abierta.
    - Alumnos regulares / externos no aprobados: nunca.
    """
    if puede_gestionar_actividad(user, actividad):
        return True
    if es_expositor_aprobado(user, actividad):
        return ventana_operativa_24h_abierta(actividad, ahora=ahora)
    return False


def obtener_alcance_listas_asistencia(user, actividad, ahora=None):
    """
    Devuelve (permitido: bool, alcance: str | None, codigo_error: str | None).
    Alcances posibles:
      - 'todas': Super Admin (ve y corrige todas las listas específicas + general).
      - 'responsable': Instructor/responsable (ve y corrige solo sus listas específicas + general).
      - 'expositor_general': Expositor aprobado dentro de +24 h (solo lista general minimalista).
    """
    if not user or not user.is_authenticated:
        return False, None, 'no_autenticado'

    if user.is_superuser:
        return True, 'todas', None

    if es_responsable_de_actividad(user, actividad):
        return True, 'responsable', None

    if es_expositor_aprobado(user, actividad):
        if not ventana_operativa_24h_abierta(actividad, ahora=ahora):
            return False, None, 'acceso_operativo_expositor_expirado'
        return True, 'expositor_general', None

    return False, None, 'sin_permiso_listas'


def puede_corregir_asistencia(user, asistencia, ahora=None):
    """
    Validación anti-BOLA/IDOR a nivel de fila para PATCH /api/asistencias/<uuid>/corregir/.
    Devuelve (permitido: bool, codigo_error: str | None).
    """
    actividad = asistencia.actividad

    if not ventana_operativa_24h_abierta(actividad, ahora=ahora):
        return False, 'ventana_correccion_cerrada'

    if user.is_superuser:
        return True, None

    es_lista_general = bool(asistencia.por_cuenta_propia or asistencia.instructor_lista_id is None)

    if es_responsable_de_actividad(user, actividad):
        if es_lista_general or asistencia.instructor_lista_id == user.id:
            return True, None
        return False, 'lista_de_otro_instructor'

    if es_expositor_aprobado(user, actividad):
        if es_lista_general:
            return True, None
        return False, 'expositor_solo_lista_general'

    return False, 'sin_permiso_correccion'


def puede_verificar_folio(user):
    """FR-136: Verificador restringido a Super Admin e Instructor."""
    if not user or not user.is_authenticated:
        return False
    return bool(user.is_superuser or (user.rol or '').capitalize() == 'Instructor')


class EsInstructorOSuperAdmin(BasePermission):
    message = "Esta acción está restringida a Instructores y Super Administradores."

    def has_permission(self, request, view):
        return puede_verificar_folio(request.user)