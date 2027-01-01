from django.db import transaction, IntegrityError
from django.utils import timezone
from rest_framework import status
from datetime import timedelta
import hmac, uuid
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from django.db.models import Q, Count, Prefetch
from rest_framework.response import Response

from accounts.permissions import EsSuperAdmin
from accounts.models import Usuario, Instructor, Alumno, Externo, HorarioClase
from .cursos_schema import CursoSchemaError, validar_y_normalizar_contenido_bloques
from .catalogos import LUGARES_ITC
from .models import MacroEvento, Actividad, ActividadResponsable, ActividadExpositor, SolicitudExpositor, Notificacion, InvitacionExpositor, AsistenciaActividad, Folio, InscripcionMacro, AsistenciaCorreccion, HistorialXP
from .serializers import (
    SuperAdminMacroEventoSerializer,
    SuperAdminActividadSerializer,
    normalizar_tipo_actividad,
    normalizar_estado_actividad,
    CrearSolicitudExpositorSerializer,
    RevisarSolicitudExpositorSerializer,
    AsignarExpositorManualSerializer,
    MAPA_TIPO_FRONT,
    TIPOS_ACTIVIDAD_VALIDOS_DB,
    ESTADOS_ACTIVIDAD_VALIDOS_DB,
    ESTADOS_MACRO_EVENTO_VALIDOS,
    DIFICULTADES_VALIDAS,
    CrearInvitacionExpositorSerializer,
    RevocarInvitacionExpositorSerializer,
    InscribirActividadSerializer,
    CambiarListaInscripcionSerializer,
    CheckinPinSerializer,
    CheckinGpsSerializer,
    REGEX_PIN_6_DIGITOS,
    CorregirAsistenciaSerializer,
    ReversionXPSerializer,
)
from .folios import (
    revocar_folios_actividades,
    revocar_folios_macro_evento,
    serializar_folio,
    derivar_estado_inscripcion_macro,
    obtener_o_crear_folio_actividad,
    obtener_o_crear_folio_evento,
)
from .inscripciones import (
    calcular_banderas_inscripcion_actividad,
    evaluar_opciones_lista_actividad,
    extraer_snapshot_academico,
    extraer_snapshot_lista,
    obtener_instructores_responsables_actividad,
    obtener_vinculo_academico_activo,
    serializar_lista_asignada,
)
from .niveles import (
    evaluar_elegibilidad_actividad,
    obtener_info_dificultad,
    evaluar_elegibilidad_macro_evento,
    obtener_resumen_nivel_usuario,
    obtener_turno_usuario,
    clasificar_turno_actividad,
    actividad_es_visible_para_turno,
    evaluar_elegibilidad_actividad_detallada,
)
from .invitaciones import(
    ESTADOS_EXTERNO_CON_CATALOGO,
    caducar_invitaciones_activas_de_actividades,
    calcular_expiracion_invitacion,
    generar_token_invitacion,
    hashear_token_invitacion,
    obtener_estado_externo_payload,
    promover_externos_a_invitado_integracion,
    verificar_hash_token
)
from .permissions import (
    es_expositor_aprobado,
    es_responsable_de_actividad,
    puede_gestionar_actividad,
    puede_ver_pin_actividad,
    EsInstructorOSuperAdmin,
    obtener_alcance_listas_asistencia,
    puede_corregir_asistencia,
    ventana_operativa_24h_abierta,
)
from .asistencia_utils import (
    MAX_INTENTOS_GPS,
    MAX_INTENTOS_PIN,
    calcular_distancia_haversine_m,
    construir_checkin_estado,
    evaluar_ventana_checkin,
)
from .servicios_cierre import (
    HORAS_VENTANA_CIERRE,
    cerrar_asistencia_actividad_si_vencio,
    cerrar_asistencias_vencidas_de_usuario,
    penalizar_cursos_hijos_inconclusos,
    procesar_cancelacion_curso,
)
from .servicios_recordatorios import generar_recordatorios_pendientes_de_usuario

CONTENEDOR_GENERAL_TITULO = "Actividades Generales UNIX"
LIMITE_EXPOSITORES = 10

# Obtengo el número de control del usuario según el perfil asociado (alumno, externo o instructor).
def obtener_numero_control_usuario(usuario):
    if hasattr(usuario, 'alumno'):
        return usuario.alumno.numero_control
    if hasattr(usuario, 'externo'):
        return usuario.externo.numero_control
    if hasattr(usuario, 'instructor'):
        return usuario.instructor.numero_control
    # Retorno None cuando el usuario no tiene alguno de estos perfiles.
    return None

# Adapto los estados de las actividades al formato esperado por el frontend
def estado_actividad_para_frontend(estado_db):
    mapa = {
        'publicada': 'publicado',
        'finalizada': 'finalizado',
        'cancelada': 'cancelado',
    }
    return mapa.get(estado_db, estado_db)

# Convierte una solicitud de expositor en un diccionario serializable.
def serializar_solicitud(sol):
    # Incluyo incluyendo los datos de la actividad, el solicitante y la información del proceso de revisión.
    return {
        "solicitud_id": str(sol.id),
        "actividad_id": str(sol.actividad_id),
        "actividad_titulo": sol.actividad.titulo,
        "actividad_tipo": tipo_para_frontend(sol.actividad.tipo),
        "actividad_estado": estado_actividad_para_frontend(sol.actividad.estado),
        "solicitante": {
            "usuario_id": sol.usuario.id,
            "nombre_completo": sol.usuario.nombre_completo,
            "email": sol.usuario.email,
            "rol": sol.usuario.rol,
            "numero_control": obtener_numero_control_usuario(sol.usuario) or "Sin ID",
        },
        "tema_propuesto": sol.tema_propuesto,
        "objetivo_platica": sol.objetivo_platica,
        "experiencia": sol.experiencia or "",
        "estado": sol.estado,
        "revisado_por": sol.revisado_por.nombre_completo if sol.revisado_por else None,
        "revisado_at": sol.revisado_at,
        "created_at": sol.created_at,
    }

# Función para filtrar actividades según los permisos y la relación del usuario con ellas.
def queryset_actividades_visibles(user):
    """
    - Superusuarios: todas las actividades.
    - Usuarios generales: reclutando, publicada, en_curso, finalizada, cancelada (historial).
    - Responsables, respaldo y expositores aprobados: también ven sus actividades en borrador.
    """
    qs = Actividad.objects.select_related(
        'macro_evento', 'instructor__usuario', 'instructor_respaldo__usuario'
    ).prefetch_related(
        obtener_prefetch_expositores(),
        obtener_prefetch_responsables(),
    ).annotate(
        inscritos_actuales=Count(
            'asistencias',
            filter=~Q(asistencias__estado='cancelada'),
            distinct=True,
        )
    )

    if user.is_superuser:
        return qs

    if (user.rol or '').capitalize() == 'Externo':
        estado_ext = user.externo.estado_integracion if hasattr(user, 'externo') else 'en_espera_asignacion'
        if estado_ext == 'en_espera_asignacion':
            return qs.none()
        if estado_ext == 'asignado':
            return qs.filter(
                Q(expositores_asignados__usuario=user) | Q(responsables__usuario=user)
            ).distinct()

    es_borrador_propio = Q(estado='borrador') & (
        Q(instructor__usuario=user)
        | Q(instructor_respaldo__usuario=user)
        | Q(responsables__usuario=user)
        | Q(expositores_asignados__usuario=user)
    )
    es_publica_o_historica = Q(estado__in=['reclutando', 'publicada', 'en_curso', 'finalizada', 'cancelada'])

    return qs.filter(es_publica_o_historica | es_borrador_propio).distinct()

def tipo_para_frontend(tipo_db):
    return MAPA_TIPO_FRONT.get(tipo_db, (tipo_db or '').lower())

def buscar_sede_itc(nombre_lugar):
    limpio = (nombre_lugar or '').strip()
    if not limpio:
        return None
    if limpio in LUGARES_ITC:
        return LUGARES_ITC[limpio]
    limpio_lower = limpio.lower()
    for clave, info in LUGARES_ITC.items():
        if clave.lower() == limpio_lower or (info.get("nombre") or "").lower() == limpio_lower:
            return info
    return None

# Autocompleta geocerca si coincide con LUGARES_ITC.
def aplicar_reglas_lugar_y_fechas(tipo_db, datos_limpios):
    """
    Mantiene la regla de curso: siempre 'En línea', sin coordenadas físicas ni fecha de fin.
    """
    if (tipo_db or '').lower() == 'curso':
        return {
            "lugar": "En línea",
            "latitud_actividad": None,
            "longitud_actividad": None,
            "radio_geocerca_m": 50,
            "fecha_fin": None,
        }

    nombre_lugar = (datos_limpios.get('lugar') or '').strip()
    info_sede = buscar_sede_itc(nombre_lugar)
    if info_sede:
        return {
            "lugar": info_sede["nombre"],
            "latitud_actividad": info_sede["latitud"],
            "longitud_actividad": info_sede["longitud"],
            "radio_geocerca_m": info_sede["radio_geocerca_m"],
            "fecha_fin": datos_limpios.get("fecha_fin"),
        }

    return {
        "lugar": nombre_lugar or None,
        "latitud_actividad": datos_limpios.get("latitud_actividad"),
        "longitud_actividad": datos_limpios.get("longitud_actividad"),
        "radio_geocerca_m": datos_limpios.get("radio_geocerca_m", 50),
        "fecha_fin": datos_limpios.get("fecha_fin"),
    }

def obtener_contenedor_por_defecto(usuario_admin):
    """
    Para cuando en la ventana unificada se crea un Taller, Curso o Exposición suelto
    sin seleccionar un Macro Evento padre, cumpliendo el NOT NULL de Supabase.
    """
    contenedor, _ = MacroEvento.objects.get_or_create(
        titulo=CONTENEDOR_GENERAL_TITULO,
        defaults={
            "descripcion": "Contenedor general para cursos, talleres y foros individuales.",
            "estado": "publicado",
            "creado_por": usuario_admin,
        }
    )
    return contenedor

def validar_fechas_hija_en_rango_padre(macro_evento, tipo_db, fecha_inicio, fecha_fin):
    """
    DEC-039 / FR-048: Ninguna actividad hija puede iniciar antes del Evento Padre
    ni terminar después del Evento Padre. Para Cursos hijos (fecha_fin=NULL),
    su fecha_inicio debe caer dentro del rango del padre.
    """
    if not macro_evento or macro_evento.titulo == CONTENEDOR_GENERAL_TITULO:
        return None

    if macro_evento.fecha_inicio and fecha_inicio and fecha_inicio < macro_evento.fecha_inicio:
        return "La fecha de inicio de la actividad hija no puede ser anterior a la fecha de inicio del Evento Padre."
    if macro_evento.fecha_fin and fecha_inicio and fecha_inicio > macro_evento.fecha_fin:
        return "La fecha de inicio de la actividad hija no puede ser posterior a la fecha de finalización del Evento Padre."

    if (tipo_db or '').lower() != 'curso':
        if macro_evento.fecha_inicio and fecha_fin and fecha_fin < macro_evento.fecha_inicio:
            return "La fecha de finalización de la actividad hija no puede ser anterior a la fecha de inicio del Evento Padre."
        if macro_evento.fecha_fin and fecha_fin and fecha_fin > macro_evento.fecha_fin:
            return "La fecha de finalización de la actividad hija no puede ser posterior a la fecha de finalización del Evento Padre."

    return None

def validar_pin_obligatorio_para_publicacion(tipo_db, estado_db, pin_valor):
    """
    DEC-045: Al crear o cambiar un Taller o Foro a 'publicada'/'en_curso',
    es obligatorio contar con un PIN numérico de exactamente 6 dígitos.
    """
    if (tipo_db or '') == 'Curso':
        return None
    if estado_db in ('publicada', 'en_curso'):
        if not isinstance(pin_valor, str) or not REGEX_PIN_6_DIGITOS.match(pin_valor):
            return Response(
                {
                    "error": "Los Talleres y Foros requieren un PIN numérico de 6 dígitos para poder publicarse.",
                    "codigo": "pin_requerido_para_publicar",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
    return None

def validar_contenido_curso_para_publicacion(tipo_db, estado_db, contenido_bloques):
    """
    DEC-041 / DEC-046:
    - En Taller/Foro, fuerza lista vacía (o rechaza si llega contenido no vacío).
    - En Curso con estado 'publicada' o 'en_curso', exige >= 1 módulo, >= 1 tema y >= 1 bloque obligatorio.
    Devuelve (contenido_normalizado, error_response).
    """
    if (tipo_db or '') != 'Curso':
        return [], None

    exigir = estado_db in ('publicada', 'en_curso')
    try:
        normalizado = validar_y_normalizar_contenido_bloques(
            contenido_bloques,
            exigir_publicable=exigir,
        )
    except CursoSchemaError as exc:
        return None, Response(
            {"error": exc.mensaje, "codigo": exc.codigo},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return normalizado, None

def serializar_actividad(act, usuario=None, incluir_pin=False, resumen_nivel=None):
    """Serializo la actividad y, si corresponde, incluyo datos del usuario o de la gestión administrativa."""
    inscritos = getattr(act, 'inscritos_actuales', None)
    if inscritos is None:
        inscritos = act.asistencias.exclude(estado='cancelada').count()

    pendientes = getattr(act, 'solicitudes_pendientes', None)
    if pendientes is None:
        pendientes = act.solicitudes_expositor.filter(estado='pendiente').count()

    expositores_qs = getattr(act, 'expositores_asignados_list', None)
    if expositores_qs is None:
        expositores_qs = list(
            act.expositores_asignados.select_related(
                'usuario__alumno', 'usuario__externo', 'solicitud', 'asignado_por'
            ).order_by('asignado_at')
        )

    expositores_data = [
        {
            "expositor_registro_id": exp.id,
            "solicitud_id": str(exp.solicitud_id) if exp.solicitud_id else None,
            "origen": exp.origen,
            "usuario_id": exp.usuario.id,
            "nombre_completo": exp.usuario.nombre_completo,
            "rol": exp.usuario.rol,
            "numero_control": obtener_numero_control_usuario(exp.usuario),
            "tema_propuesto": exp.solicitud.tema_propuesto if exp.solicitud else None,
            "asignado_por": exp.asignado_por.nombre_completo if exp.asignado_por else None,
            "asignado_at": exp.asignado_at,
        }
        for exp in expositores_qs
    ]

    responsables_qs = getattr(act, 'responsables_list', None)
    if responsables_qs is None:
        responsables_qs = list(
            act.responsables.select_related(
                'usuario__instructor', 'usuario__alumno', 'usuario__externo'
            ).order_by('tipo_responsabilidad', 'asignado_at')
        )

    responsables_data = [
        {
            "usuario_id": r.usuario.id,
            "nombre_completo": r.usuario.nombre_completo,
            "email": r.usuario.email,
            "rol": r.usuario.rol,
            "numero_control": obtener_numero_control_usuario(r.usuario),
            "tipo_responsabilidad": r.tipo_responsabilidad,
        }
        for r in responsables_qs
    ]

    cupo_max = act.cupo_maximo
    disponibles = max(cupo_max - inscritos, 0) if cupo_max is not None else None
    porcentaje = min(round((inscritos / cupo_max) * 100), 100) if cupo_max else 0
    tipo_front = tipo_para_frontend(act.tipo)
    estado_front = estado_actividad_para_frontend(act.estado)
    es_subevento = bool(act.macro_evento and act.macro_evento.titulo != CONTENEDOR_GENERAL_TITULO)
    # Incluyo la dificultad y el XP mínimo que requiere la actividad.
    info_dificultad = obtener_info_dificultad(getattr(act, 'dificultad', 'basico'))
    info_turno = clasificar_turno_actividad(act)

    total_aprobados = len(expositores_data)
    cupos_exp_disponibles = max(LIMITE_EXPOSITORES - total_aprobados, 0)

    data = {
        "actividad_id": str(act.id),
        "macro_evento_id": str(act.macro_evento_id),
        "macro_evento_titulo": act.macro_evento.titulo if act.macro_evento else None,
        "es_subevento": es_subevento,
        "titulo": act.titulo,
        "descripcion": act.descripcion,
        "tipo": tipo_front,
        "estado": estado_front,
        "dificultad": info_dificultad["dificultad"],
        "dificultad_etiqueta": info_dificultad["dificultad_etiqueta"],
        "xp_minimo_requerido": info_dificultad["xp_minimo_requerido"],
        "solo_lectura": act.estado in ['finalizada', 'cancelada'],
        "lugar": act.lugar,
        "portada_url": act.portada_url,
        "latitud_actividad": act.latitud_actividad,
        "longitud_actividad": act.longitud_actividad,
        "radio_geocerca_m": act.radio_geocerca_m,
        "fecha_inicio": act.fecha_inicio,
        "fecha_fin": act.fecha_fin,
        "turno_actividad": info_turno["turno_actividad"],
        "turno_actividad_etiqueta": info_turno["turno_actividad_etiqueta"],
        "cupo_ilimitado": cupo_max is None,
        "cupo_maximo": cupo_max,
        "inscritos_actuales": inscritos,
        "lugares_disponibles": disponibles,
        "porcentaje_ocupacion": porcentaje,
        "puntos_xp": act.puntos_xp,
        "contenido_bloques": act.contenido_bloques,
        "instructor": {
            "instructor_id": act.instructor.id,
            "usuario_id": act.instructor.usuario.id,
            "nombre_completo": act.instructor.usuario.nombre_completo,
            "numero_control": act.instructor.numero_control,
            "email": act.instructor.usuario.email,
        } if act.instructor else None,
        "instructor_respaldo": {
            "instructor_id": act.instructor_respaldo.id,
            "usuario_id": act.instructor_respaldo.usuario.id,
            "nombre_completo": act.instructor_respaldo.usuario.nombre_completo,
            "numero_control": act.instructor_respaldo.numero_control,
            "email": act.instructor_respaldo.usuario.email,
        } if act.instructor_respaldo else None,
        "responsables": responsables_data,
        "expositores": expositores_data,
        "cupo_expositores_max": LIMITE_EXPOSITORES,
        "expositores_aprobados": total_aprobados,
        "cupos_expositores_disponibles": cupos_exp_disponibles,
        "solicitudes_pendientes": pendientes,
        "permite_solicitudes": tipo_front in ['taller', 'foro'],
    }

    if incluir_pin:
        data["pin_asistencia"] = act.pin_asistencia

    if usuario is not None:
        # Agrego permisos y opciones de inscripción específicos del usuario autenticado.
        rol_usuario = (usuario.rol or '').capitalize()
        es_encargado = puede_gestionar_actividad(usuario, act)
        es_expositor_aprobado = any(e["usuario_id"] == usuario.id for e in expositores_data)

        padre_estado = act.macro_evento.estado if es_subevento else None
        padre_permite_postulacion = (
            not es_subevento
            or padre_estado == 'reclutando'
            or (padre_estado == 'publicado' and rol_usuario == 'Alumno')
        )
        ya_postulado = act.solicitudes_expositor.filter(usuario_id=usuario.id).exists()

        data["es_encargado"] = es_encargado
        data["es_expositor_aprobado"] = es_expositor_aprobado
        data["puede_gestionar_solicitudes"] = es_encargado and tipo_front in ['taller', 'foro']
        data["puede_postularse"] = (
            rol_usuario in ['Alumno', 'Externo']
            and tipo_front in ['taller', 'foro']
            and act.estado == 'reclutando'
            and padre_permite_postulacion
            and cupos_exp_disponibles > 0
            and not es_expositor_aprobado
            and not ya_postulado
        )
        # Indico que solo los alumnos generan XP; los instructores pueden participar sin obtenerlo.
        data["genera_xp"] = rol_usuario == 'Alumno'
        data["mostrar_banner_turno"] = obtener_turno_usuario(usuario) == 'no_definido'

        ya_inscrito = act.asistencias.filter(usuario_id=usuario.id).exclude(estado='cancelada').exists()
        # Delego en niveles.py la decisión de inscripción, incluido el requisito de XP.
        puede_inscribirse, motivo_bloqueo, bloqueado_por_dificultad = evaluar_elegibilidad_actividad_detallada(
            act,
            usuario,
            inscritos_actuales=inscritos,
            resumen_nivel=resumen_nivel,
            ya_inscrito=ya_inscrito,
        )
        data["ya_inscrito"] = ya_inscrito
        data["puede_inscribirse"] = puede_inscribirse
        data["bloqueado_por_dificultad"] = bloqueado_por_dificultad
        data["motivo_bloqueo"] = motivo_bloqueo

        # FR-081 / BE-03: PIN visible solo para Super Admin, responsables y expositores aprobados
        if not incluir_pin and puede_ver_pin_actividad(usuario, act):
            data["pin_asistencia"] = act.pin_asistencia

    return data

def serializar_macro_evento(ev, subeventos_filtrados=None, usuario=None, incluir_pin=False, resumen_nivel=None):
    """Serializo el macroevento y sus subeventos, incluyendo la elegibilidad si recibo un usuario."""
    # Reutilizo los subeventos precargados cuando la vista ya los consultó con filtros.
    lista_acts = subeventos_filtrados if subeventos_filtrados is not None else ev.actividades.all()
    nivel_usr = resumen_nivel
    if usuario is not None and nivel_usr is None:
        # Calculo el nivel una sola vez y lo comparto al serializar todos los subeventos.
        nivel_usr = obtener_resumen_nivel_usuario(usuario)

    subeventos = [
        serializar_actividad(act, usuario=usuario, incluir_pin=incluir_pin, resumen_nivel=nivel_usr)
        for act in lista_acts
    ]
    total_inscritos = getattr(ev, 'total_inscritos', None)
    if total_inscritos is None:
        total_inscritos = ev.inscritos.exclude(estado='cancelada').count()

    info_dificultad = obtener_info_dificultad(getattr(ev, 'dificultad', 'basico'))

    data = {
        "macro_evento_id": str(ev.id),
        "titulo": ev.titulo,
        "descripcion": ev.descripcion,
        "lugar": ev.lugar,
        "portada_url": ev.portada_url,
        "estado": ev.estado,
        "dificultad": info_dificultad["dificultad"],
        "dificultad_etiqueta": info_dificultad["dificultad_etiqueta"],
        "solo_lectura": ev.estado in ['finalizado', 'cancelado'],
        "fecha_inicio": ev.fecha_inicio,
        "fecha_fin": ev.fecha_fin,
        "total_inscritos": total_inscritos,
        "total_subeventos": len(subeventos),
        "subeventos": subeventos,
    }

    if usuario is not None:
        # Evalúo el acceso al macroevento con el mismo resumen de nivel que usé para sus subeventos.
        mi_insc = ev.inscritos.filter(usuario_id=usuario.id).exclude(estado='cancelada').first()
        ya_inscrito = mi_insc is not None
        puede_inscribirse, motivo_bloqueo = evaluar_elegibilidad_macro_evento(
            ev, usuario, resumen_nivel=nivel_usr, ya_inscrito=ya_inscrito
        )
        data["ya_inscrito"] = ya_inscrito
        data["mi_estado_inscripcion"] = (
            derivar_estado_inscripcion_macro(mi_insc, ev) if mi_insc is not None else None
        )
        data["puede_inscribirse"] = puede_inscribirse
        data["motivo_bloqueo"] = motivo_bloqueo

    return data

def _serializar_fila_asistencia_expositor(asist):
    """DEC-011 / DEC-042: Serializer minimalista estricto de 4 campos para Expositor aprobado."""
    return {
        "asistencia_id": str(asist.id),
        "nombre_completo": asist.usuario.nombre_completo,
        "numero_control": obtener_numero_control_usuario(asist.usuario) or "Sin ID",
        "estado": asist.estado,
    }


def _serializar_fila_asistencia_completa(asist, puede_corregir_lista):
    return {
        "asistencia_id": str(asist.id),
        "usuario_id": asist.usuario_id,
        "nombre_completo": asist.usuario.nombre_completo,
        "email": asist.usuario.email,
        "rol": asist.usuario.rol,
        "numero_control": obtener_numero_control_usuario(asist.usuario) or "Sin ID",
        "estado": asist.estado,
        "metodo": asist.metodo,
        "asistio_at": asist.asistio_at,
        "distancia_metros": asist.distancia_metros,
        "intentos_pin": asist.intentos_pin,
        "intentos_gps": asist.intentos_gps,
        "pin_validado": asist.pin_validado_at is not None,
        "gps_validado": asist.gps_validado_at is not None,
        "por_cuenta_propia": asist.por_cuenta_propia,
        "puede_corregir": puede_corregir_lista,
    }

def crear_notificacion_idempotente(usuario, tipo, titulo, mensaje, clave_idempotencia, actividad=None, macro_evento=None):
    """Registra una notificación interna evitando duplicados mediante clave_idempotencia."""
    Notificacion.objects.get_or_create(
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

# Verifica si el usuario corresponde al instructor encargado de la actividad.
def es_instructor_encargado(user, actividad):
    """
    Retorna True cuando el usuario está asignado como instructor y coincide
    con el usuario relacionado a dicho perfil; de lo contrario, retorna False.
    """
    return es_responsable_de_actividad(user, actividad)

def obtener_prefetch_responsables():
    return Prefetch(
        'responsables',
        queryset=ActividadResponsable.objects.select_related(
            'usuario__instructor', 'usuario__alumno', 'usuario__externo'
        ).order_by('tipo_responsabilidad', 'asignado_at'),
        to_attr='responsables_list'
    )

def resolver_responsables_y_respaldo(datos, actividad_actual=None):
    """
    Valida y resuelve (instructor_obj, instructor_respaldo_obj, lista_responsables, error_response).
    Garantiza:
    - Al menos un instructor de respaldo (actividades_respaldo_obligatorio_ck).
    - Exactamente un titular en actividad_responsables cuando se crea o actualiza la lista.
    """
    instructor_obj = actividad_actual.instructor if actividad_actual else None
    if 'instructor_id' in datos:
        if datos['instructor_id'] is None:
            instructor_obj = None
        else:
            try:
                instructor_obj = Instructor.objects.select_related('usuario').get(id=datos['instructor_id'])
            except Instructor.DoesNotExist:
                return None, None, None, Response(
                    {"error": f"El Instructor con ID {datos['instructor_id']} no existe."},
                    status=status.HTTP_404_NOT_FOUND
                )

    respaldo_obj = actividad_actual.instructor_respaldo if actividad_actual else None
    if 'instructor_respaldo_id' in datos:
        if datos['instructor_respaldo_id'] is None:
            return None, None, None, Response(
                {"error": "El instructor de respaldo es obligatorio y no puede quedar vacío."},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            respaldo_obj = Instructor.objects.select_related('usuario').get(id=datos['instructor_respaldo_id'])
        except Instructor.DoesNotExist:
            return None, None, None, Response(
                {"error": f"El Instructor de respaldo con ID {datos['instructor_respaldo_id']} no existe."},
                status=status.HTTP_404_NOT_FOUND
            )

    responsables_resueltos = None
    if 'responsables' in datos:
        entrada_resp = datos.get('responsables') or []
        if not entrada_resp:
            return None, None, None, Response(
                {"error": "Toda actividad debe tener al menos un responsable titular."},
                status=status.HTTP_400_BAD_REQUEST
            )
        vistos = set()
        titulares = []
        responsables_resueltos = []
        for item in entrada_resp:
            uid = item['usuario_id']
            if uid in vistos:
                return None, None, None, Response(
                    {"error": "No se puede repetir el mismo usuario en la lista de responsables."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            vistos.add(uid)
            try:
                u_obj = Usuario.objects.select_related('instructor').get(id=uid, is_active=True)
            except Usuario.DoesNotExist:
                return None, None, None, Response(
                    {"error": f"El usuario responsable con ID {uid} no existe o está inactivo."},
                    status=status.HTTP_404_NOT_FOUND
                )
            tipo_r = item.get('tipo_responsabilidad', 'colaborador')
            if tipo_r == 'titular':
                titulares.append(u_obj)
            responsables_resueltos.append((u_obj, tipo_r))

        if len(titulares) != 1:
            return None, None, None, Response(
                {"error": "La lista de responsables debe contener exactamente un usuario con tipo_responsabilidad='titular'."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Si el titular es Instructor y no enviaron respaldo explícito, se infiere como respaldo
        titular_user = titulares[0]
        if respaldo_obj is None and hasattr(titular_user, 'instructor'):
            respaldo_obj = titular_user.instructor
        if instructor_obj is None and hasattr(titular_user, 'instructor'):
            instructor_obj = titular_user.instructor

    # Inferencia automática de respaldo desde instructor_id cuando no se envía separado
    if respaldo_obj is None and instructor_obj is not None:
        respaldo_obj = instructor_obj

    if respaldo_obj is None:
        return None, None, None, Response(
            {"error": "Toda actividad debe contar con un instructor de respaldo obligatorio (instructor_respaldo_id o instructor_id)."},
            status=status.HTTP_400_BAD_REQUEST
        )

    # En creación sin lista explícita de responsables, el titular por defecto es el instructor/respaldo
    if actividad_actual is None and responsables_resueltos is None:
        titular_default = (instructor_obj or respaldo_obj).usuario
        responsables_resueltos = [(titular_default, 'titular')]
        if instructor_obj is None:
            instructor_obj = respaldo_obj

    return instructor_obj, respaldo_obj, responsables_resueltos, None

def sincronizar_responsables_actividad(actividad, responsables_resueltos, asignado_por):
    """Persiste actividad_responsables respetando el índice único de un solo titular."""
    if responsables_resueltos is None:
        return
    # Limpia responsables previos para evitar colisión temporal con actividad_responsables_un_titular_uq
    ActividadResponsable.objects.filter(actividad=actividad).delete()
    ActividadResponsable.objects.bulk_create([
        ActividadResponsable(
            actividad=actividad,
            usuario=u_obj,
            tipo_responsabilidad=tipo_r,
            asignado_por=asignado_por,
        )
        for u_obj, tipo_r in responsables_resueltos
    ])

def rechazar_solicitudes_pendientes_con_notificacion(actividad, revisor, ahora, motivo_suffix):
    """
    Rechaza automáticamente todas las solicitudes pendientes de una actividad
    y genera una notificación idempotente para cada solicitante (DEC-017).
    """
    pendientes = list(
        SolicitudExpositor.objects.filter(actividad=actividad, estado='pendiente')
        .select_related('usuario')
    )
    if not pendientes:
        return 0

    ids = [sol.id for sol in pendientes]
    SolicitudExpositor.objects.filter(id__in=ids).update(
        estado='rechazada',
        revisado_por=revisor,
        revisado_at=ahora,
    )

    for sol in pendientes:
        crear_notificacion_idempotente(
            usuario=sol.usuario,
            tipo='solicitud_rechazada',
            titulo=f"Solicitud de expositor no seleccionada: {actividad.titulo}",
            mensaje=f"Tu solicitud para exponer en '{actividad.titulo}' fue rechazada automáticamente ({motivo_suffix}).",
            clave_idempotencia=f"sol-exp:{sol.id}:rechazada",
            actividad=actividad,
            macro_evento=actividad.macro_evento if actividad.macro_evento_id else None,
        )
    return len(pendientes)

def obtener_prefetch_expositores():
    return Prefetch(
        'expositores_asignados',
        queryset=ActividadExpositor.objects.select_related(
            'usuario__alumno', 'usuario__externo', 'solicitud', 'asignado_por'
        ).order_by('asignado_at'),
        to_attr='expositores_asignados_list'
    )

def _serializar_invitacion(inv, incluir_actividad=True):
    data = {
        "invitacion_id": str(inv.id),
        "actividad_id": str(inv.actividad_id),
        "estado": inv.estado,
        "usuario_invitado_id": inv.usuario_invitado_id,
        "usuario_reclamante_id": inv.usuario_reclamante_id,
        "primer_acceso_at": inv.primer_acceso_at,
        "consumido_at": inv.consumido_at,
        "expires_at": inv.expires_at,
        "revocado_at": inv.revocado_at,
        "motivo_revocacion": inv.motivo_revocacion,
        "created_at": inv.created_at,
    }
    if incluir_actividad and inv.actividad_id:
        act = inv.actividad
        data["actividad"] = {
            "actividad_id": str(act.id),
            "titulo": act.titulo,
            "descripcion": act.descripcion,
            "tipo": tipo_para_frontend(act.tipo),
            "estado": estado_actividad_para_frontend(act.estado),
            "fecha_inicio": act.fecha_inicio,
            "fecha_fin": act.fecha_fin,
            "lugar": act.lugar,
            "macro_evento_id": str(act.macro_evento_id),
            "macro_evento_titulo": act.macro_evento.titulo if act.macro_evento_id else None,
            "macro_evento_estado": act.macro_evento.estado if act.macro_evento_id else None,
        }
    return data

def _validar_y_reclamar_invitacion(invitacion, actividad, user, permitir_consumida_propia=False):
    """
    Aplica en orden estricto las reglas DEC-036 y DEC-040 dentro de una transacción activa:
    1. Revocada -> 410
    2. Consumida -> 200 (mismo usuario en GET) / 409 (mismo en POST) / 403 enlace_un_solo_uso (tercero)
    3. Borrador (padre o actividad) -> 409 enlace_no_activo SIN consumir ni registrar primer acceso
    4. Caducada (TTL o salida de reclutando en padre/actividad) -> 410 enlace_caducado
    5. Propiedad de un solo uso -> 403 enlace_un_solo_uso (tercero) o enlace_solo_externos (otro rol)
    6. Cupo disponible (< 10) -> 409 cupo_expositores_lleno
    7. Reclamo atómico del primer Externo + notificación interna de respaldo (sin token plano)
    """
    ahora = timezone.now()
    es_subevento = bool(actividad.macro_evento and actividad.macro_evento.titulo != CONTENEDOR_GENERAL_TITULO)

    if invitacion.estado == 'revocada':
        return Response(
            {"error": "Este enlace de invitación fue revocado.", "codigo": "enlace_revocado"},
            status=status.HTTP_410_GONE,
        )

    if invitacion.estado == 'consumida':
        if invitacion.usuario_reclamante_id == user.id:
            if permitir_consumida_propia:
                return None
            return Response(
                {"error": "Ya completaste tu registro con esta invitación.", "codigo": "invitacion_ya_completada"},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(
            {"error": "Este enlace es de un solo uso y ya fue utilizado por otro usuario.", "codigo": "enlace_un_solo_uso"},
            status=status.HTTP_403_FORBIDDEN,
        )

    # DEC-040: Protección en Borrador ANTES de reclamar o caducar
    if actividad.estado == 'borrador' or (es_subevento and actividad.macro_evento.estado == 'borrador'):
        return Response(
            {
                "error": "Este enlace aún no está activo porque el evento o la actividad siguen en borrador.",
                "codigo": "enlace_no_activo",
            },
            status=status.HTTP_409_CONFLICT,
        )

    # DEC-040: Caducidad automática por TTL o por salir de 'reclutando'
    padre_fuera_reclutando = es_subevento and actividad.macro_evento.estado != 'reclutando'
    if (
        invitacion.estado == 'caducada'
        or ahora > invitacion.expires_at
        or actividad.estado != 'reclutando'
        or padre_fuera_reclutando
    ):
        if invitacion.estado in ('pendiente', 'reclamada'):
            invitacion.estado = 'caducada'
            invitacion.save(update_fields=['estado'])
        return Response(
            {"error": "Este enlace de invitación ha caducado.", "codigo": "enlace_caducado"},
            status=status.HTTP_410_GONE,
        )

    # DEC-036: Validación de titularidad (un solo uso)
    if invitacion.usuario_invitado_id and invitacion.usuario_invitado_id != user.id:
        return Response(
            {"error": "Este enlace es de un solo uso y pertenece a otro usuario.", "codigo": "enlace_un_solo_uso"},
            status=status.HTTP_403_FORBIDDEN,
        )

    if invitacion.usuario_reclamante_id and invitacion.usuario_reclamante_id != user.id:
        return Response(
            {"error": "Este enlace es de un solo uso y ya está siendo utilizado por otro usuario.", "codigo": "enlace_un_solo_uso"},
            status=status.HTTP_403_FORBIDDEN,
        )

    if (user.rol or '').capitalize() != 'Externo':
        return Response(
            {"error": "Este enlace de invitación es exclusivo para usuarios con rol Externo.", "codigo": "enlace_solo_externos"},
            status=status.HTTP_403_FORBIDDEN,
        )

    if ActividadExpositor.objects.filter(actividad=actividad).count() >= LIMITE_EXPOSITORES:
        return Response(
            {"error": f"Esta actividad ya alcanzó el cupo máximo de {LIMITE_EXPOSITORES} expositores.", "codigo": "cupo_expositores_lleno"},
            status=status.HTTP_409_CONFLICT,
        )

    # Primer acceso válido: fija atómicamente al Externo y crea respaldo en notificaciones
    if invitacion.usuario_reclamante_id is None:
        invitacion.usuario_reclamante = user
        invitacion.primer_acceso_at = ahora
        invitacion.estado = 'reclamada'
        invitacion.save(update_fields=['usuario_reclamante', 'primer_acceso_at', 'estado'])
        crear_notificacion_idempotente(
            usuario=user,
            tipo='invitacion_expositor',
            titulo=f"Invitación como expositor: {actividad.titulo}",
            mensaje=f"Tienes una invitación activa para completar tu registro como expositor en '{actividad.titulo}'.",
            clave_idempotencia=f"inv-exp:{invitacion.id}:usuario:{user.id}",
            actividad=actividad,
            macro_evento=actividad.macro_evento,
        )

    return None

def _ejecutar_auto_aprobacion_invitacion(invitacion, actividad, user, safe_data):
    """Auto-aprueba atómicamente al Externo en actividad_expositores (DEC-032)."""
    if ActividadExpositor.objects.filter(actividad=actividad, usuario=user).exists():
        return Response(
            {"error": "Ya estás registrado como expositor en esta actividad."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    aprobadas_previas = ActividadExpositor.objects.filter(actividad=actividad).count()
    if aprobadas_previas >= LIMITE_EXPOSITORES:
        return Response(
            {"error": f"Esta actividad ya alcanzó el cupo máximo de {LIMITE_EXPOSITORES} expositores.", "codigo": "cupo_expositores_lleno"},
            status=status.HTTP_409_CONFLICT,
        )

    ahora = timezone.now()
    solicitud, _ = SolicitudExpositor.objects.update_or_create(
        actividad=actividad,
        usuario=user,
        defaults={
            "tema_propuesto": safe_data['tema_propuesto'],
            "objetivo_platica": safe_data['objetivo_platica'],
            "experiencia": safe_data['experiencia'],
            "estado": 'aprobada',
            "revisado_por": invitacion.creado_por,
            "revisado_at": ahora,
        },
    )

    # origen='invitacion' exige solicitud=None por constraint actividad_expositores_origen_ck
    registro = ActividadExpositor.objects.create(
        actividad=actividad,
        usuario=user,
        origen='invitacion',
        solicitud=None,
        asignado_por=invitacion.creado_por,
    )

    invitacion.estado = 'consumida'
    invitacion.consumido_at = ahora
    invitacion.solicitud = solicitud
    invitacion.save(update_fields=['estado', 'consumido_at', 'solicitud'])

    estado_ext_payload = None
    if hasattr(user, 'externo'):
        if user.externo.estado_integracion == 'en_espera_asignacion':
            user.externo.estado_integracion = 'asignado'
            user.externo.save(update_fields=['estado_integracion'])
        estado_ext_payload = obtener_estado_externo_payload(user.externo)

    crear_notificacion_idempotente(
        usuario=user,
        tipo='solicitud_aprobada',
        titulo=f"Participación confirmada: {actividad.titulo}",
        mensaje=f"Tu registro por invitación como expositor en '{actividad.titulo}' fue aprobado automáticamente.",
        clave_idempotencia=f"inv-exp:{invitacion.id}:aprobada",
        actividad=actividad,
        macro_evento=actividad.macro_evento,
    )

    aprobadas_actuales = aprobadas_previas + 1
    auto_rechazadas = 0
    if aprobadas_actuales >= LIMITE_EXPOSITORES:
        auto_rechazadas = rechazar_solicitudes_pendientes_con_notificacion(
            actividad, invitacion.creado_por, ahora, f"cupo completo ({LIMITE_EXPOSITORES}/{LIMITE_EXPOSITORES})"
        )

    solicitud = SolicitudExpositor.objects.select_related(
        'actividad', 'usuario__alumno', 'usuario__externo', 'revisado_por'
    ).get(id=solicitud.id)

    return Response(
        {
            "mensaje": f"Tu participación como expositor en '{actividad.titulo}' fue aprobada automáticamente.",
            "expositor_registro_id": registro.id,
            "origen": registro.origen,
            "actividad_id": str(actividad.id),
            "actividad_estado": estado_actividad_para_frontend(actividad.estado),
            "expositores_aprobados": aprobadas_actuales,
            "cupos_disponibles": max(LIMITE_EXPOSITORES - aprobadas_actuales, 0),
            "auto_rechazadas": auto_rechazadas,
            "estado_externo": estado_ext_payload,
            "solicitud": serializar_solicitud(solicitud),
        },
        status=status.HTTP_201_CREATED,
    )

def _externo_tiene_acceso_catalogo(user):
    if user.is_superuser or (user.rol or '').capitalize() != 'Externo':
        return True
    estado_ext = user.externo.estado_integracion if hasattr(user, 'externo') else 'en_espera_asignacion'
    return estado_ext in ESTADOS_EXTERNO_CON_CATALOGO

# Catálogo de sedes y buscador de encargados (solo profesores)
class SuperAdminCatalogosEventoView(APIView):
    permission_classes = [IsAuthenticated, EsSuperAdmin]

    def get(self, request):
        # Filtro triple (?q=) para el buscador de "Encargados del evento" (Nombre, ID o Correo)
        busqueda = (request.query_params.get('q') or '').strip()

        instructores_qs = Instructor.objects.select_related('usuario').all().order_by('usuario__nombre_completo')
        if busqueda:
            instructores_qs = instructores_qs.filter(
                Q(usuario__nombre_completo__icontains=busqueda) |
                Q(usuario__email__icontains=busqueda) |
                Q(numero_control__icontains=busqueda)
            )

        instructores_data = [
            {
                "instructor_id": inst.id,
                "usuario_id": inst.usuario.id,
                "nombre_completo": inst.usuario.nombre_completo,
                "numero_control": inst.numero_control,
                "email": inst.usuario.email,
                "departamento": inst.departamento,
                "rol_etiqueta": "Instructor",
            }
            for inst in instructores_qs[:30]
        ]

        return Response({
            "lugares_itc": list(LUGARES_ITC.values()),
            "instructores": instructores_data,
            "alumnos_expositores": [],
        }, status=status.HTTP_200_OK)

# CRUD de Eventos (y subeventos)
class SuperAdminMacroEventosView(APIView):
    permission_classes = [IsAuthenticated, EsSuperAdmin]

    def get(self, request):
        filtro_estado = (request.query_params.get('estado') or '').strip().lower()
        # Normalizo la dificultad solicitada para filtrar los macroeventos.
        raw_dificultad = (request.query_params.get('dificultad') or '').strip().lower()

        eventos = MacroEvento.objects.exclude(
            titulo=CONTENEDOR_GENERAL_TITULO
        ).select_related('creado_por').prefetch_related(
            Prefetch(
                'actividades',
                queryset=Actividad.objects.select_related(
                    'macro_evento',
                    'instructor__usuario',
                    'instructor_respaldo__usuario',
                )
                .prefetch_related(
                    obtener_prefetch_expositores(),
                    obtener_prefetch_responsables(),
                )
                .annotate(
                    inscritos_actuales=Count(
                    'asistencias',
                    filter=~Q(asistencias__estado='cancelada'),
                    distinct=True,
                )
                )
            )
        ).annotate(
            total_inscritos=Count(
                'inscritos',
                filter=~Q(inscritos__estado='cancelada'),
                distinct=True,
            )
        ).order_by('-created_at')

        if filtro_estado and filtro_estado != 'todos':
            if filtro_estado not in ESTADOS_MACRO_EVENTO_VALIDOS:
                return Response(
                    {"error": f"Estado de evento inválido: '{filtro_estado}'. Valores permitidos: {', '.join(ESTADOS_MACRO_EVENTO_VALIDOS)}."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            eventos = eventos.filter(estado=filtro_estado)

        # Valido la dificultad solicitada antes de aplicarla al queryset de eventos.
        if raw_dificultad and raw_dificultad != 'todos':
            if raw_dificultad not in DIFICULTADES_VALIDAS:
                return Response(
                    {"error": f"Dificultad inválida: '{raw_dificultad}'. Valores permitidos: basico, intermedio, avanzado."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            eventos = eventos.filter(dificultad=raw_dificultad)

        return Response(
            [serializar_macro_evento(ev, incluir_pin=True) for ev in eventos],
            status=status.HTTP_200_OK
        )

    def post(self, request):
        serializer = SuperAdminMacroEventoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        with transaction.atomic():
            nuevo_evento = MacroEvento.objects.create(
                titulo=safe_data['titulo'].strip(),
                descripcion=safe_data.get('descripcion', '').strip(),
                lugar=(safe_data.get('lugar') or '').strip() or None,
                portada_url=safe_data.get('portada_url'),
                estado=safe_data.get('estado', 'borrador'),
                dificultad=safe_data.get('dificultad', 'basico'),
                fecha_inicio=safe_data.get('fecha_inicio'),
                fecha_fin=safe_data.get('fecha_fin'),
                creado_por=request.user,
            )

            subeventos_creados = []
            for sub in safe_data.get('subeventos', []):
                instructor_obj, respaldo_obj, resp_list, err = resolver_responsables_y_respaldo(sub)
                if err is not None:
                    transaction.set_rollback(True)
                    return err

                tipo_sub = sub.get('tipo', 'Taller')
                estado_sub = sub.get('estado') or normalizar_estado_actividad(nuevo_evento.estado)
                if tipo_sub == 'Curso' and estado_sub == 'reclutando':
                    estado_sub = 'borrador'

                geo = aplicar_reglas_lugar_y_fechas(tipo_sub, sub)
                fecha_inicio_sub = sub.get('fecha_inicio') or nuevo_evento.fecha_inicio
                error_rango = validar_fechas_hija_en_rango_padre(
                    nuevo_evento, tipo_sub, fecha_inicio_sub, geo['fecha_fin']
                )
                if error_rango:
                    transaction.set_rollback(True)
                    return Response({"error": error_rango, "codigo": "fecha_hija_fuera_de_rango"}, status=status.HTTP_400_BAD_REQUEST)

                cupo_final = None if sub.get('cupo_ilimitado') else sub.get('cupo_maximo', 30)

                pin_sub = None if tipo_sub == 'Curso' else sub.get('pin_asistencia')
                err_pin = validar_pin_obligatorio_para_publicacion(tipo_sub, estado_sub, pin_sub)
                if err_pin is not None:
                    transaction.set_rollback(True)
                    return err_pin
                
                contenido_sub, err_contenido = validar_contenido_curso_para_publicacion(
                    tipo_sub, estado_sub, sub.get('contenido_bloques', [])
                )
                if err_contenido is not None:
                    transaction.set_rollback(True)
                    return err_contenido

                act = Actividad.objects.create(
                    macro_evento=nuevo_evento,
                    titulo=sub['titulo'].strip(),
                    descripcion=sub.get('descripcion', '').strip(),
                    tipo=tipo_sub,
                    pin_asistencia=pin_sub,
                    estado=estado_sub,
                    # DEC-029: dificultad propia por actividad hija, sin herencia forzada del padre
                    dificultad=sub.get('dificultad', 'basico'),
                    cupo_maximo=cupo_final,
                    fecha_inicio=fecha_inicio_sub,
                    fecha_fin=geo['fecha_fin'],
                    lugar=geo['lugar'],
                    portada_url=sub.get('portada_url'),
                    latitud_actividad=geo['latitud_actividad'],
                    longitud_actividad=geo['longitud_actividad'],
                    radio_geocerca_m=geo['radio_geocerca_m'],
                    instructor=instructor_obj,
                    instructor_respaldo=respaldo_obj,
                    puntos_xp=sub.get('puntos_xp', 10),
                    contenido_bloques=contenido_sub,
                    creado_por=request.user,
                )
                sincronizar_responsables_actividad(act, resp_list, request.user)
                subeventos_creados.append(str(act.id))

        return Response({
            "mensaje": "Evento creado exitosamente.",
            "macro_evento_id": str(nuevo_evento.id),
            "subeventos_creados": subeventos_creados,
        }, status=status.HTTP_201_CREATED)

class SuperAdminMacroEventoDetailView(APIView):
    """
    Vista para que los Super Administradores puedan actualizar (PATCH) ademas de obtener (GET)
    o eliminar (DELETE) un Macro Evento específico.
    """
    permission_classes = [IsAuthenticated, EsSuperAdmin]

    # Obtengo los datos y hago doble verificación antes de editarlo
    def get(self, request, macro_evento_id):
        try:
            # Cargo el macroevento con las relaciones necesarias para serializar sus subeventos y calculo el total de inscritos.
            evento = MacroEvento.objects.prefetch_related(
                Prefetch(
                    'actividades',
                    queryset=Actividad.objects.select_related(
                        'macro_evento',
                        'instructor__usuario',
                        'instructor_respaldo__usuario',
                    )
                    .prefetch_related(
                        obtener_prefetch_expositores(),
                        obtener_prefetch_responsables(),
                    )
                    .annotate(
                        inscritos_actuales=Count(
                            'asistencias',
                            filter=~Q(asistencias__estado='cancelada'),
                            distinct=True,
                        )
                    )
                )
            ).annotate(
                total_inscritos=Count(
                    'inscritos',
                    filter=~Q(inscritos__estado='cancelada'),
                    distinct=True,
                )
            ).get(id=macro_evento_id)
        except MacroEvento.DoesNotExist:
            return Response({"error": "El Evento no existe."}, status=status.HTTP_404_NOT_FOUND)

        return Response(serializar_macro_evento(evento, incluir_pin=True), status=status.HTTP_200_OK)

    # Actualizo parcialmente los detalles de un Macro Evento existente.
    def patch(self, request, macro_evento_id):
        try:
            evento = MacroEvento.objects.get(id=macro_evento_id)
        except MacroEvento.DoesNotExist:
            return Response({"error": "El Evento no existe."}, status=status.HTTP_404_NOT_FOUND)

        if evento.estado in ['finalizado', 'cancelado', 'archivado']:
            return Response(
                {"error": "Este evento ya fue finalizado y se encuentra en modo consulta histórica."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Valido los datos entrantes, permitiendo campos opcionales al ser una petición parcial.
        serializer = SuperAdminMacroEventoSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        # Comparo las fechas recibidas con las existentes para validar también las actualizaciones parciales.
        nueva_inicio = safe_data.get('fecha_inicio', evento.fecha_inicio)
        nueva_fin = safe_data.get('fecha_fin', evento.fecha_fin)
        if nueva_inicio and nueva_fin and nueva_fin < nueva_inicio:
            return Response(
                {"error": "La fecha de finalización no puede ser anterior a la fecha de inicio."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if 'fecha_inicio' in safe_data or 'fecha_fin' in safe_data:
            hijas_fuera = []
            for act in evento.actividades.exclude(estado='cancelada'):
                if nueva_inicio and act.fecha_inicio and act.fecha_inicio < nueva_inicio:
                    hijas_fuera.append(act.titulo)
                elif nueva_fin and act.fecha_inicio and act.fecha_inicio > nueva_fin:
                    hijas_fuera.append(act.titulo)
                elif act.tipo != 'Curso' and nueva_inicio and act.fecha_fin and act.fecha_fin < nueva_inicio:
                    hijas_fuera.append(act.titulo)
                elif act.tipo != 'Curso' and nueva_fin and act.fecha_fin and act.fecha_fin > nueva_fin:
                    hijas_fuera.append(act.titulo)
            if hijas_fuera:
                return Response(
                    {
                        "error": "No se puede acortar el rango de fechas del Evento Padre porque existen actividades hijas fuera del nuevo intervalo.",
                        "codigo": "fechas_hijas_fuera_de_rango",
                        "actividades_fuera_de_rango": hijas_fuera,
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

        resumen_cierre = None
        ahora = timezone.now()

        # Aplico los cambios únicamente a los campos que fueron enviados en la petición
        with transaction.atomic():
            estado_anterior_ev = evento.estado
            evento = MacroEvento.objects.select_for_update().get(id=macro_evento_id)
            se_finaliza = safe_data.get('estado') == 'finalizado'

            if se_finaliza:
                hijas_afectadas = list(
                    evento.actividades.select_for_update().filter(
                        estado__in=['reclutando', 'publicada', 'en_curso']
                    )
                )
                ids_reclutando = [act.id for act in hijas_afectadas if act.estado == 'reclutando']
                ids_cursos_activos = [
                    act.id for act in hijas_afectadas
                    if act.estado in ('publicada', 'en_curso') and act.tipo == 'Curso'
                ]
                ids_presenciales_activos = [
                    act.id for act in hijas_afectadas
                    if act.estado in ('publicada', 'en_curso') and act.tipo != 'Curso'
                ]

                pendientes_por_act = {}
                if ids_reclutando:
                    for fila in (
                        SolicitudExpositor.objects.filter(
                            actividad_id__in=ids_reclutando,
                            estado='pendiente',
                        )
                        .values('actividad_id')
                        .annotate(total=Count('id'))
                    ):
                        pendientes_por_act[fila['actividad_id']] = fila['total']

                # Candado de confirmación explícita (DEC-039)
                if hijas_afectadas and not safe_data.get('confirmar_cierre_activas', False):
                    detalle_afectadas = []
                    con_fecha_fin_futura = 0
                    for act in hijas_afectadas:
                        es_futura = bool(act.fecha_fin and act.fecha_fin > ahora)
                        if es_futura:
                            con_fecha_fin_futura += 1
                        detalle_afectadas.append({
                            "actividad_id": str(act.id),
                            "titulo": act.titulo,
                            "tipo": tipo_para_frontend(act.tipo),
                            "estado_actual": estado_actividad_para_frontend(act.estado),
                            "accion_al_confirmar": "cancelado" if act.estado == 'reclutando' else "finalizado",
                            "fecha_fin": act.fecha_fin,
                            "fecha_fin_futura": es_futura,
                            "solicitudes_pendientes_a_rechazar": pendientes_por_act.get(act.id, 0),
                        })

                    return Response(
                        {
                            "error": "Este evento tiene actividades vigentes o en reclutamiento. Envía 'confirmar_cierre_activas: true' para confirmar el cierre selectivo.",
                            "codigo": "confirmacion_cierre_requerida",
                            "requiere_confirmacion": True,
                            "evento_fecha_fin_futura": bool(evento.fecha_fin and evento.fecha_fin > ahora),
                            "resumen_impacto": {
                                "total_afectadas": len(detalle_afectadas),
                                "reclutando_a_cancelar": len(ids_reclutando),
                                "cursos_a_finalizar": len(ids_cursos_activos),
                                "presenciales_a_finalizar": len(ids_presenciales_activos),
                                "con_fecha_fin_futura": con_fecha_fin_futura,
                                "solicitudes_pendientes_a_rechazar": sum(pendientes_por_act.values()),
                            },
                            "actividades_afectadas": detalle_afectadas,
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

            if 'titulo' in safe_data:
                evento.titulo = safe_data['titulo'].strip()
            if 'descripcion' in safe_data:
                evento.descripcion = safe_data['descripcion'].strip()
            if 'lugar' in safe_data:
                evento.lugar = (safe_data['lugar'] or '').strip() or None
            if 'portada_url' in safe_data:
                evento.portada_url = safe_data['portada_url']
            if 'estado' in safe_data:
                evento.estado = safe_data['estado']
            if 'dificultad' in safe_data:
                # Dificultad en Evento Padre es solo informativa (sin cascada a hijas)
                evento.dificultad = safe_data['dificultad']
            if 'fecha_inicio' in safe_data:
                evento.fecha_inicio = safe_data['fecha_inicio']
            if 'fecha_fin' in safe_data:
                evento.fecha_fin = safe_data['fecha_fin']

            evento.save()

            # Si el padre salió de 'reclutando' (y no a 'borrador'), caduca las invitaciones externas de sus hijas
            if estado_anterior_ev == 'reclutando' and evento.estado in ('publicado', 'finalizado', 'cancelado'):
                ids_hijas = list(evento.actividades.values_list('id', flat=True))
                caducar_invitaciones_activas_de_actividades(ids_hijas)

            if estado_anterior_ev != 'cancelado' and evento.estado == 'cancelado':
                revocar_folios_macro_evento(
                    evento.id,
                    f"Evento '{evento.titulo}' cancelado.",
                    ahora=ahora,
                )

            # Transiciones selectivas al finalizar Evento Padre (DEC-038)
            if se_finaliza:
                solicitudes_rechazadas = 0
                if ids_reclutando:
                    evento.actividades.filter(id__in=ids_reclutando).update(estado='cancelada')
                    revocar_folios_actividades(
                        ids_reclutando,
                        f"Actividad cancelada al finalizar el evento '{evento.titulo}'.",
                        ahora=ahora,
                    )
                    for act_recl in [a for a in hijas_afectadas if a.estado == 'reclutando']:
                        solicitudes_rechazadas += rechazar_solicitudes_pendientes_con_notificacion(
                            act_recl, request.user, ahora, "el Evento Padre fue finalizado"
                        )
                penalizaciones_cursos = 0
                if ids_cursos_activos:
                    # Cierra el curso, conserva los registros históricos y penaliza alumnos inconclusos (DEC-038 / DEC-046)
                    evento.actividades.filter(id__in=ids_cursos_activos).update(estado='finalizada')
                    cursos_finalizados = [a for a in hijas_afectadas if a.id in ids_cursos_activos]
                    res_pen_cursos = penalizar_cursos_hijos_inconclusos(
                        cursos_finalizados, evento, ahora=ahora
                    )
                    penalizaciones_cursos = res_pen_cursos["penalizaciones_aplicadas"]
                if ids_presenciales_activos:
                    # Cierra inscripciones sin tocar fecha_fin, preservando ventana de +24 h
                    evento.actividades.filter(id__in=ids_presenciales_activos).update(estado='finalizada')
                    promover_externos_a_invitado_integracion(
                        [a for a in hijas_afectadas if a.id in ids_presenciales_activos]
                    )

                resumen_cierre = {
                    "reclutando_canceladas": len(ids_reclutando),
                    "solicitudes_pendientes_rechazadas": solicitudes_rechazadas,
                    "cursos_finalizados": len(ids_cursos_activos),
                    "cursos_inconclusos_penalizados": penalizaciones_cursos,
                    "presenciales_finalizados": len(ids_presenciales_activos),
                }

        respuesta = {
            "mensaje": "Evento actualizado correctamente.",
            "macro_evento_id": str(evento.id),
            "estado": evento.estado,
            "portada_url": evento.portada_url,
        }
        if resumen_cierre is not None:
            respuesta["resumen_cierre"] = resumen_cierre

        return Response(respuesta, status=status.HTTP_200_OK)

    # Elimino de manera permanente un Macro Evento específico de la base de datos.
    def delete(self, request, macro_evento_id):
        # Cancelación lógica del Evento Padre (prohibido borrado físico de historial).
        try:
            evento = MacroEvento.objects.get(id=macro_evento_id)
        except MacroEvento.DoesNotExist:
            return Response({"error": "El Evento no existe."}, status=status.HTTP_404_NOT_FOUND)

        if evento.estado in ['finalizado', 'cancelado', 'archivado']:
            return Response(
                {"error": f"No se puede cancelar un evento en estado '{evento.estado}'."},
                status=status.HTTP_400_BAD_REQUEST
            )

        evento.estado = 'cancelado'
        evento.save(update_fields=['estado'])

        caducar_invitaciones_activas_de_actividades(
            list(evento.actividades.values_list('id', flat=True))
        )
        revocar_folios_macro_evento(
            evento.id,
            f"Evento '{evento.titulo}' cancelado.",
        )

        return Response(
            {
                "mensaje": f"El evento '{evento.titulo}' fue marcado como cancelado conservando su historial.",
                "macro_evento_id": str(evento.id),
                "estado": evento.estado,
            },
            status=status.HTTP_200_OK
        )

# CRUD de actividades (cursos, talleres, foros y subeventos)
class SuperAdminActividadesView(APIView):
    permission_classes = [IsAuthenticated, EsSuperAdmin]

    def get(self, request):
        macro_evento_id = (request.query_params.get('macro_evento_id') or '').strip()
        solo_individuales = (request.query_params.get('solo_individuales') or '').strip().lower() == 'true'

        # Precarga los expositores aprobados y calcula inscritos y solicitudes pendientes para cada actividad.
        actividades_qs = Actividad.objects.select_related(
            'macro_evento', 'instructor__usuario'
        ).prefetch_related(
            obtener_prefetch_expositores()
        ).annotate(
            inscritos_actuales=Count(
                'asistencias',
                filter=~Q(asistencias__estado='cancelada'),
                distinct=True,
            )
        ).order_by('-created_at')

        raw_tipo = (request.query_params.get('tipo') or '').strip().lower()
        if raw_tipo and raw_tipo != 'todos':
            filtro_tipo = normalizar_tipo_actividad(raw_tipo)
            if filtro_tipo not in TIPOS_ACTIVIDAD_VALIDOS_DB:
                return Response(
                    {"error": f"Tipo de actividad inválido: '{raw_tipo}'. Valores permitidos: curso, taller, foro."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            actividades_qs = actividades_qs.filter(tipo=filtro_tipo)

        raw_estado = (request.query_params.get('estado') or '').strip().lower()
        if raw_estado and raw_estado != 'todos':
            filtro_estado = normalizar_estado_actividad(raw_estado)
            if filtro_estado not in ESTADOS_ACTIVIDAD_VALIDOS_DB:
                return Response(
                    {"error": f"Estado de actividad inválido: '{raw_estado}'."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            actividades_qs = actividades_qs.filter(estado=filtro_estado)

        # Valido la dificultad solicitada y la aplico al queryset de actividades.
        raw_dificultad = (request.query_params.get('dificultad') or '').strip().lower()
        if raw_dificultad and raw_dificultad != 'todos':
            if raw_dificultad not in DIFICULTADES_VALIDAS:
                return Response(
                    {"error": f"Dificultad inválida: '{raw_dificultad}'. Valores permitidos: basico, intermedio, avanzado."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            actividades_qs = actividades_qs.filter(dificultad=raw_dificultad)

        if macro_evento_id:
            actividades_qs = actividades_qs.filter(macro_evento_id=macro_evento_id)
        elif solo_individuales:
            actividades_qs = actividades_qs.filter(macro_evento__titulo=CONTENEDOR_GENERAL_TITULO)

        return Response(
            # Esta vista administrativa incluye el PIN de asistencia en la respuesta.
            [serializar_actividad(act, incluir_pin=True) for act in actividades_qs],
            status=status.HTTP_200_OK
        )
    def post(self, request):
        serializer = SuperAdminActividadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        # Macro Evento padre (exclusivo para eventos existentes si viene macro_evento_id)
        macro_id = safe_data.get('macro_evento_id')
        if macro_id:
            try:
                macro_evento = MacroEvento.objects.get(id=macro_id)
            except MacroEvento.DoesNotExist:
                return Response({"error": "El Evento padre indicado no existe."}, status=status.HTTP_404_NOT_FOUND)
            # Evito agregar subeventos a macroeventos finalizados o archivados.
            if macro_evento.estado in ['finalizado', 'cancelado']:
                return Response(
                    {"error": "No se pueden agregar subeventos a un evento que ya está finalizado o cancelado."},
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            macro_evento = obtener_contenedor_por_defecto(request.user)

        # Encargado (exclusivamente Instructor)
        instructor_obj, respaldo_obj, resp_list, err = resolver_responsables_y_respaldo(safe_data)
        if err is not None:
            return err

        # Reglas de Cupo, Lugar y Fechas según tipo (Curso vs Taller/Foro)
        tipo_db = safe_data['tipo']
        cupo_final = None if safe_data.get('cupo_ilimitado') else safe_data.get('cupo_maximo')
        geo = aplicar_reglas_lugar_y_fechas(tipo_db, safe_data)

        error_rango = validar_fechas_hija_en_rango_padre(
            macro_evento, tipo_db, safe_data.get('fecha_inicio'), geo['fecha_fin']
        )
        if error_rango:
            return Response(
                {"error": error_rango, "codigo": "fecha_hija_fuera_de_rango"},
                status=status.HTTP_400_BAD_REQUEST
            )

        estado_inicial_act = safe_data.get('estado', 'borrador')
        pin_inicial_act = None if tipo_db == 'Curso' else safe_data.get('pin_asistencia')
        err_pin = validar_pin_obligatorio_para_publicacion(tipo_db, estado_inicial_act, pin_inicial_act)
        if err_pin is not None:
            return err_pin
        contenido_inicial_act, err_contenido = validar_contenido_curso_para_publicacion(
            tipo_db, estado_inicial_act, safe_data.get('contenido_bloques', [])
        )
        if err_contenido is not None:
            return err_contenido

        with transaction.atomic():
            nueva_act = Actividad.objects.create(
                macro_evento=macro_evento,
                titulo=safe_data['titulo'].strip(),
                descripcion=safe_data.get('descripcion', '').strip(),
                tipo=tipo_db,
                pin_asistencia=pin_inicial_act,
                estado=safe_data.get('estado', 'borrador'),
                # DEC-029: dificultad propia por actividad, sin herencia del padre
                dificultad=safe_data.get('dificultad', 'basico'),
                cupo_maximo=cupo_final,
                fecha_inicio=safe_data.get('fecha_inicio'),
                fecha_fin=geo['fecha_fin'],
                lugar=geo['lugar'],
                portada_url=safe_data.get('portada_url'),
                latitud_actividad=geo['latitud_actividad'],
                longitud_actividad=geo['longitud_actividad'],
                radio_geocerca_m=geo['radio_geocerca_m'],
                instructor=instructor_obj,
                instructor_respaldo=respaldo_obj,
                puntos_xp=safe_data.get('puntos_xp', 10),
                contenido_bloques=contenido_inicial_act,
                creado_por=request.user,
            )
            sincronizar_responsables_actividad(nueva_act, resp_list, request.user)

        return Response({
            "mensaje": f"Actividad '{nueva_act.titulo}' creada correctamente.",
            "actividad": serializar_actividad(nueva_act, incluir_pin=True),
        }, status=status.HTTP_201_CREATED)

class SuperAdminActividadDetailView(APIView):
    permission_classes = [IsAuthenticated, EsSuperAdmin]

    def get(self, request, actividad_id):
        try:
            actividad = Actividad.objects.select_related(
                'macro_evento', 'instructor__usuario'
            ).prefetch_related(
                obtener_prefetch_expositores()
            ).annotate(
                inscritos_actuales=Count(
                'asistencias',
                filter=~Q(asistencias__estado='cancelada'),
                distinct=True,
            )
            ).get(id=actividad_id)
            if cerrar_asistencia_actividad_si_vencio(actividad) is not None:
                actividad.refresh_from_db()
        except Actividad.DoesNotExist:
            return Response({"error": "La actividad especificada no existe."}, status=status.HTTP_404_NOT_FOUND)

        return Response(serializar_actividad(actividad, incluir_pin=True), status=status.HTTP_200_OK)

    def patch(self, request, actividad_id):
        try:
            actividad = Actividad.objects.select_related(
                'macro_evento', 'instructor__usuario', 'instructor_respaldo__usuario'
            ).prefetch_related(
                obtener_prefetch_expositores(),
                obtener_prefetch_responsables(),
            ).annotate(
                inscritos_actuales=Count(
                    'asistencias',
                    filter=~Q(asistencias__estado='cancelada'),
                    distinct=True,
                )
            ).get(id=actividad_id)
        except Actividad.DoesNotExist:
            return Response({"error": "La actividad especificada no existe."}, status=status.HTTP_404_NOT_FOUND)

        # Este bloque que evalúa cierre +24 h y protege cancelación tras cierre (409)
        raw_estado_sol = normalizar_estado_actividad(request.data.get('estado')) if isinstance(request.data, dict) and 'estado' in request.data else None
        if actividad.tipo in ('Taller', 'Foro'):
            if cerrar_asistencia_actividad_si_vencio(actividad) is not None:
                actividad.refresh_from_db()
        if raw_estado_sol == 'cancelada' and actividad.asistencia_cerrada_at is not None:
            return Response(
                {
                    "error": "Esta actividad ya cerró su ventana de +24 h y procesó XP; no puede cancelarse. Usa reversión compensatoria de XP si requieres un ajuste.",
                    "codigo": "actividad_ya_cerrada_con_xp",
                },
                status=status.HTTP_409_CONFLICT,
            )

        if actividad.estado in ['finalizada', 'cancelada']:
            return Response(
                {"error": "Esta actividad ya fue finalizada o cancelada y se encuentra en modo consulta histórica."},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = SuperAdminActividadSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        # Validar regla combinada si la actividad es o será un Curso
        tipo_final = safe_data.get('tipo', actividad.tipo)
        estado_anterior = actividad.estado
        estado_final = safe_data.get('estado', actividad.estado)
        if tipo_final == 'Curso' and estado_final == 'reclutando':
            return Response(
                {"error": "Los cursos no pueden tener estado 'reclutando'."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validación de cupo mínimo contra inscritos actuales
        if 'cupo_ilimitado' in safe_data and safe_data['cupo_ilimitado']:
            actividad.cupo_maximo = None
        elif 'cupo_maximo' in safe_data:
            nuevo_cupo = safe_data['cupo_maximo']
            if nuevo_cupo is not None and nuevo_cupo < actividad.inscritos_actuales:
                return Response({
                    "error": f"El cupo ({nuevo_cupo}) no puede ser menor a los inscritos actuales ({actividad.inscritos_actuales})."
                }, status=status.HTTP_400_BAD_REQUEST)
            actividad.cupo_maximo = nuevo_cupo

        instructor_obj, respaldo_obj, resp_list, err = resolver_responsables_y_respaldo(
            safe_data, actividad_actual=actividad
        )
        if err is not None:
            return err

        if 'titulo' in safe_data:
            actividad.titulo = safe_data['titulo'].strip()
        if 'descripcion' in safe_data:
            actividad.descripcion = safe_data['descripcion'].strip()
        if 'tipo' in safe_data:
            actividad.tipo = tipo_final
        if 'estado' in safe_data:
            actividad.estado = estado_final
        if 'dificultad' in safe_data:
            actividad.dificultad = safe_data['dificultad']
        if 'fecha_inicio' in safe_data:
            actividad.fecha_inicio = safe_data['fecha_inicio']
        if 'puntos_xp' in safe_data:
            actividad.puntos_xp = safe_data['puntos_xp']
        if 'pin_asistencia' in safe_data:
            actividad.pin_asistencia = safe_data['pin_asistencia']
        if 'contenido_bloques' in safe_data:
            actividad.contenido_bloques = safe_data['contenido_bloques']
        if 'portada_url' in safe_data:
            actividad.portada_url = safe_data['portada_url']

        # Reglas de lugar y fecha_fin (forzar "En línea" y sin fecha_fin si es Curso)
        if tipo_final == 'Curso':
            actividad.lugar = "En línea"
            actividad.pin_asistencia = None
            actividad.latitud_actividad = None
            actividad.longitud_actividad = None
            actividad.radio_geocerca_m = 50
            actividad.fecha_fin = None
        else:
            if 'fecha_fin' in safe_data:
                actividad.fecha_fin = safe_data['fecha_fin']
            if 'lugar' in safe_data:
                geo = aplicar_reglas_lugar_y_fechas(tipo_final, safe_data)
                actividad.lugar = geo['lugar']
                actividad.latitud_actividad = geo['latitud_actividad']
                actividad.longitud_actividad = geo['longitud_actividad']
                actividad.radio_geocerca_m = geo['radio_geocerca_m']

        # Valido el rango resultante después de aplicar los cambios parciales.
        if tipo_final != 'Curso' and actividad.fecha_inicio and actividad.fecha_fin:
            if actividad.fecha_fin < actividad.fecha_inicio:
                return Response(
                    {"error": "La fecha de finalización no puede ser anterior a la fecha de inicio."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        error_rango = validar_fechas_hija_en_rango_padre(
            actividad.macro_evento, tipo_final, actividad.fecha_inicio, actividad.fecha_fin
        )
        if error_rango:
            return Response(
                {"error": error_rango, "codigo": "fecha_hija_fuera_de_rango"},
                status=status.HTTP_400_BAD_REQUEST
            )

        err_pin = validar_pin_obligatorio_para_publicacion(
            tipo_final, estado_final, actividad.pin_asistencia
        )
        contenido_validado, err_contenido = validar_contenido_curso_para_publicacion(
            tipo_final, estado_final, actividad.contenido_bloques
        )
        if err_contenido is not None:
            return err_contenido
        actividad.contenido_bloques = contenido_validado
        if err_pin is not None:
            return err_pin

        actividad.instructor = instructor_obj
        actividad.instructor_respaldo = respaldo_obj

        auto_rechazadas = 0

        # Agrega la confirmación obligatoria al cancelar un Curso
        motivo_cancelacion = (safe_data.get('motivo_cancelacion') or '').strip()
        anular_por_error = bool(safe_data.get('anular_por_error_administrativo', False))
        if estado_anterior != 'cancelada' and estado_final == 'cancelada' and tipo_final == 'Curso':
            if not safe_data.get('confirmar_cancelacion_curso', False) or not motivo_cancelacion:
                return Response(
                    {
                        "error": "Cancelar un Curso requiere confirmación explícita ('confirmar_cancelacion_curso: true') y un 'motivo_cancelacion' obligatorio.",
                        "codigo": "confirmacion_cancelacion_curso_requerida",
                    },
                    status=status.HTTP_409_CONFLICT,
                )
        with transaction.atomic():
            actividad.save()
            sincronizar_responsables_actividad(actividad, resp_list, request.user)

            # DEC-017: al pasar de 'reclutando' a 'publicada', rechazar pendientes restantes con notificación
            if estado_anterior == 'reclutando' and actividad.estado == 'publicada':
                auto_rechazadas = rechazar_solicitudes_pendientes_con_notificacion(
                    actividad, request.user, timezone.now(), "la actividad pasó a estado Publicado"
                )
            if estado_anterior == 'reclutando' and actividad.estado in ('publicada', 'en_curso', 'finalizada', 'cancelada'):
                caducar_invitaciones_activas_de_actividades([actividad.id])

            if estado_anterior != 'finalizada' and actividad.estado == 'finalizada':
                promover_externos_a_invitado_integracion([actividad])
                
            resumen_cancelacion_curso = None
            if estado_anterior != 'cancelada' and actividad.estado == 'cancelada':
                if actividad.tipo == 'Curso':
                    resumen_cancelacion_curso = procesar_cancelacion_curso(
                        actividad,
                        motivo_cancelacion=motivo_cancelacion,
                        ejecutado_por=request.user,
                        anular_por_error_administrativo=anular_por_error,
                    )
                else:
                    revocar_folios_actividades(
                        [actividad.id],
                        motivo_cancelacion or f"Actividad '{actividad.titulo}' cancelada.",
                    )

        actividad = Actividad.objects.select_related(
            'macro_evento', 'instructor__usuario', 'instructor_respaldo__usuario'
        ).prefetch_related(
            obtener_prefetch_expositores(),
            obtener_prefetch_responsables(),
        ).get(id=actividad.id)

        respuesta = {
            "mensaje": "Actividad actualizada correctamente.",
            "actividad": serializar_actividad(actividad, incluir_pin=True),
        }
        if auto_rechazadas:
            respuesta["solicitudes_pendientes_auto_rechazadas"] = auto_rechazadas
        if resumen_cancelacion_curso is not None:
            respuesta["resumen_cancelacion_curso"] = resumen_cancelacion_curso

        return Response(respuesta, status=status.HTTP_200_OK)

    def delete(self, request, actividad_id):
        # Cancelación lógica de la Actividad (prohibido borrado físico de historial).
        try:
            actividad = Actividad.objects.get(id=actividad_id)
        except Actividad.DoesNotExist:
            return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

        if actividad.tipo in ('Taller', 'Foro'):
            if cerrar_asistencia_actividad_si_vencio(actividad) is not None:
                actividad.refresh_from_db()
            if actividad.asistencia_cerrada_at is not None:
                return Response(
                    {
                        "error": "Esta actividad ya cerró su ventana de +24 h y procesó XP; no puede cancelarse. Usa reversión compensatoria de XP si requieres un ajuste.",
                        "codigo": "actividad_ya_cerrada_con_xp",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        if actividad.estado in ['finalizada', 'cancelada']:
            return Response(
                {"error": f"No se puede cancelar una actividad en estado '{estado_actividad_para_frontend(actividad.estado)}'."},
                status=status.HTTP_400_BAD_REQUEST
            )

        payload_del = request.data if isinstance(request.data, dict) else {}
        motivo_cancelacion = str(payload_del.get('motivo_cancelacion') or '').strip()
        anular_por_error = bool(payload_del.get('anular_por_error_administrativo', False))
        if actividad.tipo == 'Curso':
            confirmado = bool(payload_del.get('confirmar_cancelacion_curso', False))
            if not confirmado or not motivo_cancelacion:
                return Response(
                    {
                        "error": "Cancelar un Curso requiere confirmación explícita ('confirmar_cancelacion_curso: true') y un 'motivo_cancelacion' obligatorio.",
                        "codigo": "confirmacion_cancelacion_curso_requerida",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        resumen_cancelacion_curso = None
        with transaction.atomic():
            actividad.estado = 'cancelada'
            actividad.save(update_fields=['estado'])
            caducar_invitaciones_activas_de_actividades([actividad.id])
            if actividad.tipo == 'Curso':
                resumen_cancelacion_curso = procesar_cancelacion_curso(
                    actividad,
                    motivo_cancelacion=motivo_cancelacion,
                    ejecutado_por=request.user,
                    anular_por_error_administrativo=anular_por_error,
                )
            else:
                revocar_folios_actividades(
                    [actividad.id],
                    motivo_cancelacion or f"Actividad '{actividad.titulo}' cancelada.",
                )

        respuesta = {
            "mensaje": f"La actividad '{actividad.titulo}' fue marcada como cancelada conservando su historial.",
            "actividad_id": str(actividad.id),
            "estado": estado_actividad_para_frontend(actividad.estado),
        }
        if resumen_cancelacion_curso is not None:
            respuesta["resumen_cancelacion_curso"] = resumen_cancelacion_curso

        return Response(respuesta, status=status.HTTP_200_OK)

# Catálogo público y visibilidad por rol / estado
class CatalogoMacroEventosView(APIView):
    permission_classes = [IsAuthenticated]
    """
    Vista API para consultar el catálogo de macroeventos, aplicando reglas
    de visibilidad según el rol del usuario y el estado de cada evento.
    """
    # Obtengo los macroeventos disponibles para el usuario autenticado.
    def get(self, request):
        """
        Permite filtrar los resultados por estado y realizar búsquedas por título
        o descripción. Devuelve los eventos con sus actividades visibles y el
        número de usuarios inscritos.
        """
        user = request.user
        filtro_estado = (request.query_params.get('estado') or '').strip().lower()
        busqueda = (request.query_params.get('q') or '').strip()

        subeventos_visibles = queryset_actividades_visibles(user)

        eventos = MacroEvento.objects.exclude(
            titulo=CONTENEDOR_GENERAL_TITULO
        ).prefetch_related(
            Prefetch('actividades', queryset=subeventos_visibles, to_attr='subeventos_visibles')
        ).annotate(
            total_inscritos=Count(
                'inscritos',
                filter=~Q(inscritos__estado='cancelada'),
                distinct=True,
            )
        ).order_by('-created_at')

        if not user.is_superuser:
            if (user.rol or '').capitalize() == 'Externo':
                estado_ext = user.externo.estado_integracion if hasattr(user, 'externo') else 'en_espera_asignacion'
                if estado_ext == 'en_espera_asignacion':
                    return Response([], status=status.HTTP_200_OK)
                if estado_ext == 'asignado':
                    eventos = eventos.filter(
                        Q(actividades__expositores_asignados__usuario=user)
                        | Q(actividades__responsables__usuario=user)
                    ).distinct()
            rol_usuario = (user.rol or '').capitalize()
            condicion_borrador = (
                Q(estado='borrador')
                if rol_usuario == 'Instructor'
                else Q(estado='borrador', actividades__expositores_asignados__usuario=user)
            )
            eventos = eventos.filter(
                Q(estado__in=['reclutando', 'publicado', 'finalizado', 'cancelado'])
                | condicion_borrador
                | Q(estado='borrador', actividades__responsables__usuario=user)
                | Q(estado='borrador', actividades__instructor__usuario=user)
                | Q(estado='borrador', actividades__instructor_respaldo__usuario=user)
            ).distinct()

        if filtro_estado and filtro_estado != 'todos':
            if filtro_estado not in ESTADOS_MACRO_EVENTO_VALIDOS:
                return Response(
                    {"error": f"Estado de evento inválido: '{filtro_estado}'."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            eventos = eventos.filter(estado=filtro_estado)
        if busqueda:
            eventos = eventos.filter(Q(titulo__icontains=busqueda) | Q(descripcion__icontains=busqueda))

        resumen_nivel = obtener_resumen_nivel_usuario(user)
        turno_usuario = obtener_turno_usuario(user)
        debe_filtrar_turno = bool(turno_usuario and turno_usuario != 'no_definido')

        resultado = []
        for ev in eventos:
            if debe_filtrar_turno:
                subeventos_turno = [
                    act for act in ev.subeventos_visibles
                    if actividad_es_visible_para_turno(act, user, turno_usuario=turno_usuario)
                    or es_responsable_de_actividad(user, act)
                ]
                # FR-029 / DEC-023: visible para alumno si cuenta con >= 1 actividad visible para su turno
                if not subeventos_turno:
                    continue
            else:
                subeventos_turno = ev.subeventos_visibles

            resultado.append(
                serializar_macro_evento(
                    ev,
                    subeventos_filtrados=subeventos_turno,
                    usuario=user,
                    resumen_nivel=resumen_nivel,
                )
            )

        return Response(resultado, status=status.HTTP_200_OK)

class DetalleMacroEventoPublicoView(APIView):
    """
    Vista API para consultar el detalle de un macroevento, aplicando
    restricciones de acceso según el rol del usuario y la visibilidad
    de sus actividades asociadas.
    """
    permission_classes = [IsAuthenticated]

    # Obtengo el detalle de un macroevento mediante su identificador.
    def get(self, request, macro_evento_id):
        """
        Filtra las actividades según los permisos del usuario, verifica la
        existencia del evento y restringe el acceso a eventos en borrador
        cuando el usuario no tiene actividades visibles asociadas.
        """
        user = request.user
        subeventos_visibles = queryset_actividades_visibles(user)

        try:
            evento = MacroEvento.objects.prefetch_related(
                Prefetch('actividades', queryset=subeventos_visibles, to_attr='subeventos_visibles')
            ).annotate(
                total_inscritos=Count(
                    'inscritos',
                    filter=~Q(inscritos__estado='cancelada'),
                    distinct=True,
                )
            ).get(id=macro_evento_id)
        except MacroEvento.DoesNotExist:
            return Response({"error": "El evento no existe."}, status=status.HTTP_404_NOT_FOUND)

        if not user.is_superuser and (user.rol or '').capitalize() == 'Externo':
            estado_ext = user.externo.estado_integracion if hasattr(user, 'externo') else 'en_espera_asignacion'
            if estado_ext == 'en_espera_asignacion' or (estado_ext == 'asignado' and not evento.subeventos_visibles):
                return Response(
                    {
                        "error": "Tu perfil externo aún no tiene acceso al catálogo completo.",
                        "codigo": "externo_sin_acceso_catalogo",
                    },
                    status=status.HTTP_403_FORBIDDEN
                )

        rol_usuario = (user.rol or '').capitalize()
        puede_ver_borrador = (
            user.is_superuser
            or rol_usuario == 'Instructor'
            or bool(evento.subeventos_visibles)
        )
        if evento.estado == 'borrador' and not puede_ver_borrador:
            return Response(
                {"error": "No tienes permiso para ver este evento en borrador."},
                status=status.HTTP_403_FORBIDDEN
            )

        turno_usuario = obtener_turno_usuario(user)
        if turno_usuario and turno_usuario != 'no_definido':
            subeventos_detalle = [
                act for act in evento.subeventos_visibles
                if actividad_es_visible_para_turno(act, user, turno_usuario=turno_usuario)
                or es_responsable_de_actividad(user, act)
            ]
        else:
            subeventos_detalle = evento.subeventos_visibles

        return Response(
            serializar_macro_evento(evento, subeventos_filtrados=subeventos_detalle, usuario=user),
            status=status.HTTP_200_OK
        ) 

class CatalogoActividadesView(APIView):
    """
    Vista API para consultar el catálogo de actividades disponibles,
    respetando las reglas de visibilidad y los permisos del usuario autenticado.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        Obtiene las actividades visibles para el usuario y permite aplicar
        filtros por tipo, estado, macroevento, asignación y texto de búsqueda.

        Devuelve las actividades encontradas junto con su información serializada.
        """
        user = request.user
        macro_evento_id = (request.query_params.get('macro_evento_id') or '').strip()
        solo_individuales = (request.query_params.get('solo_individuales') or '').strip().lower() == 'true'
        solo_mis_asignadas = (request.query_params.get('mis_asignadas') or '').strip().lower() == 'true'
        busqueda = (request.query_params.get('q') or '').strip()

        qs = queryset_actividades_visibles(user).order_by('-created_at')

        raw_tipo = (request.query_params.get('tipo') or '').strip().lower()
        if raw_tipo and raw_tipo != 'todos':
            filtro_tipo = normalizar_tipo_actividad(raw_tipo)
            if filtro_tipo not in TIPOS_ACTIVIDAD_VALIDOS_DB:
                return Response(
                    {"error": f"Tipo de actividad inválido: '{raw_tipo}'. Valores permitidos: curso, taller, foro."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            qs = qs.filter(tipo=filtro_tipo)

        raw_estado = (request.query_params.get('estado') or '').strip().lower()
        if raw_estado and raw_estado != 'todos':
            filtro_estado = normalizar_estado_actividad(raw_estado)
            if filtro_estado not in ESTADOS_ACTIVIDAD_VALIDOS_DB:
                return Response(
                    {"error": f"Estado de actividad inválido: '{raw_estado}'."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            qs = qs.filter(estado=filtro_estado)

        # Valido la dificultad solicitada antes de filtrar el catálogo.
        raw_dificultad = (request.query_params.get('dificultad') or '').strip().lower()
        if raw_dificultad and raw_dificultad != 'todos':
            if raw_dificultad not in DIFICULTADES_VALIDAS:
                return Response(
                    {"error": f"Dificultad inválida: '{raw_dificultad}'. Valores permitidos: basico, intermedio, avanzado."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            qs = qs.filter(dificultad=raw_dificultad)

        if macro_evento_id:
            qs = qs.filter(macro_evento_id=macro_evento_id)
        elif solo_individuales:
            qs = qs.filter(macro_evento__titulo=CONTENEDOR_GENERAL_TITULO)
        if solo_mis_asignadas:
            qs = qs.filter(
                Q(instructor__usuario=user)
                | Q(instructor_respaldo__usuario=user)
                | Q(responsables__usuario=user)
                | Q(expositores_asignados__usuario=user)
            ).distinct()
        if busqueda:
            qs = qs.filter(Q(titulo__icontains=busqueda) | Q(descripcion__icontains=busqueda))

        # Calculo el nivel una sola vez y reutilizo el resumen en cada actividad.
        resumen_nivel = obtener_resumen_nivel_usuario(user)
        turno_usuario = obtener_turno_usuario(user)
        debe_filtrar_turno = bool(turno_usuario and turno_usuario != 'no_definido')

        actividades_finales = list(qs)
        if debe_filtrar_turno:
            actividades_finales = [
                act for act in actividades_finales
                if actividad_es_visible_para_turno(act, user, turno_usuario=turno_usuario)
                or es_responsable_de_actividad(user, act)
            ]

        return Response(
            [serializar_actividad(act, usuario=user, resumen_nivel=resumen_nivel) for act in actividades_finales],
            status=status.HTTP_200_OK
        )
    
class DetalleActividadPublicaView(APIView):
    """
    Vista API para consultar el detalle de una actividad y la solicitud
    de expositor asociada al usuario autenticado, respetando las reglas
    de visibilidad y acceso.
    """
    permission_classes = [IsAuthenticated]

    """
    Obtengo y valido que el usuario tenga acceso a la actividad, recupera su información
    serializada y consulta la solicitud de expositor del usuario autenticado,
    si existe.
    """
    def get(self, request, actividad_id):
        user = request.user
        try:
            actividad = queryset_actividades_visibles(user).get(id=actividad_id)
            if cerrar_asistencia_actividad_si_vencio(actividad) is not None:
                actividad = queryset_actividades_visibles(user).get(id=actividad_id)
        except Actividad.DoesNotExist:
            return Response(
                {"error": "La actividad no existe o no tienes permiso para verla."},
                status=status.HTTP_404_NOT_FOUND
            )

        data = serializar_actividad(actividad, usuario=user)
        mi_sol = SolicitudExpositor.objects.filter(
            actividad=actividad, usuario=user
        ).select_related('actividad', 'usuario', 'revisado_por').first()
        data["mi_solicitud"] = serializar_solicitud(mi_sol) if mi_sol else None
        mi_asist = (
            AsistenciaActividad.objects.filter(actividad=actividad, usuario=user)
            .exclude(estado='cancelada')
            .first()
        )
        data["checkin_estado"] = construir_checkin_estado(mi_asist, actividad)

        return Response(data, status=status.HTTP_200_OK)

# Postulación de expositores (alumnos y externos)
class PostularExpositorView(APIView):
    """
    Vista API encargada de gestionar las postulaciones de usuarios como
    expositores en actividades, aplicando las restricciones de acceso
    y disponibilidad establecidas por el sistema.
    """
    permission_classes = [IsAuthenticated]
    """
    Registro una solicitud para participar como expositor en una actividad.

    Se valida el rol del usuario, la existencia y el tipo de actividad,
    su estado de reclutamiento y la disponibilidad de cupos. Finalmente,
    crea la solicitud con estado pendiente y devuelve sus datos serializados.
    """
    def post(self, request, actividad_id):
        rol_usuario = (request.user.rol or '').capitalize()
        if rol_usuario not in ['Alumno', 'Externo']:
            return Response(
                {"error": "Solo Alumnos y Externos pueden postularse como expositores."},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            actividad = Actividad.objects.select_related('macro_evento').get(id=actividad_id)
        except Actividad.DoesNotExist:
            return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

        if actividad.tipo not in ['Taller', 'Foro']:
            return Response(
                {"error": "Solo los Talleres y Foros aceptan solicitudes de expositor."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if actividad.estado != 'reclutando':
            return Response(
                {"error": "Esta actividad no está recibiendo solicitudes de expositor en este momento."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # DEC-040 / FR-037: reglas de publicación parcial cuando pertenece a un Evento Padre real
        es_subevento = bool(actividad.macro_evento and actividad.macro_evento.titulo != CONTENEDOR_GENERAL_TITULO)
        if es_subevento:
            if actividad.macro_evento.estado == 'publicado' and rol_usuario == 'Externo':
                return Response(
                    {
                        "error": "Durante la publicación parcial del evento solo los alumnos pueden postularse abiertamente; un externo debe ser agregado manualmente por un responsable o Super Admin.",
                        "codigo": "publicacion_parcial_solo_alumnos",
                    },
                    status=status.HTTP_403_FORBIDDEN
                )
            if actividad.macro_evento.estado not in ['reclutando', 'publicado']:
                return Response(
                    {"error": "El Evento Padre no está en una etapa que permita postulaciones de expositor."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # DEC-031: bloqueo explícito de re-postulación si ya fue rechazada o ya existe solicitud/asignación
        solicitud_previa = SolicitudExpositor.objects.filter(
            actividad=actividad, usuario=request.user
        ).first()
        if solicitud_previa:
            if solicitud_previa.estado == 'rechazada':
                return Response(
                    {
                        "error": "Tu solicitud anterior para esta actividad fue rechazada y no puedes volver a postularte. Si ocurrió por error, solicita asignación manual a un instructor responsable o Super Admin.",
                        "codigo": "repostulacion_bloqueada",
                    },
                    status=status.HTTP_403_FORBIDDEN
                )
            return Response(
                {"error": "Ya enviaste una solicitud de expositor para esta actividad."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if ActividadExpositor.objects.filter(actividad=actividad, usuario=request.user).exists():
            return Response(
                {"error": "Ya estás registrado como expositor en esta actividad."},
                status=status.HTTP_400_BAD_REQUEST
            )

        aprobadas = ActividadExpositor.objects.filter(actividad=actividad).count()
        if aprobadas >= LIMITE_EXPOSITORES:
            return Response(
                {"error": f"Esta actividad ya alcanzó el cupo máximo de {LIMITE_EXPOSITORES} expositores."},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = CrearSolicitudExpositorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        try:
            with transaction.atomic():
                nueva_solicitud = SolicitudExpositor.objects.create(
                    actividad=actividad,
                    usuario=request.user,
                    tema_propuesto=safe_data['tema_propuesto'],
                    objetivo_platica=safe_data['objetivo_platica'],
                    experiencia=safe_data['experiencia'],
                    estado='pendiente',
                    revisado_por=None,
                    revisado_at=None,
                )
        except IntegrityError:
            return Response(
                {"error": "Ya enviaste una solicitud de expositor para esta actividad."},
                status=status.HTTP_400_BAD_REQUEST
            )

        nueva_solicitud = SolicitudExpositor.objects.select_related(
            'actividad', 'usuario__alumno', 'usuario__externo', 'revisado_por'
        ).get(id=nueva_solicitud.id)

        return Response({
            "mensaje": "Tu solicitud de expositor fue enviada correctamente.",
            "solicitud": serializar_solicitud(nueva_solicitud),
        }, status=status.HTTP_201_CREATED)

class MisSolicitudesExpositorView(APIView):
    """
    Vista API para consultar las solicitudes de expositor realizadas
    por el usuario autenticado, permitiéndole dar seguimiento a su estado.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        Obtiene las solicitudes de expositor pertenecientes al usuario autenticado.

        Permite filtrar los resultados por estado (pendiente, aprobada o rechazada)
        y devuelve la información de cada solicitud en formato serializado,
        ordenada desde la más reciente.
        """
        filtro_estado = (request.query_params.get('estado') or '').strip().lower()
        qs = SolicitudExpositor.objects.filter(
            usuario=request.user
        ).select_related(
            'actividad', 'usuario__alumno', 'usuario__externo', 'revisado_por'
        ).order_by('-created_at')

        if filtro_estado in ['pendiente', 'aprobada', 'rechazada']:
            qs = qs.filter(estado=filtro_estado)

        return Response([serializar_solicitud(sol) for sol in qs], status=status.HTTP_200_OK)

# Panel de revisión y aprobación (tope de 10 cupos)
class GestionSolicitudesActividadView(APIView):
    """
    Vista API para gestionar las solicitudes de expositores de una actividad.

    Permite al Super Admin y al instructor encargado consultar las solicitudes,
    revisar sus estados y visualizar la disponibilidad de cupos.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, actividad_id):
        """
        Obtiene las solicitudes de expositores asociadas a una actividad.

        Valida los permisos del usuario, calcula los conteos por estado y los cupos
        disponibles, y permite filtrar las solicitudes por estado o realizar
        búsquedas por nombre, correo electrónico o tema propuesto.
        """
        try:
            actividad = Actividad.objects.select_related(
                'instructor__usuario', 'instructor_respaldo__usuario'
            ).prefetch_related(obtener_prefetch_responsables()).get(id=actividad_id)
        except Actividad.DoesNotExist:
            return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

        if not puede_gestionar_actividad(request.user, actividad):
            return Response(
                {"error": "Solo el Super Admin o un responsable autorizado pueden revisar estas solicitudes."},
                status=status.HTTP_403_FORBIDDEN
            )

        base_qs = SolicitudExpositor.objects.filter(actividad=actividad).select_related(
            'actividad', 'usuario__alumno', 'usuario__externo', 'revisado_por'
        )

        # Contadores para las pestañas Pendiente / Aprobada / Rechazada y barra de cupos
        conteos = base_qs.values('estado').annotate(total=Count('id'))
        mapa_conteos = {'pendiente': 0, 'aprobada': 0, 'rechazada': 0}
        for fila in conteos:
            mapa_conteos[fila['estado']] = fila['total']

        filtro_estado = (request.query_params.get('estado') or '').strip().lower()
        busqueda = (request.query_params.get('q') or '').strip()

        filtradas = base_qs
        if filtro_estado in ['pendiente', 'aprobada', 'rechazada']:
            filtradas = filtradas.filter(estado=filtro_estado)
        if busqueda:
            filtradas = filtradas.filter(
                Q(usuario__nombre_completo__icontains=busqueda) |
                Q(usuario__email__icontains=busqueda) |
                Q(tema_propuesto__icontains=busqueda)
            )

        filtradas = filtradas.order_by('-created_at')
        aprobadas_reales = ActividadExpositor.objects.filter(actividad=actividad).count()

        return Response({
            "actividad_id": str(actividad.id),
            "actividad_titulo": actividad.titulo,
            "actividad_tipo": tipo_para_frontend(actividad.tipo),
            "actividad_estado": estado_actividad_para_frontend(actividad.estado),
            "cupo_expositores_max": LIMITE_EXPOSITORES,
            "expositores_aprobados": aprobadas_reales,
            "cupos_disponibles": max(LIMITE_EXPOSITORES - aprobadas_reales, 0),
            "contadores": mapa_conteos,
            "solicitudes": [serializar_solicitud(sol) for sol in filtradas],
        }, status=status.HTTP_200_OK)

class RevisarSolicitudExpositorView(APIView):
    """
    Vista API para aprobar o rechazar solicitudes de expositores.

    Gestiona la revisión de solicitudes mediante transacciones atómicas,
    controlando el límite máximo de expositores y el rechazo automático
    de las solicitudes pendientes cuando se completa el cupo.
    """
    permission_classes = [IsAuthenticated]

    # Procesa la aprobación o el rechazo de una solicitud de expositor.
    def patch(self, request, solicitud_id):
        """
        Valida la acción solicitada, los permisos del usuario y el estado de
        la actividad y de la solicitud. Utiliza bloqueos transaccionales para
        evitar aprobaciones concurrentes que superen el límite de cupos.

        Al completar el cupo máximo, rechaza automáticamente las solicitudes
        pendientes restantes y actualiza el estado de la actividad.
        """
        serializer = RevisarSolicitudExpositorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        accion = serializer.validated_data['accion']

        with transaction.atomic():
            try:
                solicitud = SolicitudExpositor.objects.select_for_update().select_related(
                    'actividad__macro_evento',
                    'actividad__instructor__usuario',
                    'actividad__instructor_respaldo__usuario',
                    'usuario__alumno',
                    'usuario__externo',
                ).get(id=solicitud_id)
            except SolicitudExpositor.DoesNotExist:
                return Response({"error": "La solicitud especificada no existe."}, status=status.HTTP_404_NOT_FOUND)

           # Bloquea la actividad para evitar aprobaciones concurrentes que superen el límite de expositores. # Bloqueo la fila de la actividad para evitar condiciones de carrera al aprobar el cupo #10
            actividad = Actividad.objects.select_for_update().select_related(
                'macro_evento', 'instructor__usuario', 'instructor_respaldo__usuario'
            ).get(id=solicitud.actividad_id)

            if not puede_gestionar_actividad(request.user, actividad):
                return Response(
                    {"error": "No tienes permiso para revisar solicitudes de esta actividad."},
                    status=status.HTTP_403_FORBIDDEN
                )

            if actividad.estado in ['finalizada', 'cancelada']:
                return Response(
                    {"error": "No se pueden revisar solicitudes de una actividad finalizada o cancelada."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if solicitud.estado != 'pendiente':
                return Response(
                    {"error": f"Esta solicitud ya fue {solicitud.estado} previamente."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            ahora = timezone.now()
            auto_rechazadas = 0

            if accion == 'rechazar':
                solicitud.estado = 'rechazada'
                solicitud.revisado_por = request.user
                solicitud.revisado_at = ahora
                solicitud.save(update_fields=['estado', 'revisado_por', 'revisado_at'])
                crear_notificacion_idempotente(
                    usuario=solicitud.usuario,
                    tipo='solicitud_rechazada',
                    titulo=f"Solicitud de expositor rechazada: {actividad.titulo}",
                    mensaje=f"Tu solicitud para exponer en '{actividad.titulo}' fue rechazada.",
                    clave_idempotencia=f"sol-exp:{solicitud.id}:rechazada",
                    actividad=actividad,
                    macro_evento=actividad.macro_evento,
                )
                aprobadas_actuales = ActividadExpositor.objects.filter(actividad=actividad).count()
                mensaje = f"Solicitud de {solicitud.usuario.nombre_completo} rechazada."
            else:
                # Al completar el cupo máximo, rechaza las solicitudes pendientes y finaliza el proceso de reclutamiento.
                aprobadas_previas = ActividadExpositor.objects.filter(actividad=actividad).count()
                if aprobadas_previas >= LIMITE_EXPOSITORES:
                    return Response(
                        {"error": f"Ya se alcanzó el límite máximo de {LIMITE_EXPOSITORES} expositores aprobados."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if ActividadExpositor.objects.filter(actividad=actividad, usuario=solicitud.usuario).exists():
                    return Response(
                        {"error": "Este usuario ya está registrado como expositor en la actividad."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                solicitud.estado = 'aprobada'
                solicitud.revisado_por = request.user
                solicitud.revisado_at = ahora
                solicitud.save(update_fields=['estado', 'revisado_por', 'revisado_at'])

                ActividadExpositor.objects.create(
                    actividad=actividad,
                    usuario=solicitud.usuario,
                    origen='solicitud',
                    solicitud=solicitud,
                    asignado_por=request.user,
                )
                crear_notificacion_idempotente(
                    usuario=solicitud.usuario,
                    tipo='solicitud_aprobada',
                    titulo=f"¡Solicitud aprobada!: {actividad.titulo}",
                    mensaje=f"Has sido aprobado como expositor en '{actividad.titulo}'.",
                    clave_idempotencia=f"sol-exp:{solicitud.id}:aprobada",
                    actividad=actividad,
                    macro_evento=actividad.macro_evento,
                )

                aprobadas_actuales = aprobadas_previas + 1
                mensaje = f"Solicitud aprobada. {solicitud.usuario.nombre_completo} ya es expositor de la actividad."

                # DEC-017 y DEC-018: al cupo #10 auto-rechazar pendientes SIN cambiar la actividad a borrador ni a publicado
                if aprobadas_actuales >= LIMITE_EXPOSITORES:
                    auto_rechazadas = rechazar_solicitudes_pendientes_con_notificacion(
                        actividad, request.user, ahora, f"cupo completo ({LIMITE_EXPOSITORES}/{LIMITE_EXPOSITORES})"
                    )
                    mensaje += f" Cupo completo ({LIMITE_EXPOSITORES}/{LIMITE_EXPOSITORES}): se rechazaron automáticamente {auto_rechazadas} solicitudes restantes."

        solicitud.refresh_from_db()
        return Response({
            "mensaje": mensaje,
            "actividad_estado": estado_actividad_para_frontend(actividad.estado),
            "cupo_expositores_max": LIMITE_EXPOSITORES,
            "expositores_aprobados": aprobadas_actuales,
            "cupos_disponibles": max(LIMITE_EXPOSITORES - aprobadas_actuales, 0),
            "auto_rechazadas": auto_rechazadas,
            "solicitud": serializar_solicitud(solicitud),
        }, status=status.HTTP_200_OK)

class AsignarExpositorManualView(APIView):
    """
    DEC-031 / DEC-040: Permite a Super Admin o a un responsable autorizado agregar
    manualmente a un Alumno o Externo como expositor (corrección de error humano o
    incorporación de último momento en publicación parcial), respetando el tope de 10.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, actividad_id):
        serializer = AsignarExpositorManualSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usuario_id = serializer.validated_data['usuario_id']

        with transaction.atomic():
            try:
                actividad = Actividad.objects.select_for_update().select_related(
                    'macro_evento', 'instructor__usuario', 'instructor_respaldo__usuario'
                ).get(id=actividad_id)
            except Actividad.DoesNotExist:
                return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

            if not puede_gestionar_actividad(request.user, actividad):
                return Response(
                    {"error": "Solo el Super Admin o un responsable de esta actividad pueden asignar expositores manualmente."},
                    status=status.HTTP_403_FORBIDDEN
                )

            if actividad.tipo not in ['Taller', 'Foro']:
                return Response(
                    {"error": "Solo los Talleres y Foros admiten expositores."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if actividad.estado in ['finalizada', 'cancelada']:
                return Response(
                    {"error": "No se pueden asignar expositores en una actividad finalizada o cancelada."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            try:
                objetivo = Usuario.objects.select_related('alumno', 'externo').get(
                    id=usuario_id, is_active=True
                )
            except Usuario.DoesNotExist:
                return Response(
                    {"error": "El usuario especificado no existe o está inactivo."},
                    status=status.HTTP_404_NOT_FOUND
                )

            rol_objetivo = (objetivo.rol or '').capitalize()
            if rol_objetivo not in ['Alumno', 'Externo']:
                return Response(
                    {"error": "Solo se puede asignar como expositor a usuarios con rol Alumno o Externo."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if ActividadExpositor.objects.filter(actividad=actividad, usuario=objetivo).exists():
                return Response(
                    {"error": "Este usuario ya está asignado como expositor en esta actividad."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            aprobadas_previas = ActividadExpositor.objects.filter(actividad=actividad).count()
            if aprobadas_previas >= LIMITE_EXPOSITORES:
                return Response(
                    {"error": f"Esta actividad ya alcanzó el límite máximo de {LIMITE_EXPOSITORES} expositores."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # origen='manual' exige solicitud=None por constraint actividad_expositores_origen_ck
            registro = ActividadExpositor.objects.create(
                actividad=actividad,
                usuario=objetivo,
                origen='manual',
                solicitud=None,
                asignado_por=request.user,
            )

            # Si el externo estaba en espera, pasa a 'asignado'
            if rol_objetivo == 'Externo' and hasattr(objetivo, 'externo'):
                if objetivo.externo.estado_integracion == 'en_espera_asignacion':
                    objetivo.externo.estado_integracion = 'asignado'
                    objetivo.externo.save(update_fields=['estado_integracion'])

            crear_notificacion_idempotente(
                usuario=objetivo,
                tipo='solicitud_aprobada',
                titulo=f"Asignación como expositor: {actividad.titulo}",
                mensaje=f"{request.user.nombre_completo} te asignó manualmente como expositor en '{actividad.titulo}'.",
                clave_idempotencia=f"exp-manual:{actividad.id}:{objetivo.id}",
                actividad=actividad,
                macro_evento=actividad.macro_evento,
            )

            aprobadas_actuales = aprobadas_previas + 1
            auto_rechazadas = 0
            if aprobadas_actuales >= LIMITE_EXPOSITORES:
                auto_rechazadas = rechazar_solicitudes_pendientes_con_notificacion(
                    actividad, request.user, timezone.now(), f"cupo completo ({LIMITE_EXPOSITORES}/{LIMITE_EXPOSITORES})"
                )

        return Response({
            "mensaje": f"{objetivo.nombre_completo} fue asignado manualmente como expositor.",
            "expositor_registro_id": registro.id,
            "actividad_id": str(actividad.id),
            "actividad_estado": estado_actividad_para_frontend(actividad.estado),
            "usuario_id": objetivo.id,
            "origen": registro.origen,
            "asignado_por": request.user.nombre_completo,
            "expositores_aprobados": aprobadas_actuales,
            "cupos_disponibles": max(LIMITE_EXPOSITORES - aprobadas_actuales, 0),
            "auto_rechazadas": auto_rechazadas,
        }, status=status.HTTP_201_CREATED)

class BuscarCandidatosExpositorView(APIView):
    """
    FR-036 / BE-05: Buscador de alumnos y externos activos para que Super Admin o un
    responsable autorizado invite o asigne manualmente a una actividad.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, actividad_id):
        try:
            actividad = Actividad.objects.select_related(
                'instructor__usuario', 'instructor_respaldo__usuario'
            ).prefetch_related(obtener_prefetch_responsables()).get(id=actividad_id)
        except Actividad.DoesNotExist:
            return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

        if not puede_gestionar_actividad(request.user, actividad):
            return Response(
                {"error": "No tienes permiso para buscar candidatos para esta actividad."},
                status=status.HTTP_403_FORBIDDEN,
            )

        busqueda = (request.query_params.get('q') or '').strip()
        filtro_rol = (request.query_params.get('rol') or 'todos').strip().lower()
        raw_limit = (request.query_params.get('limit') or '').strip()
        
        if raw_limit:
            try:
                limite = int(raw_limit)
                if limite < 1:
                    raise ValueError
            except ValueError:
                return Response(
                    {"error": "El parámetro 'limit' debe ser un número entero mayor o igual a 1."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            limite = min(limite, 100)
        else:
            limite = 30

        qs = Usuario.objects.filter(
            is_active=True,
            rol__in=['Alumno', 'Externo'],
        ).select_related('alumno', 'externo').order_by('nombre_completo', 'id')

        if filtro_rol == 'alumno':
            qs = qs.filter(rol='Alumno')
        elif filtro_rol == 'externo':
            qs = qs.filter(rol='Externo')
        elif filtro_rol != 'todos':
            return Response(
                {"error": "Filtro de rol inválido. Usa: todos, alumno o externo."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if busqueda:
            qs = qs.filter(
                Q(nombre_completo__icontains=busqueda)
                | Q(email__icontains=busqueda)
                | Q(alumno__numero_control__icontains=busqueda)
                | Q(externo__numero_control__icontains=busqueda)
            )

        expositores_ids = set(
            ActividadExpositor.objects.filter(actividad=actividad).values_list('usuario_id', flat=True)
        )

        candidatos = []
        for u in qs[:limite]:
            item = {
                "usuario_id": u.id,
                "nombre_completo": u.nombre_completo,
                "email": u.email,
                "rol": u.rol,
                "numero_control": obtener_numero_control_usuario(u) or "Sin ID",
                "ya_es_expositor": u.id in expositores_ids,
            }
            if u.rol == 'Externo' and hasattr(u, 'externo'):
                item["estado_integracion"] = u.externo.estado_integracion
                item["organizacion"] = u.externo.organizacion
            candidatos.append(item)

        return Response(candidatos, status=status.HTTP_200_OK)


class ActividadInvitacionesView(APIView):
    """Genera y lista enlaces de invitación de un solo uso para Talleres y Foros en reclutando."""
    permission_classes = [IsAuthenticated]

    def get(self, request, actividad_id):
        try:
            actividad = Actividad.objects.select_related(
                'macro_evento', 'instructor__usuario', 'instructor_respaldo__usuario'
            ).prefetch_related(obtener_prefetch_responsables()).get(id=actividad_id)
        except Actividad.DoesNotExist:
            return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

        if not puede_gestionar_actividad(request.user, actividad):
            return Response(
                {"error": "No tienes permiso para ver las invitaciones de esta actividad."},
                status=status.HTTP_403_FORBIDDEN,
            )

        invitaciones = InvitacionExpositor.objects.filter(actividad=actividad).select_related(
            'actividad__macro_evento'
        ).order_by('-created_at')

        return Response([_serializar_invitacion(inv, incluir_actividad=False) for inv in invitaciones], status=status.HTTP_200_OK)

    def post(self, request, actividad_id):
        serializer = CrearInvitacionExpositorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        with transaction.atomic():
            try:
                actividad = Actividad.objects.select_for_update().select_related(
                    'macro_evento'
                ).get(id=actividad_id)
            except Actividad.DoesNotExist:
                return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

            if not puede_gestionar_actividad(request.user, actividad):
                return Response(
                    {"error": "Solo Super Admin o un responsable autorizado puede emitir invitaciones."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if actividad.tipo not in ['Taller', 'Foro']:
                return Response(
                    {"error": "Las invitaciones de expositor solo aplican a Talleres y Foros.", "codigo": "curso_no_admite_invitacion"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            es_subevento = bool(actividad.macro_evento and actividad.macro_evento.titulo != CONTENEDOR_GENERAL_TITULO)
            if actividad.estado == 'borrador' or (es_subevento and actividad.macro_evento.estado == 'borrador'):
                return Response(
                    {"error": "No se pueden emitir enlaces mientras el evento o la actividad estén en borrador.", "codigo": "actividad_en_borrador"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if actividad.estado != 'reclutando' or (es_subevento and actividad.macro_evento.estado != 'reclutando'):
                return Response(
                    {"error": "Solo se pueden emitir invitaciones cuando la actividad (y su Evento Padre) están en estado Reclutando.", "codigo": "reclutamiento_cerrado"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if ActividadExpositor.objects.filter(actividad=actividad).count() >= LIMITE_EXPOSITORES:
                return Response(
                    {"error": f"Esta actividad ya alcanzó el cupo máximo de {LIMITE_EXPOSITORES} expositores.", "codigo": "cupo_expositores_lleno"},
                    status=status.HTTP_409_CONFLICT,
                )

            usuario_invitado = None
            if safe_data.get('usuario_invitado_id'):
                try:
                    usuario_invitado = Usuario.objects.get(
                        id=safe_data['usuario_invitado_id'], is_active=True
                    )
                except Usuario.DoesNotExist:
                    return Response({"error": "El usuario invitado no existe o está inactivo."}, status=status.HTTP_404_NOT_FOUND)

                if (usuario_invitado.rol or '').capitalize() != 'Externo':
                    return Response(
                        {"error": "Las invitaciones por enlace de un solo uso están reservadas para usuarios con rol Externo."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if ActividadExpositor.objects.filter(actividad=actividad, usuario=usuario_invitado).exists():
                    return Response(
                        {"error": "Este externo ya está asignado como expositor en la actividad."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            raw_token, token_hash = generar_token_invitacion()
            expires_at = calcular_expiracion_invitacion(safe_data.get('horas_vigencia', 168))

            invitacion = InvitacionExpositor.objects.create(
                actividad=actividad,
                token_hash=token_hash,
                estado='pendiente',
                usuario_invitado=usuario_invitado,
                expires_at=expires_at,
                creado_por=request.user,
            )

            # Respaldo interno en notificaciones (sin almacenar el token plano en PostgreSQL)
            if usuario_invitado is not None:
                crear_notificacion_idempotente(
                    usuario=usuario_invitado,
                    tipo='invitacion_expositor',
                    titulo=f"Invitación como expositor: {actividad.titulo}",
                    mensaje=f"{request.user.nombre_completo} te invitó a participar como expositor en '{actividad.titulo}'. Ingresa a tus invitaciones para completar tu registro.",
                    clave_idempotencia=f"inv-exp:{invitacion.id}:usuario:{usuario_invitado.id}",
                    actividad=actividad,
                    macro_evento=actividad.macro_evento,
                )

        return Response(
            {
                "mensaje": "Enlace de invitación generado correctamente. Guárdalo o compártelo ahora; por seguridad no volverá a mostrarse.",
                "token": raw_token,
                "ruta_relativa": f"/#/invitacion-expositor/{raw_token}",
                "invitacion": _serializar_invitacion(invitacion),
            },
            status=status.HTTP_201_CREATED,
        )


class RevocarInvitacionExpositorView(APIView):
    """Revoca manualmente una invitación activa antes de su consumo."""
    permission_classes = [IsAuthenticated]

    def patch(self, request, invitacion_id):
        serializer = RevocarInvitacionExpositorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        motivo = serializer.validated_data.get('motivo_revocacion') or 'Revocada administrativamente'

        with transaction.atomic():
            invitacion = InvitacionExpositor.objects.select_for_update().filter(id=invitacion_id).first()
            if not invitacion:
                return Response({"error": "La invitación no existe."}, status=status.HTTP_404_NOT_FOUND)

            actividad = Actividad.objects.select_related(
                'instructor__usuario', 'instructor_respaldo__usuario'
            ).get(id=invitacion.actividad_id)

            if not puede_gestionar_actividad(request.user, actividad):
                return Response({"error": "No tienes permiso para revocar esta invitación."}, status=status.HTTP_403_FORBIDDEN)

            if invitacion.estado not in ('pendiente', 'reclamada'):
                return Response(
                    {"error": f"No se puede revocar una invitación en estado '{invitacion.estado}'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            invitacion.estado = 'revocada'
            invitacion.revocado_at = timezone.now()
            invitacion.revocado_por = request.user
            invitacion.motivo_revocacion = motivo
            invitacion.save(update_fields=['estado', 'revocado_at', 'revocado_por', 'motivo_revocacion'])

        return Response(
            {"mensaje": "Invitación revocada correctamente.", "invitacion": _serializar_invitacion(invitacion, incluir_actividad=False)},
            status=status.HTTP_200_OK,
        )


class InvitacionExpositorTokenView(APIView):
    """
    DEC-036 / DEC-040: Consulta y reclama (en el primer acceso válido) un enlace de un solo uso.
    Tolera recargas del mismo Externo y bloquea terceros sin consumir si está en Borrador.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, token):
        limpio = (token or '').strip()
        if not limpio or len(limpio) > 200:
            return Response({"error": "Enlace de invitación inválido.", "codigo": "enlace_invalido"}, status=status.HTTP_404_NOT_FOUND)

        token_hash = hashear_token_invitacion(limpio)
        with transaction.atomic():
            invitacion = InvitacionExpositor.objects.select_for_update().filter(token_hash=token_hash).first()
            if not invitacion or not verificar_hash_token(limpio, invitacion.token_hash):
                return Response({"error": "Enlace de invitación inválido.", "codigo": "enlace_invalido"}, status=status.HTTP_404_NOT_FOUND)

            actividad = Actividad.objects.select_for_update().select_related('macro_evento').get(id=invitacion.actividad_id)
            err = _validar_y_reclamar_invitacion(invitacion, actividad, request.user, permitir_consumida_propia=True)
            if err is not None:
                return err

        return Response(
            {
                "valida": True,
                "ya_consumida": invitacion.estado == 'consumida',
                "reclamada_por_mi": invitacion.usuario_reclamante_id == request.user.id,
                "invitacion": _serializar_invitacion(invitacion),
            },
            status=status.HTTP_200_OK,
        )


class AceptarInvitacionPorTokenView(APIView):
    """DEC-032: Recibe el formulario del Externo con token válido y auto-aprueba su alta."""
    permission_classes = [IsAuthenticated]

    def post(self, request, token):
        limpio = (token or '').strip()
        if not limpio or len(limpio) > 200:
            return Response({"error": "Enlace de invitación inválido.", "codigo": "enlace_invalido"}, status=status.HTTP_404_NOT_FOUND)

        serializer = CrearSolicitudExpositorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        token_hash = hashear_token_invitacion(limpio)
        with transaction.atomic():
            invitacion = InvitacionExpositor.objects.select_for_update().filter(token_hash=token_hash).first()
            if not invitacion or not verificar_hash_token(limpio, invitacion.token_hash):
                return Response({"error": "Enlace de invitación inválido.", "codigo": "enlace_invalido"}, status=status.HTTP_404_NOT_FOUND)

            actividad = Actividad.objects.select_for_update().select_related('macro_evento').get(id=invitacion.actividad_id)
            err = _validar_y_reclamar_invitacion(invitacion, actividad, request.user, permitir_consumida_propia=False)
            if err is not None:
                return err

            return _ejecutar_auto_aprobacion_invitacion(invitacion, actividad, request.user, safe_data)


class MisInvitacionesExpositorView(APIView):
    """Respaldo interno para que un Externo consulte sus invitaciones vinculadas desde notificaciones."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if (request.user.rol or '').capitalize() != 'Externo':
            return Response(
                {"error": "Esta consulta es exclusiva para usuarios con rol Externo."},
                status=status.HTTP_403_FORBIDDEN,
            )

        qs = InvitacionExpositor.objects.filter(
            Q(usuario_invitado=request.user) | Q(usuario_reclamante=request.user)
        ).select_related('actividad__macro_evento').order_by('-created_at')

        return Response([_serializar_invitacion(inv) for inv in qs], status=status.HTTP_200_OK)


class AceptarInvitacionPorIdView(APIView):
    """Permite al Externo titular completar su registro desde su notificación interna sin exponer token plano."""
    permission_classes = [IsAuthenticated]

    def post(self, request, invitacion_id):
        serializer = CrearSolicitudExpositorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        with transaction.atomic():
            invitacion = InvitacionExpositor.objects.select_for_update().filter(id=invitacion_id).first()
            if not invitacion:
                return Response({"error": "Invitación no encontrada."}, status=status.HTTP_404_NOT_FOUND)

            # Protección anti-IDOR: solo el invitado o reclamante puede operar por UUID
            if invitacion.usuario_invitado_id != request.user.id and invitacion.usuario_reclamante_id != request.user.id:
                return Response(
                    {"error": "Esta invitación pertenece a otro usuario.", "codigo": "enlace_un_solo_uso"},
                    status=status.HTTP_403_FORBIDDEN,
                )

            actividad = Actividad.objects.select_for_update().select_related('macro_evento').get(id=invitacion.actividad_id)
            err = _validar_y_reclamar_invitacion(invitacion, actividad, request.user, permitir_consumida_propia=False)
            if err is not None:
                return err

            return _ejecutar_auto_aprobacion_invitacion(invitacion, actividad, request.user, safe_data)

class MisFoliosView(APIView):
    """BE-07: Lista únicamente los folios del usuario autenticado con su estado derivado en vivo."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        folios = list(
            Folio.objects.filter(usuario=request.user)
            .select_related('actividad__macro_evento', 'macro_evento')
            .order_by('-emitido_at')
        )
        if not folios:
            return Response([], status=status.HTTP_200_OK)

        act_ids = [f.actividad_id for f in folios if f.actividad_id]
        ev_ids = [f.macro_evento_id for f in folios if f.macro_evento_id]

        asistencias_map = {
            a.actividad_id: a
            for a in AsistenciaActividad.objects.filter(
                usuario=request.user,
                actividad_id__in=act_ids,
            )
        } if act_ids else {}

        inscripciones_map = {
            i.macro_evento_id: i
            for i in InscripcionMacro.objects.filter(
                usuario=request.user,
                macro_evento_id__in=ev_ids,
            )
        } if ev_ids else {}

        ahora = timezone.now()
        resultado = [
            serializar_folio(
                f,
                incluir_miembro=False,
                asistencia=asistencias_map.get(f.actividad_id),
                inscripcion_macro=inscripciones_map.get(f.macro_evento_id),
                ahora=ahora,
            )
            for f in folios
        ]
        return Response(resultado, status=status.HTTP_200_OK)


class VerificarFolioView(APIView):
    """FR-133 / FR-136 / BE-07: Verificador oficial restringido a Super Admin e Instructor."""
    permission_classes = [IsAuthenticated, EsInstructorOSuperAdmin]

    def get(self, request, codigo):
        codigo_normalizado = (codigo or '').strip().upper()
        if not codigo_normalizado:
            return Response(
                {"error": "Debes proporcionar un código de folio válido.", "codigo": "folio_no_encontrado"},
                status=status.HTTP_404_NOT_FOUND,
            )

        folio = (
            Folio.objects.filter(codigo=codigo_normalizado)
            .select_related(
                'usuario__alumno',
                'usuario__instructor',
                'usuario__externo',
                'actividad__macro_evento',
                'macro_evento',
            )
            .first()
        )
        if folio is None:
            return Response(
                {"error": f"No se encontró ningún folio con el código '{codigo_normalizado}'.", "codigo": "folio_no_encontrado"},
                status=status.HTTP_404_NOT_FOUND,
            )
        if folio.actividad_id:
            if cerrar_asistencia_actividad_si_vencio(folio.actividad) is not None:
                folio.actividad.refresh_from_db()
        return Response(
            serializar_folio(folio, incluir_miembro=True),
            status=status.HTTP_200_OK,
        )

class InscribirMacroEventoView(APIView):
    """BE-06: Inscripción directa a un Evento Padre Publicado y emisión de folio UNIX-EV."""
    permission_classes = [IsAuthenticated]

    def post(self, request, macro_evento_id):
        user = request.user
        if not _externo_tiene_acceso_catalogo(user):
            return Response(
                {
                    "error": "Tu perfil externo aún no tiene acceso al catálogo general para inscribirse a eventos.",
                    "codigo": "externo_sin_acceso_catalogo",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        ahora = timezone.now()
        with transaction.atomic():
            evento = MacroEvento.objects.select_for_update().filter(id=macro_evento_id).first()
            if evento is None:
                return Response({"error": "El evento no existe."}, status=status.HTTP_404_NOT_FOUND)

            if evento.titulo == CONTENEDOR_GENERAL_TITULO:
                return Response(
                    {"error": "No es posible inscribirse al contenedor de actividades independientes."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            inscripcion_prev = InscripcionMacro.objects.select_for_update().filter(
                usuario=user, macro_evento=evento
            ).first()
            if inscripcion_prev is not None and inscripcion_prev.estado != 'cancelada':
                return Response(
                    {
                        "error": "Ya estás inscrito en este evento.",
                        "codigo": "ya_inscrito_evento",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            puede_inscribirse, motivo_bloqueo = evaluar_elegibilidad_macro_evento(
                evento, user, ya_inscrito=False
            )
            if not puede_inscribirse:
                return Response(
                    {"error": motivo_bloqueo, "codigo": "evento_no_disponible_inscripcion"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            estado_inicial = (
                'participando'
                if evento.fecha_inicio and ahora >= evento.fecha_inicio
                else 'reservada'
            )

            if inscripcion_prev is not None:
                inscripcion_prev.estado = estado_inicial
                inscripcion_prev.inscrito_at = ahora
                inscripcion_prev.save(update_fields=['estado', 'inscrito_at'])
                inscripcion = inscripcion_prev
            else:
                inscripcion = InscripcionMacro.objects.create(
                    usuario=user,
                    macro_evento=evento,
                    estado=estado_inicial,
                )

            folio, _ = obtener_o_crear_folio_evento(user, evento, emitido_por=user)

        return Response(
            {
                "mensaje": f"Te inscribiste correctamente al evento '{evento.titulo}'.",
                "inscripcion_id": str(inscripcion.id),
                "macro_evento_id": str(evento.id),
                "estado": inscripcion.estado,
                "inscrito_at": inscripcion.inscrito_at,
                "folio": serializar_folio(folio, inscripcion_macro=inscripcion, ahora=ahora),
            },
            status=status.HTTP_201_CREATED,
        )


class OpcionesListaActividadView(APIView):
    """BE-06 / DEC-042: Indica qué regla de selector de listas aplica antes de reservar."""
    permission_classes = [IsAuthenticated]

    def get(self, request, actividad_id):
        user = request.user
        if not _externo_tiene_acceso_catalogo(user):
            return Response(
                {
                    "error": "Tu perfil externo aún no tiene acceso al catálogo general.",
                    "codigo": "externo_sin_acceso_catalogo",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        actividad = (
            Actividad.objects.select_related('macro_evento', 'instructor__usuario', 'instructor_respaldo__usuario')
            .filter(id=actividad_id)
            .first()
        )
        if actividad is None:
            return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

        return Response(evaluar_opciones_lista_actividad(actividad, user), status=status.HTTP_200_OK)


class InscribirActividadView(APIView):
    """
    BE-06: Inscripción atómica a Curso, Taller o Foro con:
    - Lock de concurrencia en cupo (`select_for_update`),
    - Auto-inscripción al Evento Padre Publicado (`DEC-042`),
    - Fotografía histórica académica sin modificar `accounts_vinculoalumno`,
    - Re-reserva sin DELETE reutilizando la misma fila y el mismo folio estable.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, actividad_id):
        user = request.user
        if not _externo_tiene_acceso_catalogo(user):
            return Response(
                {
                    "error": "Tu perfil externo aún no tiene acceso al catálogo general para inscribirse.",
                    "codigo": "externo_sin_acceso_catalogo",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = InscribirActividadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        act_ref = Actividad.objects.only('id', 'macro_evento_id').filter(id=actividad_id).first()
        if act_ref is None:
            return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

        ahora = timezone.now()
        with transaction.atomic():
            # Orden fijo de locks (MacroEvento -> Actividad) para evitar deadlocks y outer joins en FOR UPDATE
            macro_evento = MacroEvento.objects.select_for_update().get(id=act_ref.macro_evento_id)
            actividad = Actividad.objects.select_for_update().get(id=actividad_id)
            actividad.macro_evento = macro_evento

            es_subevento = macro_evento.titulo != CONTENEDOR_GENERAL_TITULO
            if es_subevento:
                if macro_evento.estado != 'publicado':
                    return Response(
                        {
                            "error": "El Evento Padre debe estar publicado para inscribirse a sus actividades.",
                            "codigo": "evento_padre_no_publicado",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if macro_evento.fecha_fin and ahora > macro_evento.fecha_fin:
                    return Response(
                        {
                            "error": "La fecha límite del Evento Padre ya venció.",
                            "codigo": "evento_padre_vencido",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            if actividad.asistencia_cerrada_at is not None:
                return Response(
                    {
                        "error": "La lista de esta actividad ya fue cerrada y no admite inscripciones.",
                        "codigo": "actividad_cerrada",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            asistencia_prev = AsistenciaActividad.objects.select_for_update().filter(
                usuario=user, actividad=actividad
            ).first()
            if asistencia_prev is not None and asistencia_prev.estado != 'cancelada':
                return Response(
                    {
                        "error": "Ya estás inscrito en esta actividad.",
                        "codigo": "ya_inscrito_actividad",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            if actividad.estado == 'en_curso':
                return Response(
                    {
                        "error": "Esta actividad ya se encuentra en curso y no admite nuevas inscripciones.",
                        "codigo": "actividad_en_curso",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if not actividad_es_visible_para_turno(actividad, user) and not es_responsable_de_actividad(user, actividad):
                return Response(
                    {
                        "error": "Esta actividad no corresponde a tu turno configurado.",
                        "codigo": "fuera_de_turno_alumno",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            inscritos_actuales = AsistenciaActividad.objects.filter(
                actividad=actividad
            ).exclude(estado='cancelada').count()

            puede_inscribirse, motivo_bloqueo, bloqueado_por_dificultad = evaluar_elegibilidad_actividad_detallada(
                actividad,
                user,
                inscritos_actuales=inscritos_actuales,
                ya_inscrito=False,
            )
            if not puede_inscribirse:
                if bloqueado_por_dificultad:
                    return Response(
                        {"error": motivo_bloqueo, "codigo": "bloqueado_por_dificultad"},
                        status=status.HTTP_403_FORBIDDEN,
                    )
                if actividad.cupo_maximo is not None and inscritos_actuales >= actividad.cupo_maximo:
                    return Response(
                        {"error": motivo_bloqueo, "codigo": "cupo_lleno"},
                        status=status.HTTP_409_CONFLICT,
                    )
                return Response(
                    {"error": motivo_bloqueo, "codigo": "inscripcion_no_permitida"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Fotografía histórica académica (sin tocar accounts_vinculoalumno)
            horario_academico = obtener_vinculo_academico_activo(user)
            snap_academico = extraer_snapshot_academico(horario_academico)

            # Resolución de lista operativa según las 3 reglas de DEC-042
            opciones_info = evaluar_opciones_lista_actividad(actividad, user)
            modo_lista = opciones_info["modo"]

            if modo_lista == "automatico_mi_clase":
                snap_lista = extraer_snapshot_lista(horario_academico, por_cuenta_propia=False)
            elif modo_lista == "lista_general_directa":
                snap_lista = extraer_snapshot_lista(None, por_cuenta_propia=True)
            else:
                # Regla 2: exigir horario válido de un responsable de esta actividad o por_cuenta_propia=True
                horario_id_sol = safe_data.get('horario_lista_id')
                por_cuenta = bool(safe_data.get('por_cuenta_propia'))
                if horario_id_sol is None and not por_cuenta:
                    return Response(
                        {
                            "error": "Debes elegir un horario de un instructor responsable o marcar 'por_cuenta_propia: true'.",
                            "codigo": "seleccion_lista_requerida",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if por_cuenta:
                    snap_lista = extraer_snapshot_lista(None, por_cuenta_propia=True)
                else:
                    instructores_resp_ids = obtener_instructores_responsables_actividad(actividad)
                    hc_elegido = (
                        HorarioClase.objects.select_related('instructor__usuario')
                        .filter(id=horario_id_sol, instructor_id__in=instructores_resp_ids)
                        .first()
                    )
                    if hc_elegido is None:
                        return Response(
                            {
                                "error": "El horario seleccionado no pertenece a ningún instructor responsable de esta actividad.",
                                "codigo": "horario_no_pertenece_a_actividad",
                            },
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                    snap_lista = extraer_snapshot_lista(hc_elegido, por_cuenta_propia=False)

            # Auto-inscripción al Evento Padre si la actividad es hija de un evento real (DEC-042)
            auto_inscrito_padre = False
            folio_evento_data = None
            if es_subevento:
                insc_padre = InscripcionMacro.objects.select_for_update().filter(
                    usuario=user, macro_evento=macro_evento
                ).first()
                estado_padre_ini = (
                    'participando'
                    if macro_evento.fecha_inicio and ahora >= macro_evento.fecha_inicio
                    else 'reservada'
                )
                if insc_padre is None:
                    insc_padre = InscripcionMacro.objects.create(
                        usuario=user,
                        macro_evento=macro_evento,
                        estado=estado_padre_ini,
                    )
                    auto_inscrito_padre = True
                elif insc_padre.estado == 'cancelada':
                    insc_padre.estado = estado_padre_ini
                    insc_padre.inscrito_at = ahora
                    insc_padre.save(update_fields=['estado', 'inscrito_at'])
                    auto_inscrito_padre = True

                folio_ev, _ = obtener_o_crear_folio_evento(user, macro_evento, emitido_por=user)
                folio_evento_data = serializar_folio(folio_ev, inscripcion_macro=insc_padre, ahora=ahora)

            # Alta o reactivación (re-reserva sin DELETE)
            estado_act_ini = 'cursando' if actividad.tipo == 'Curso' else 'por_asistir'
            if asistencia_prev is not None:
                asistencia_prev.estado = estado_act_ini
                asistencia_prev.cancelada_at = None
                asistencia_prev.metodo = 'inscripcion'
                for campo, valor in {**snap_academico, **snap_lista}.items():
                    setattr(asistencia_prev, campo, valor)
                asistencia_prev.save()
                asistencia = asistencia_prev
                re_reservada = True
            else:
                asistencia = AsistenciaActividad.objects.create(
                    usuario=user,
                    actividad=actividad,
                    metodo='inscripcion',
                    estado=estado_act_ini,
                    **snap_academico,
                    **snap_lista,
                )
                re_reservada = False

            folio_act, _ = obtener_o_crear_folio_actividad(user, actividad, emitido_por=user)

        return Response(
            {
                "mensaje": f"Te inscribiste correctamente a '{actividad.titulo}'.",
                "asistencia_id": str(asistencia.id),
                "actividad_id": str(actividad.id),
                "estado": asistencia.estado,
                "re_reservada": re_reservada,
                "modo_lista": modo_lista,
                "por_cuenta_propia": asistencia.por_cuenta_propia,
                "lista_asignada": serializar_lista_asignada(asistencia),
                "auto_inscrito_evento_padre": auto_inscrito_padre,
                "folio": serializar_folio(folio_act, asistencia=asistencia, ahora=ahora),
                "folio_evento_padre": folio_evento_data,
            },
            status=status.HTTP_201_CREATED,
        )

class CambiarListaInscripcionView(APIView):
    """
    DEC-045: Acción «Cambiar horario / lista» antes de fecha_inicio en Talleres y Foros.
    Actualiza únicamente la lista operativa sin soltar cupo, sin cambiar folio y sin tocar Mis clases.
    """
    permission_classes = [IsAuthenticated]

    def patch(self, request, actividad_id):
        serializer = CambiarListaInscripcionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        ahora = timezone.now()
        with transaction.atomic():
            actividad = Actividad.objects.select_related('macro_evento').filter(id=actividad_id).first()
            if actividad is None:
                return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

            if actividad.tipo == 'Curso':
                return Response(
                    {
                        "error": "Los cursos asíncronos no manejan cambio de horario o lista presencial.",
                        "codigo": "curso_sin_lista_presencial",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            asistencia = AsistenciaActividad.objects.select_for_update().filter(
                usuario=request.user, actividad=actividad
            ).first()
            if asistencia is None or asistencia.estado == 'cancelada':
                return Response(
                    {
                        "error": "No tienes una inscripción activa en esta actividad.",
                        "codigo": "inscripcion_no_encontrada",
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Candado temporal estricto con reloj de servidor (America/Cancun)
            if (
                asistencia.estado != 'por_asistir'
                or actividad.estado != 'publicada'
                or actividad.asistencia_cerrada_at is not None
                or (actividad.fecha_inicio is not None and ahora >= actividad.fecha_inicio)
            ):
                return Response(
                    {
                        "error": "No puedes cambiar de horario o lista una vez iniciada la actividad.",
                        "codigo": "cambio_lista_bloqueado_tras_inicio",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            if safe_data.get('por_cuenta_propia'):
                snap_lista = extraer_snapshot_lista(None, por_cuenta_propia=True)
            else:
                instructores_resp_ids = obtener_instructores_responsables_actividad(actividad)
                hc_elegido = (
                    HorarioClase.objects.select_related('instructor__usuario')
                    .filter(id=safe_data['horario_lista_id'], instructor_id__in=instructores_resp_ids)
                    .first()
                )
                if hc_elegido is None:
                    return Response(
                        {
                            "error": "El horario seleccionado no pertenece a ningún instructor responsable de esta actividad.",
                            "codigo": "horario_no_pertenece_a_actividad",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                snap_lista = extraer_snapshot_lista(hc_elegido, por_cuenta_propia=False)

            for campo, valor in snap_lista.items():
                setattr(asistencia, campo, valor)
            asistencia.save(update_fields=list(snap_lista.keys()))

            folio = Folio.objects.filter(usuario=request.user, actividad=actividad).first()

        return Response(
            {
                "mensaje": "Tu horario/lista fue actualizado sin perder tu lugar ni cambiar tu folio.",
                "asistencia_id": str(asistencia.id),
                "actividad_id": str(actividad.id),
                "por_cuenta_propia": asistencia.por_cuenta_propia,
                "lista_asignada": serializar_lista_asignada(asistencia),
                "folio_codigo": folio.codigo if folio else None,
            },
            status=status.HTTP_200_OK,
        )


class CancelarInscripcionActividadView(APIView):
    """
    BE-06 / FR-063 / FR-109: Cancela reservación en Taller o Foro antes de fecha_inicio.
    Sin DELETE, sin penalización, sin revocar folio y conservando la inscripción al Evento Padre.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, actividad_id):
        ahora = timezone.now()
        with transaction.atomic():
            actividad = Actividad.objects.select_related('macro_evento').filter(id=actividad_id).first()
            if actividad is None:
                return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

            if actividad.tipo == 'Curso':
                return Response(
                    {
                        "error": "Los cursos no pueden ser cancelados por el alumno una vez iniciados.",
                        "codigo": "curso_no_cancelable_por_alumno",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            asistencia = AsistenciaActividad.objects.select_for_update().filter(
                usuario=request.user, actividad=actividad
            ).first()
            if asistencia is None or asistencia.estado == 'cancelada':
                return Response(
                    {
                        "error": "No tienes una reservación activa en esta actividad.",
                        "codigo": "inscripcion_no_encontrada",
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )

            if (
                asistencia.estado != 'por_asistir'
                or actividad.asistencia_cerrada_at is not None
                or (actividad.fecha_inicio is not None and ahora >= actividad.fecha_inicio)
            ):
                return Response(
                    {
                        "error": "Ya no es posible cancelar tu reservación porque la actividad ya comenzó.",
                        "codigo": "cancelacion_bloqueada_tras_inicio",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            asistencia.estado = 'cancelada'
            asistencia.cancelada_at = ahora
            asistencia.save(update_fields=['estado', 'cancelada_at'])

            es_subevento = bool(
                actividad.macro_evento and actividad.macro_evento.titulo != CONTENEDOR_GENERAL_TITULO
            )
            conserva_evento_padre = (
                es_subevento
                and InscripcionMacro.objects.filter(
                    usuario=request.user,
                    macro_evento=actividad.macro_evento,
                ).exclude(estado='cancelada').exists()
            )

        return Response(
            {
                "mensaje": f"Tu reservación en '{actividad.titulo}' fue cancelada sin penalización.",
                "asistencia_id": str(asistencia.id),
                "actividad_id": str(actividad.id),
                "estado": asistencia.estado,
                "cancelada_at": asistencia.cancelada_at,
                "inscripcion_evento_padre_activa": conserva_evento_padre,
            },
            status=status.HTTP_200_OK,
        )


class MisInscripcionesView(APIView):
    """BE-06: Lista las inscripciones del usuario autenticado (eventos padre y actividades) con banderas UI."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        incluir_canceladas = (request.query_params.get('incluir_canceladas') or '').strip().lower() == 'true'
        ahora = timezone.now()

        generar_recordatorios_pendientes_de_usuario(user, ahora=ahora)
        eventos_qs = InscripcionMacro.objects.filter(usuario=user).select_related('macro_evento').order_by('-inscrito_at')
        actividades_qs = (
            AsistenciaActividad.objects.filter(usuario=user)
            .select_related('actividad__macro_evento', 'horario_lista', 'instructor_lista')
            .order_by('-created_at')
        )
        if not incluir_canceladas:
            eventos_qs = eventos_qs.exclude(estado='cancelada')
            actividades_qs = actividades_qs.exclude(estado='cancelada')

        eventos_list = list(eventos_qs)
        actividades_list = list(actividades_qs)

        folios_usuario = list(
            Folio.objects.filter(usuario=user).select_related('actividad__macro_evento', 'macro_evento')
        )
        folios_por_evento = {f.macro_evento_id: f for f in folios_usuario if f.macro_evento_id}
        folios_por_actividad = {f.actividad_id: f for f in folios_usuario if f.actividad_id}

        eventos_data = []
        for insc in eventos_list:
            ev = insc.macro_evento
            estado_derivado = derivar_estado_inscripcion_macro(insc, ev, ahora=ahora)
            folio_ev = folios_por_evento.get(ev.id)
            eventos_data.append({
                "inscripcion_id": str(insc.id),
                "macro_evento_id": str(ev.id),
                "titulo": ev.titulo,
                "lugar": ev.lugar,
                "portada_url": ev.portada_url,
                "estado_evento": ev.estado,
                "estado_inscripcion": estado_derivado,
                "fecha_inicio": ev.fecha_inicio,
                "fecha_fin": ev.fecha_fin,
                "inscrito_at": insc.inscrito_at,
                "folio": (
                    serializar_folio(folio_ev, inscripcion_macro=insc, ahora=ahora)
                    if folio_ev
                    else None
                ),
            })

        actividades_data = []
        for asist in actividades_list:
            act = asist.actividad
            es_subevento = bool(act.macro_evento and act.macro_evento.titulo != CONTENEDOR_GENERAL_TITULO)
            folio_act = folios_por_actividad.get(act.id)
            banderas = calcular_banderas_inscripcion_actividad(asist, act, ahora=ahora)
            actividades_data.append({
                "asistencia_id": str(asist.id),
                "actividad_id": str(act.id),
                "macro_evento_id": str(act.macro_evento_id) if es_subevento else None,
                "macro_evento_titulo": act.macro_evento.titulo if es_subevento else None,
                "titulo": act.titulo,
                "tipo": tipo_para_frontend(act.tipo),
                "estado_actividad": estado_actividad_para_frontend(act.estado),
                "estado_inscripcion": asist.estado,
                "portada_url": act.portada_url,
                "lugar": act.lugar,
                "fecha_inicio": act.fecha_inicio,
                "fecha_fin": act.fecha_fin,
                "puntos_xp": act.puntos_xp,
                "por_cuenta_propia": asist.por_cuenta_propia,
                "lista_asignada": serializar_lista_asignada(asist),
                "cancelada_at": asist.cancelada_at,
                "folio": (
                    serializar_folio(folio_act, asistencia=asist, ahora=ahora)
                    if folio_act
                    else None
                ),
                "checkin_estado": construir_checkin_estado(asist, act, ahora=ahora),
                **banderas,
            })

        return Response(
            {
                "eventos": eventos_data,
                "actividades": actividades_data,
            },
            status=status.HTTP_200_OK,
        )

class CheckinPinView(APIView):
    """
    BE-08 Paso 1: Valida PIN de 6 dígitos en ventana de 15 min (America/Cancun),
    con ScopedRateThrottle ('checkin_pin') y máximo 3 intentos persistentes separados del GPS.
    """
    permission_classes = [IsAuthenticated]
    throttle_scope = 'checkin_pin'

    def post(self, request, actividad_id):
        serializer = CheckinPinSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pin_recibido = serializer.validated_data['pin']

        ahora = timezone.now()
        with transaction.atomic():
            actividad = Actividad.objects.select_related('macro_evento').filter(id=actividad_id).first()
            if actividad is None:
                return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

            if actividad.tipo == 'Curso':
                return Response(
                    {
                        "error": "Los cursos asíncronos no utilizan check-in presencial con PIN.",
                        "codigo": "curso_sin_checkin_presencial",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            asistencia = AsistenciaActividad.objects.select_for_update().filter(
                usuario=request.user, actividad=actividad
            ).first()
            if asistencia is None or asistencia.estado == 'cancelada':
                return Response(
                    {
                        "error": "No tienes una inscripción activa en esta actividad.",
                        "codigo": "inscripcion_no_encontrada",
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )

            if asistencia.estado == 'asistido':
                return Response(
                    {
                        "mensaje": "Tu asistencia ya fue confirmada previamente.",
                        "pin_validado": True,
                        "pin_ya_validado": True,
                        "asistencia_confirmada": True,
                        "intentos_pin": asistencia.intentos_pin,
                        "intentos_pin_restantes": max(MAX_INTENTOS_PIN - asistencia.intentos_pin, 0),
                        "intentos_gps": asistencia.intentos_gps,
                        "intentos_gps_restantes": max(MAX_INTENTOS_GPS - asistencia.intentos_gps, 0),
                    },
                    status=status.HTTP_200_OK,
                )

            if asistencia.estado != 'por_asistir':
                return Response(
                    {
                        "error": f"No puedes hacer check-in con estado '{asistencia.estado}'.",
                        "codigo": "checkin_no_disponible",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            ventana_ok, cod_ventana, msg_ventana = evaluar_ventana_checkin(actividad, ahora=ahora)
            if not ventana_ok:
                return Response(
                    {"error": msg_ventana, "codigo": cod_ventana},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if asistencia.pin_validado_at is not None:
                return Response(
                    {
                        "mensaje": "Tu PIN ya fue validado. Continúa con la validación de ubicación GPS.",
                        "pin_validado": True,
                        "pin_ya_validado": True,
                        "pin_validado_at": asistencia.pin_validado_at,
                        "intentos_pin": asistencia.intentos_pin,
                        "intentos_pin_restantes": max(MAX_INTENTOS_PIN - asistencia.intentos_pin, 0),
                        "intentos_gps": asistencia.intentos_gps,
                        "intentos_gps_restantes": max(MAX_INTENTOS_GPS - asistencia.intentos_gps, 0),
                        "siguiente_paso": "validar_gps",
                    },
                    status=status.HTTP_200_OK,
                )

            if asistencia.intentos_pin >= MAX_INTENTOS_PIN:
                return Response(
                    {
                        "error": "Agotaste los 3 intentos de PIN. Tu asistencia queda sujeta a revisión manual dentro de las 24 horas posteriores al evento.",
                        "codigo": "intentos_pin_agotados",
                        "intentos_pin": asistencia.intentos_pin,
                        "intentos_pin_restantes": 0,
                        "bloqueado_por_intentos": True,
                        "pasa_a_revision_manual": True,
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            pin_esperado = (actividad.pin_asistencia or '').strip()
            if not pin_esperado or not hmac.compare_digest(pin_recibido, pin_esperado):
                asistencia.intentos_pin = min(asistencia.intentos_pin + 1, MAX_INTENTOS_PIN)
                asistencia.save(update_fields=['intentos_pin'])
                restantes = max(MAX_INTENTOS_PIN - asistencia.intentos_pin, 0)
                bloqueado = asistencia.intentos_pin >= MAX_INTENTOS_PIN
                return Response(
                    {
                        "error": (
                            "PIN incorrecto. Agotaste tus 3 intentos; solicita revisión manual dentro de +24 h."
                            if bloqueado
                            else f"PIN incorrecto. Te quedan {restantes} intento(s)."
                        ),
                        "codigo": "pin_incorrecto",
                        "intentos_pin": asistencia.intentos_pin,
                        "intentos_pin_restantes": restantes,
                        "bloqueado_por_intentos": bloqueado,
                        "pasa_a_revision_manual": bloqueado,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            asistencia.pin_validado_at = ahora
            asistencia.save(update_fields=['pin_validado_at'])

        return Response(
            {
                "mensaje": "PIN validado correctamente. Procede a verificar tu ubicación GPS.",
                "pin_validado": True,
                "pin_ya_validado": False,
                "pin_validado_at": asistencia.pin_validado_at,
                "intentos_pin": asistencia.intentos_pin,
                "intentos_pin_restantes": max(MAX_INTENTOS_PIN - asistencia.intentos_pin, 0),
                "intentos_gps": asistencia.intentos_gps,
                "intentos_gps_restantes": max(MAX_INTENTOS_GPS - asistencia.intentos_gps, 0),
                "siguiente_paso": "validar_gps",
            },
            status=status.HTTP_200_OK,
        )

class CheckinGpsView(APIView):
    """
    BE-08 Paso 2: Valida geocerca Haversine con hasta 3 intentos GPS (1 automático + 2 manuales).
    DEC-042: Si faltan coordenadas o son nulas/inválidas, responde 400 SIN descontar intento GPS.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, actividad_id):
        # Validación previa de coordenadas: jamás incrementa intentos_gps si el payload es inválido
        serializer = CheckinGpsSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error": "No se recibieron coordenadas GPS válidas (latitud y longitud). No se descontó ningún intento.",
                    "codigo": "coordenadas_requeridas",
                    "detalles": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        lat_alumno = serializer.validated_data['latitud']
        lon_alumno = serializer.validated_data['longitud']
        ahora = timezone.now()

        with transaction.atomic():
            actividad = Actividad.objects.select_related('macro_evento').filter(id=actividad_id).first()
            if actividad is None:
                return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

            if actividad.tipo == 'Curso':
                return Response(
                    {
                        "error": "Los cursos asíncronos no utilizan check-in presencial por GPS.",
                        "codigo": "curso_sin_checkin_presencial",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if actividad.latitud_actividad is None or actividad.longitud_actividad is None:
                return Response(
                    {
                        "error": "Esta actividad no tiene coordenadas de sede configuradas para validación GPS.",
                        "codigo": "geocerca_no_configurada",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            asistencia = AsistenciaActividad.objects.select_for_update().filter(
                usuario=request.user, actividad=actividad
            ).first()
            if asistencia is None or asistencia.estado == 'cancelada':
                return Response(
                    {
                        "error": "No tienes una inscripción activa en esta actividad.",
                        "codigo": "inscripcion_no_encontrada",
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )

            radio_m = actividad.radio_geocerca_m or 50

            if asistencia.estado == 'asistido' and asistencia.gps_validado_at is not None:
                return Response(
                    {
                        "mensaje": "Tu asistencia ya fue confirmada previamente.",
                        "asistencia_confirmada": True,
                        "ya_confirmada": True,
                        "estado": asistencia.estado,
                        "metodo": asistencia.metodo,
                        "distancia_metros": asistencia.distancia_metros,
                        "radio_geocerca_m": radio_m,
                        "intentos_gps": asistencia.intentos_gps,
                        "intentos_gps_restantes": max(MAX_INTENTOS_GPS - asistencia.intentos_gps, 0),
                        "asistio_at": asistencia.asistio_at,
                    },
                    status=status.HTTP_200_OK,
                )

            ventana_ok, cod_ventana, msg_ventana = evaluar_ventana_checkin(actividad, ahora=ahora)
            if not ventana_ok:
                return Response(
                    {"error": msg_ventana, "codigo": cod_ventana},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if asistencia.pin_validado_at is None:
                return Response(
                    {
                        "error": "Primero debes validar el PIN de asistencia antes de enviar tu ubicación GPS.",
                        "codigo": "pin_no_validado",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            if asistencia.estado != 'por_asistir':
                return Response(
                    {
                        "error": f"No puedes confirmar asistencia con estado '{asistencia.estado}'.",
                        "codigo": "checkin_no_disponible",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            if asistencia.intentos_gps >= MAX_INTENTOS_GPS:
                return Response(
                    {
                        "error": "Agotaste los 3 intentos de geolocalización. Tu asistencia pasa a revisión manual sin penalización automática.",
                        "codigo": "intentos_gps_agotados",
                        "intentos_gps": asistencia.intentos_gps,
                        "intentos_gps_restantes": 0,
                        "pasa_a_revision_manual": True,
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            distancia_m = round(
                calcular_distancia_haversine_m(
                    lat_alumno,
                    lon_alumno,
                    actividad.latitud_actividad,
                    actividad.longitud_actividad,
                ),
                2,
            )

            asistencia.intentos_gps = min(asistencia.intentos_gps + 1, MAX_INTENTOS_GPS)
            asistencia.latitud_alumno = lat_alumno
            asistencia.longitud_alumno = lon_alumno
            asistencia.distancia_metros = distancia_m

            if distancia_m <= radio_m:
                asistencia.gps_validado_at = ahora
                asistencia.asistio_at = ahora
                asistencia.metodo = 'check_in'
                asistencia.estado = 'asistido'
                asistencia.save(
                    update_fields=[
                        'intentos_gps',
                        'latitud_alumno',
                        'longitud_alumno',
                        'distancia_metros',
                        'gps_validado_at',
                        'asistio_at',
                        'metodo',
                        'estado',
                    ]
                )
                return Response(
                    {
                        "mensaje": "¡Asistencia confirmada correctamente!",
                        "asistencia_confirmada": True,
                        "estado": asistencia.estado,
                        "metodo": asistencia.metodo,
                        "distancia_metros": distancia_m,
                        "radio_geocerca_m": radio_m,
                        "intentos_gps": asistencia.intentos_gps,
                        "intentos_gps_restantes": max(MAX_INTENTOS_GPS - asistencia.intentos_gps, 0),
                        "asistio_at": asistencia.asistio_at,
                    },
                    status=status.HTTP_200_OK,
                )

            asistencia.save(
                update_fields=[
                    'intentos_gps',
                    'latitud_alumno',
                    'longitud_alumno',
                    'distancia_metros',
                ]
            )
            restantes = max(MAX_INTENTOS_GPS - asistencia.intentos_gps, 0)
            pasa_manual = asistencia.intentos_gps >= MAX_INTENTOS_GPS

        return Response(
            {
                "error": (
                    f"Ubicación fuera del radio permitido ({distancia_m} m > {radio_m} m). Agotaste tus 3 intentos; solicita revisión manual."
                    if pasa_manual
                    else f"Ubicación fuera del radio permitido ({distancia_m} m > {radio_m} m). Te quedan {restantes} reintento(s)."
                ),
                "codigo": "fuera_de_geocerca",
                "asistencia_confirmada": False,
                "distancia_metros": distancia_m,
                "radio_geocerca_m": radio_m,
                "intentos_gps": asistencia.intentos_gps,
                "intentos_gps_restantes": restantes,
                "pasa_a_revision_manual": pasa_manual,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

class ListasAsistenciaActividadView(APIView):
    """
    BE-09: Devuelve listas de asistencia sin duplicar registros y con aislamiento por rol:
    - Super Admin: todas las listas específicas + lista general.
    - Responsable: solo sus propias listas específicas + lista general (anti-BOLA).
    - Expositor aprobado (dentro de +24 h): SOLO lista general con 4 campos mínimos.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, actividad_id):
        actividad = (
            Actividad.objects.select_related(
                'macro_evento', 'instructor__usuario', 'instructor_respaldo__usuario'
            )
            .prefetch_related(
                obtener_prefetch_expositores(),
                obtener_prefetch_responsables(),
            )
            .filter(id=actividad_id)
            .first()
        )
        if actividad is None:
            return Response({"error": "La actividad no existe."}, status=status.HTTP_404_NOT_FOUND)

        ahora = timezone.now()
        if cerrar_asistencia_actividad_si_vencio(actividad, ahora=ahora) is not None:
            actividad.refresh_from_db()

        permitido, alcance, cod_err = obtener_alcance_listas_asistencia(
            request.user, actividad, ahora=ahora
        )
        if not permitido:
            msg = (
                "Tu acceso operativo como expositor a la lista de asistencia venció al cerrar la ventana de +24 h."
                if cod_err == 'acceso_operativo_expositor_expirado'
                else "No tienes permiso para consultar las listas de asistencia de esta actividad."
            )
            return Response({"error": msg, "codigo": cod_err}, status=status.HTTP_403_FORBIDDEN)

        asistencias = list(
            AsistenciaActividad.objects.filter(actividad=actividad)
            .exclude(estado='cancelada')
            .select_related(
                'usuario__alumno',
                'usuario__instructor',
                'usuario__externo',
                'instructor_lista',
                'horario_lista',
            )
            .order_by('usuario__nombre_completo', 'id')
        )

        ventana_hasta = (
            actividad.fecha_fin + timedelta(hours=HORAS_VENTANA_CIERRE)
            if actividad.fecha_fin
            else None
        )
        asistencia_cerrada = actividad.asistencia_cerrada_at is not None
        puede_corregir = ventana_operativa_24h_abierta(actividad, ahora=ahora)

        if alcance == 'expositor_general':
            filas_generales = [
                _serializar_fila_asistencia_expositor(a)
                for a in asistencias
                if a.por_cuenta_propia or a.instructor_lista_id is None
            ]
            return Response(
                {
                    "actividad_id": str(actividad.id),
                    "actividad_titulo": actividad.titulo,
                    "alcance": alcance,
                    "asistencia_cerrada": asistencia_cerrada,
                    "asistencia_cerrada_at": actividad.asistencia_cerrada_at,
                    "ventana_correccion_hasta": ventana_hasta,
                    "puede_corregir": puede_corregir,
                    "total_lista_general": len(filas_generales),
                    "lista_general": filas_generales,
                },
                status=status.HTTP_200_OK,
            )

        lista_general = []
        grupos_especificos = {}

        for asist in asistencias:
            es_general = bool(asist.por_cuenta_propia or asist.instructor_lista_id is None)
            if es_general:
                lista_general.append(_serializar_fila_asistencia_completa(asist, puede_corregir))
                continue

            # Anti-BOLA: un instructor responsable nunca ve listas específicas de otro instructor
            if alcance == 'responsable' and asist.instructor_lista_id != request.user.id:
                continue

            llave = (
                asist.instructor_lista_id,
                asist.instructor_lista_nombre or '',
                asist.materia_lista or '',
                asist.horario_lista_texto or '',
            )
            if llave not in grupos_especificos:
                grupos_especificos[llave] = {
                    "instructor_usuario_id": asist.instructor_lista_id,
                    "instructor_nombre": asist.instructor_lista_nombre,
                    "materia": asist.materia_lista,
                    "horario": asist.horario_lista_texto,
                    "horario_lista_id": asist.horario_lista_id,
                    "puede_corregir": puede_corregir,
                    "asistentes": [],
                }
            grupos_especificos[llave]["asistentes"].append(
                _serializar_fila_asistencia_completa(asist, puede_corregir)
            )

        listas_especificas_out = []
        for grp in grupos_especificos.values():
            grp["total"] = len(grp["asistentes"])
            listas_especificas_out.append(grp)

        return Response(
            {
                "actividad_id": str(actividad.id),
                "actividad_titulo": actividad.titulo,
                "alcance": alcance,
                "asistencia_cerrada": asistencia_cerrada,
                "asistencia_cerrada_at": actividad.asistencia_cerrada_at,
                "ventana_correccion_hasta": ventana_hasta,
                "puede_corregir": puede_corregir,
                "total_listas_especificas": len(listas_especificas_out),
                "listas_especificas": listas_especificas_out,
                "total_lista_general": len(lista_general),
                "lista_general": lista_general,
            },
            status=status.HTTP_200_OK,
        )

class MisExposicionesView(APIView):
    """
    DEC-044 / PD-019: Historial personal permanente en solo lectura para usuarios
    que han participado como expositores, sin exponer datos de terceros.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        registros = (
            ActividadExpositor.objects.filter(usuario=request.user)
            .select_related('actividad__macro_evento', 'solicitud')
            .order_by('-asignado_at')
        )
        resultado = []
        for reg in registros:
            act = reg.actividad
            es_subevento = bool(act.macro_evento and act.macro_evento.titulo != CONTENEDOR_GENERAL_TITULO)
            resultado.append({
                "expositor_registro_id": reg.id,
                "actividad_id": str(act.id),
                "titulo": act.titulo,
                "evento_padre_id": str(act.macro_evento_id) if es_subevento else None,
                "evento_padre_titulo": act.macro_evento.titulo if es_subevento else None,
                "tipo": tipo_para_frontend(act.tipo),
                "fecha_inicio": act.fecha_inicio,
                "fecha_fin": act.fecha_fin,
                "estado_actividad": estado_actividad_para_frontend(act.estado),
                "origen": reg.origen,
                "tema_propuesto": reg.solicitud.tema_propuesto if reg.solicitud_id else None,
                "rol": "Expositor",
                "cuenta_para_cinco_exposiciones": act.tipo in ('Taller', 'Foro') and act.estado == 'finalizada',
                "asignado_at": reg.asignado_at,
            })
        return Response(resultado, status=status.HTTP_200_OK)

class CorregirAsistenciaView(APIView):
    """
    BE-09: Corrección manual auditable dentro de +24 h.
    Preserva intactos el método y evidencia de check-in automático y registra siempre
    una fila inmutable en asistencia_correcciones.
    """
    permission_classes = [IsAuthenticated]

    def patch(self, request, asistencia_id):
        serializer = CorregirAsistenciaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        estado_nuevo = serializer.validated_data['estado']
        motivo = serializer.validated_data.get('motivo', '')

        asist_ref = (
            AsistenciaActividad.objects.select_related('actividad')
            .filter(id=asistencia_id)
            .first()
        )
        if asist_ref is None:
            return Response({"error": "El registro de asistencia no existe."}, status=status.HTTP_404_NOT_FOUND)

        ahora = timezone.now()
        cerrar_asistencia_actividad_si_vencio(asist_ref.actividad, ahora=ahora)

        with transaction.atomic():
            actividad = Actividad.objects.select_for_update().get(id=asist_ref.actividad_id)
            asistencia = AsistenciaActividad.objects.select_for_update().get(id=asistencia_id)
            asistencia.actividad = actividad

            if actividad.asistencia_cerrada_at is not None:
                return Response(
                    {
                        "error": "La ventana de +24 h ya cerró y la lista está congelada.",
                        "codigo": "ventana_correccion_cerrada",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            if asistencia.estado == 'cancelada':
                return Response(
                    {
                        "error": "No se puede corregir una inscripción cancelada por el alumno.",
                        "codigo": "asistencia_cancelada_no_corregible",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            permitido, cod_err = puede_corregir_asistencia(request.user, asistencia, ahora=ahora)
            if not permitido:
                mensajes_err = {
                    'ventana_correccion_cerrada': "La ventana de +24 h para correcciones ya venció.",
                    'lista_de_otro_instructor': "No puedes corregir asistencias pertenecientes a la lista específica de otro instructor.",
                    'expositor_solo_lista_general': "Como expositor solo puedes corregir asistencias de la lista general.",
                    'sin_permiso_correccion': "No tienes permiso para corregir asistencias en esta actividad.",
                }
                return Response(
                    {"error": mensajes_err.get(cod_err, "Acceso denegado."), "codigo": cod_err},
                    status=status.HTTP_403_FORBIDDEN,
                )

            estado_anterior = asistencia.estado
            if estado_anterior == 'asistido' and estado_nuevo == 'ausente' and not motivo:
                return Response(
                    {
                        "error": "Debes indicar un motivo obligatorio al retirar una asistencia confirmada.",
                        "codigo": "motivo_obligatorio_para_retiro",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if estado_anterior == estado_nuevo:
                return Response(
                    {
                        "error": f"La asistencia ya se encuentra en estado '{estado_nuevo}'.",
                        "codigo": "estado_sin_cambios",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            campos_update = ['estado']
            if estado_nuevo == 'asistido':
                if asistencia.metodo == 'inscripcion':
                    asistencia.metodo = 'manual'
                    asistencia.registrada_por = request.user
                    asistencia.asistio_at = ahora
                    campos_update.extend(['metodo', 'registrada_por', 'asistio_at'])
                elif asistencia.metodo == 'manual':
                    asistencia.registrada_por = request.user
                    asistencia.asistio_at = ahora
                    campos_update.extend(['registrada_por', 'asistio_at'])
                elif asistencia.metodo == 'check_in' and asistencia.asistio_at is None:
                    asistencia.asistio_at = ahora
                    campos_update.append('asistio_at')
                asistencia.estado = 'asistido'
            else:
                # Retiro manual (-> 'ausente'): si nació por 'check_in', preservar íntegros metodo, GPS y PIN
                if asistencia.metodo == 'inscripcion':
                    asistencia.metodo = 'manual'
                    asistencia.registrada_por = request.user
                    campos_update.extend(['metodo', 'registrada_por'])
                elif asistencia.metodo == 'manual':
                    asistencia.registrada_por = request.user
                    campos_update.append('registrada_por')
                asistencia.estado = 'ausente'

            asistencia.save(update_fields=campos_update)

            correccion = AsistenciaCorreccion.objects.create(
                asistencia=asistencia,
                estado_anterior=estado_anterior,
                estado_nuevo=estado_nuevo,
                corregido_por=request.user,
                motivo=motivo or None,
            )

        return Response(
            {
                "mensaje": "Asistencia actualizada y registrada en la bitácora de auditoría.",
                "asistencia_id": str(asistencia.id),
                "estado_anterior": estado_anterior,
                "estado_nuevo": asistencia.estado,
                "metodo": asistencia.metodo,
                "correccion": {
                    "correccion_id": str(correccion.id),
                    "estado_anterior": correccion.estado_anterior,
                    "estado_nuevo": correccion.estado_nuevo,
                    "motivo": correccion.motivo,
                    "corregido_por": request.user.nombre_completo,
                    "created_at": correccion.created_at,
                },
            },
            status=status.HTTP_200_OK,
        )

class HistorialCorreccionesAsistenciaView(APIView):
    """BE-09: Consulta de auditoría inmutable de correcciones para Super Admin o responsable autorizado."""
    permission_classes = [IsAuthenticated]

    def get(self, request, asistencia_id):
        asistencia = (
            AsistenciaActividad.objects.select_related(
                'actividad__instructor__usuario',
                'actividad__instructor_respaldo__usuario',
                'usuario',
            )
            .filter(id=asistencia_id)
            .first()
        )
        if asistencia is None:
            return Response({"error": "El registro de asistencia no existe."}, status=status.HTTP_404_NOT_FOUND)

        actividad = asistencia.actividad
        if not puede_gestionar_actividad(request.user, actividad):
            return Response(
                {"error": "Solo Super Admin o un responsable autorizado pueden consultar la auditoría de correcciones."},
                status=status.HTTP_403_FORBIDDEN,
            )

        es_general = bool(asistencia.por_cuenta_propia or asistencia.instructor_lista_id is None)
        if not request.user.is_superuser and not es_general and asistencia.instructor_lista_id != request.user.id:
            return Response(
                {
                    "error": "No tienes permiso para consultar la auditoría de la lista específica de otro instructor.",
                    "codigo": "lista_de_otro_instructor",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        correcciones = (
            AsistenciaCorreccion.objects.filter(asistencia=asistencia)
            .select_related('corregido_por')
            .order_by('-created_at')
        )
        return Response(
            {
                "asistencia_id": str(asistencia.id),
                "estado_actual": asistencia.estado,
                "metodo_original": asistencia.metodo,
                "distancia_metros": asistencia.distancia_metros,
                "pin_validado_at": asistencia.pin_validado_at,
                "gps_validado_at": asistencia.gps_validado_at,
                "correcciones": [
                    {
                        "correccion_id": str(c.id),
                        "estado_anterior": c.estado_anterior,
                        "estado_nuevo": c.estado_nuevo,
                        "motivo": c.motivo,
                        "corregido_por": c.corregido_por.nombre_completo,
                        "corregido_por_id": c.corregido_por_id,
                        "created_at": c.created_at,
                    }
                    for c in correcciones
                ],
            },
            status=status.HTTP_200_OK,
        )

class SuperAdminReversionXPView(APIView):
    """DEC-044 / PD-023: Inserta un movimiento compensatorio inmutable tipo 'reversion' en historial_xp."""
    permission_classes = [IsAuthenticated, EsSuperAdmin]

    def post(self, request):
        serializer = ReversionXPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        objetivo = Usuario.objects.filter(id=safe_data['usuario_id']).first()
        if objetivo is None:
            return Response({"error": "El usuario especificado no existe."}, status=status.HTTP_404_NOT_FOUND)

        actividad = None
        if safe_data.get('actividad_id'):
            actividad = Actividad.objects.filter(id=safe_data['actividad_id']).first()
            if actividad is None:
                return Response({"error": "La actividad especificada no existe."}, status=status.HTTP_404_NOT_FOUND)

        clave = safe_data.get('clave_idempotencia') or f"reversion_admin:{objetivo.id}:{uuid.uuid4().hex[:16]}"

        movimiento, creado = HistorialXP.objects.get_or_create(
            clave_idempotencia=clave,
            defaults={
                "usuario": objetivo,
                "cantidad": safe_data['cantidad'],
                "tipo": "reversion",
                "referencia_tipo": "actividad" if actividad else "ajuste_admin",
                "referencia_id": actividad.id if actividad else None,
                "descripcion": safe_data['motivo'],
                "creado_por": request.user,
            },
        )

        resumen_nivel = obtener_resumen_nivel_usuario(objetivo)
        return Response(
            {
                "mensaje": (
                    "Reversión compensatoria de XP registrada correctamente."
                    if creado
                    else "Esta clave de idempotencia ya había sido aplicada previamente."
                ),
                "creado": creado,
                "movimiento": {
                    "movimiento_id": str(movimiento.id),
                    "usuario_id": movimiento.usuario_id,
                    "cantidad": movimiento.cantidad,
                    "tipo": movimiento.tipo,
                    "referencia_tipo": movimiento.referencia_tipo,
                    "referencia_id": str(movimiento.referencia_id) if movimiento.referencia_id else None,
                    "clave_idempotencia": movimiento.clave_idempotencia,
                    "descripcion": movimiento.descripcion,
                    "created_at": movimiento.created_at,
                },
                "nivel_actual": resumen_nivel,
            },
            status=status.HTTP_201_CREATED if creado else status.HTTP_200_OK,
        )

class MisNotificacionesView(APIView):
    """BE-09: Lista notificaciones del usuario autenticado con conteo de no leídas."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        generar_recordatorios_pendientes_de_usuario(request.user)
        solo_no_leidas = (request.query_params.get('solo_no_leidas') or '').strip().lower() == 'true'
        base_qs = Notificacion.objects.filter(usuario=request.user)
        no_leidas_count = base_qs.filter(leida=False).count()

        qs = base_qs.filter(leida=False) if solo_no_leidas else base_qs
        qs = qs.order_by('-fecha_creacion')

        return Response(
            {
                "no_leidas_count": no_leidas_count,
                "notificaciones": [
                    {
                        "notificacion_id": str(n.id),
                        "tipo": n.tipo,
                        "titulo": n.titulo,
                        "mensaje": n.mensaje,
                        "leida": n.leida,
                        "fecha_creacion": n.fecha_creacion,
                        "actividad_id": str(n.actividad_id) if n.actividad_id else None,
                        "macro_evento_id": str(n.macro_evento_id) if n.macro_evento_id else None,
                    }
                    for n in qs
                ],
            },
            status=status.HTTP_200_OK,
        )

class MarcarNotificacionLeidaView(APIView):
    """BE-09: Marca una notificación propia como leída (protección anti-BOLA)."""
    permission_classes = [IsAuthenticated]

    def patch(self, request, notificacion_id):
        notif = Notificacion.objects.filter(id=notificacion_id).first()
        if notif is None:
            return Response({"error": "La notificación no existe."}, status=status.HTTP_404_NOT_FOUND)

        if notif.usuario_id != request.user.id:
            return Response(
                {"error": "No tienes permiso para modificar esta notificación.", "codigo": "notificacion_ajena"},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not notif.leida:
            notif.leida = True
            notif.save(update_fields=['leida'])

        no_leidas = Notificacion.objects.filter(usuario=request.user, leida=False).count()
        return Response(
            {
                "notificacion_id": str(notif.id),
                "leida": notif.leida,
                "no_leidas_count": no_leidas,
            },
            status=status.HTTP_200_OK,
        )

class MarcarTodasNotificacionesLeidasView(APIView):
    """BE-09: Marca como leídas todas las notificaciones pendientes del usuario autenticado."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        actualizadas = Notificacion.objects.filter(usuario=request.user, leida=False).update(leida=True)
        return Response(
            {
                "mensaje": f"Se marcaron {actualizadas} notificación(es) como leídas.",
                "marcadas_como_leidas": actualizadas,
                "no_leidas_count": 0,
            },
            status=status.HTTP_200_OK,
        )

class MiHistorialXPView(APIView):
    """BE-09: Dispara cierres vencidos pendientes del usuario y devuelve resumen real + ledger de XP."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cerrar_asistencias_vencidas_de_usuario(request.user)
        resumen = obtener_resumen_nivel_usuario(request.user)
        movimientos = HistorialXP.objects.filter(usuario=request.user).order_by('-created_at')

        return Response(
            {
                "resumen": resumen,
                "movimientos": [
                    {
                        "movimiento_id": str(m.id),
                        "cantidad": m.cantidad,
                        "tipo": m.tipo,
                        "referencia_tipo": m.referencia_tipo,
                        "referencia_id": str(m.referencia_id) if m.referencia_id else None,
                        "descripcion": m.descripcion,
                        "created_at": m.created_at,
                    }
                    for m in movimientos
                ],
            },
            status=status.HTTP_200_OK,
        )