from rest_framework import serializers
from rest_framework.exceptions import APIException
from urllib.parse import urlparse
from .cursos_schema import CursoSchemaError, validar_y_normalizar_contenido_bloques

import math
import re

# --- Traductores entre Frontend (minúsculas) y PostgreSQL (ENUM exactos) ---

MAPA_TIPO_DB = {
    'curso': 'Curso',
    'taller': 'Taller',
    'foro': 'Foro',
    'exposicion': 'Foro',
    'exposición': 'Foro',
}

MAPA_TIPO_FRONT = {
    'Curso': 'curso',
    'Taller': 'taller',
    'Foro': 'foro',
    'Exposicion': 'foro',
}

MAPA_ESTADO_ACTIVIDAD_DB = {
    'borrador': 'borrador',
    'reclutando': 'reclutando',
    'publicado': 'publicada',
    'publicada': 'publicada',
    'en_curso': 'en_curso',
    'finalizado': 'finalizada',
    'finalizada': 'finalizada',
    'cancelado': 'cancelada',
    'cancelada': 'cancelada',
}

TIPOS_ACTIVIDAD_VALIDOS_DB = set(MAPA_TIPO_DB.values())
ESTADOS_ACTIVIDAD_VALIDOS_DB = set(MAPA_ESTADO_ACTIVIDAD_DB.values())
# Valores permitidos; los serializadores normalizan la entrada a minúsculas antes de validarla.
DIFICULTADES_VALIDAS = ('basico', 'intermedio', 'avanzado')
ESTADOS_MACRO_EVENTO_VALIDOS = ('borrador', 'reclutando', 'publicado', 'finalizado', 'cancelado')
REGEX_PIN_6_DIGITOS = re.compile(r'^\d{6}$')

# Comprueba el orden de las fechas cuando ambas están presentes en los datos recibidos.
def validar_rango_fechas(attrs):
    inicio = attrs.get('fecha_inicio')
    fin = attrs.get('fecha_fin')
    if inicio and fin and fin < inicio:
        raise serializers.ValidationError({
            "fecha_fin": "La fecha de finalización no puede ser anterior a la fecha de inicio."
        })

def normalizar_tipo_actividad(valor):
    if not isinstance(valor, str):
        return valor
    limpio = valor.strip().lower().replace('ó', 'o')
    return MAPA_TIPO_DB.get(limpio, valor.strip())

def normalizar_estado_actividad(valor):
    if not isinstance(valor, str):
        return valor
    limpio = valor.strip().lower()
    return MAPA_ESTADO_ACTIVIDAD_DB.get(limpio, limpio)

def validar_portada_url(valor):
    """DEC-043: Acepta solo URLs http:// o https:// (máx 500 chars); vacío se normaliza a None."""
    if valor is None:
        return None
    limpio = valor.strip()
    if not limpio:
        return None
    if len(limpio) > 500:
        raise serializers.ValidationError("La URL de portada no puede superar los 500 caracteres.")
    parsed = urlparse(limpio)
    if parsed.scheme.lower() not in ('http', 'https') or not parsed.netloc:
        raise serializers.ValidationError(
            "La portada debe ser una URL válida que inicie con 'http://' o 'https://'."
        )
    return limpio

def validar_pin_asistencia(valor):
    """DEC-045: Si se envía pin_asistencia no vacío, debe ser exactamente de 6 dígitos numéricos."""
    if valor is None:
        return None
    limpio = str(valor).strip()
    if not limpio:
        return None
    if not REGEX_PIN_6_DIGITOS.match(limpio):
        raise serializers.ValidationError(
            "El PIN de asistencia debe constar exactamente de 6 dígitos numéricos."
        )
    return limpio

class CursoContenidoAPIError(APIException):
    status_code = 400
    default_code = 'contenido_bloques_invalido'

class ResponsableActividadInputSerializer(serializers.Serializer):
    """Entrada para asignar responsables (exactamente 1 titular + colaboradores opcionales)."""
    usuario_id = serializers.IntegerField(required=True, min_value=1)
    tipo_responsabilidad = serializers.ChoiceField(
        choices=['titular', 'colaborador'],
        required=False,
        default='colaborador',
    )

class SubeventoSerializer(serializers.Serializer):
    """Misma estructura que una actividad general para crear subeventos junto al Macro Evento."""
    titulo = serializers.CharField(max_length=180, required=True)
    descripcion = serializers.CharField(required=False, allow_blank=True, default='')
    tipo = serializers.ChoiceField(choices=['Curso', 'Foro', 'Taller'], default='Taller')
    estado = serializers.ChoiceField(
        choices=['borrador', 'reclutando', 'publicada', 'en_curso', 'finalizada', 'cancelada'],
        required=False
    )
    dificultad = serializers.ChoiceField(
        choices=DIFICULTADES_VALIDAS,
        required=False,
        default='basico'
    )
    fecha_inicio = serializers.DateTimeField(required=False, allow_null=True)
    fecha_fin = serializers.DateTimeField(required=False, allow_null=True)
    lugar = serializers.CharField(max_length=180, required=False, allow_blank=True, allow_null=True)
    portada_url = serializers.CharField(max_length=500, required=False, allow_blank=True, allow_null=True)
    latitud_actividad = serializers.FloatField(required=False, allow_null=True)
    longitud_actividad = serializers.FloatField(required=False, allow_null=True)
    radio_geocerca_m = serializers.IntegerField(required=False, min_value=5, max_value=1000, default=50)
    cupo_ilimitado = serializers.BooleanField(required=False, default=False)
    cupo_maximo = serializers.IntegerField(required=False, allow_null=True, min_value=1, default=30)
    instructor_id = serializers.IntegerField(required=False, allow_null=True)
    instructor_respaldo_id = serializers.IntegerField(required=False, allow_null=True)
    responsables = ResponsableActividadInputSerializer(many=True, required=False)
    puntos_xp = serializers.IntegerField(required=False, min_value=1, default=10)
    pin_asistencia = serializers.CharField(max_length=6, required=False, allow_blank=True, allow_null=True)
    contenido_bloques = serializers.ListField(
        child=serializers.DictField(), required=False, default=list
    )

    def validate_pin_asistencia(self, value):
        return validar_pin_asistencia(value)

    def validate_portada_url(self, value):
        return validar_portada_url(value)

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'tipo' in mutable:
            mutable['tipo'] = normalizar_tipo_actividad(mutable['tipo'])
        if 'estado' in mutable:
            mutable['estado'] = normalizar_estado_actividad(mutable['estado'])
        if 'dificultad' in mutable and isinstance(mutable['dificultad'], str):
            mutable['dificultad'] = mutable['dificultad'].strip().lower()
        return super().to_internal_value(mutable)

    def validate(self, attrs):
        tipo_act = attrs.get('tipo')

        if tipo_act == 'Curso' and attrs.get('estado') == 'reclutando':
            raise serializers.ValidationError({
                "estado": "Los cursos no pueden tener estado 'reclutando'."
            })
        if tipo_act == 'Curso':
            attrs['pin_asistencia'] = None
        else:
            validar_rango_fechas(attrs)

        if tipo_act == 'Curso':
            if 'contenido_bloques' in attrs:
                try:
                    attrs['contenido_bloques'] = validar_y_normalizar_contenido_bloques(
                        attrs['contenido_bloques'],
                        exigir_publicable=False,
                    )
                except CursoSchemaError as exc:
                    raise CursoContenidoAPIError(detail={
                        "error": exc.mensaje,
                        "codigo": exc.codigo,
                    })
        else:
            if attrs.get('contenido_bloques'):
                raise CursoContenidoAPIError(detail={
                    "error": "El contenido por bloques solo aplica a actividades de tipo Curso.",
                    "codigo": "contenido_bloques_solo_cursos",
                })
            if 'contenido_bloques' in attrs:
                attrs['contenido_bloques'] = []

        return attrs

class SuperAdminMacroEventoSerializer(serializers.Serializer):
    """Valida creación y edición de un Macro Evento."""
    titulo = serializers.CharField(max_length=180, required=True)
    descripcion = serializers.CharField(required=False, allow_blank=True, default='')
    estado = serializers.ChoiceField(
        choices=['borrador', 'reclutando', 'publicado', 'finalizado', 'cancelado'],
        required=False,
        default='borrador',
    )
    dificultad = serializers.ChoiceField(
        choices=DIFICULTADES_VALIDAS,
        required=False,
        default='basico'
    )
    lugar = serializers.CharField(max_length=180, required=False, allow_blank=True, allow_null=True)
    portada_url = serializers.CharField(max_length=500, required=False, allow_blank=True, allow_null=True)
    fecha_inicio = serializers.DateTimeField(required=False, allow_null=True)
    fecha_fin = serializers.DateTimeField(required=False, allow_null=True)
    subeventos = SubeventoSerializer(many=True, required=False)
    confirmar_cierre_activas = serializers.BooleanField(required=False, default=False)

    def validate_portada_url(self, value):
        return validar_portada_url(value)

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'estado' in mutable and isinstance(mutable['estado'], str):
            mutable['estado'] = mutable['estado'].strip().lower()
        if 'dificultad' in mutable and isinstance(mutable['dificultad'], str):
            mutable['dificultad'] = mutable['dificultad'].strip().lower()
        return super().to_internal_value(mutable)
    def validate(self, attrs):
        validar_rango_fechas(attrs)
        return attrs

class SuperAdminActividadSerializer(serializers.Serializer):
    """Valida creación y edición de Cursos, Talleres, Foros y Subeventos."""
    macro_evento_id = serializers.UUIDField(required=False, allow_null=True)
    titulo = serializers.CharField(max_length=180, required=True)
    descripcion = serializers.CharField(required=False, allow_blank=True, default='')
    tipo = serializers.ChoiceField(choices=['Curso', 'Foro', 'Taller'], required=True)
    estado = serializers.ChoiceField(
        choices=['borrador', 'reclutando', 'publicada', 'en_curso', 'finalizada', 'cancelada'],
        default='borrador'
    )
    dificultad = serializers.ChoiceField(
        choices=DIFICULTADES_VALIDAS,
        required=False,
        default='basico'
    )
    cupo_ilimitado = serializers.BooleanField(required=False, default=False)
    cupo_maximo = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    fecha_inicio = serializers.DateTimeField(required=False, allow_null=True)
    fecha_fin = serializers.DateTimeField(required=False, allow_null=True)
    lugar = serializers.CharField(max_length=180, required=False, allow_blank=True, allow_null=True)
    portada_url = serializers.CharField(max_length=500, required=False, allow_blank=True, allow_null=True)
    latitud_actividad = serializers.FloatField(required=False, allow_null=True)
    longitud_actividad = serializers.FloatField(required=False, allow_null=True)
    radio_geocerca_m = serializers.IntegerField(required=False, min_value=5, max_value=1000, default=50)
    # Solo profesores pueden asignarse como Encargados desde esta interfaz
    instructor_id = serializers.IntegerField(required=False, allow_null=True)
    instructor_respaldo_id = serializers.IntegerField(required=False, allow_null=True)
    responsables = ResponsableActividadInputSerializer(many=True, required=False)
    puntos_xp = serializers.IntegerField(required=False, min_value=1, default=10)
    pin_asistencia = serializers.CharField(max_length=6, required=False, allow_blank=True, allow_null=True)
    contenido_bloques = serializers.ListField(
        child=serializers.DictField(), required=False, default=list
    )
    confirmar_cancelacion_curso = serializers.BooleanField(required=False, default=False)
    motivo_cancelacion = serializers.CharField(max_length=240, required=False, allow_blank=True, default='')
    anular_por_error_administrativo = serializers.BooleanField(required=False, default=False)

    def validate_pin_asistencia(self, value):
        return validar_pin_asistencia(value)

    def validate_portada_url(self, value):
        return validar_portada_url(value)

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'tipo' in mutable:
            mutable['tipo'] = normalizar_tipo_actividad(mutable['tipo'])
        if 'estado' in mutable:
            mutable['estado'] = normalizar_estado_actividad(mutable['estado'])
        if 'dificultad' in mutable and isinstance(mutable['dificultad'], str):
            mutable['dificultad'] = mutable['dificultad'].strip().lower()
        return super().to_internal_value(mutable)

    def validate(self, attrs):
        tipo_act = attrs.get('tipo')

        if tipo_act == 'Curso' and attrs.get('estado') == 'reclutando':
            raise serializers.ValidationError({
                "estado": "Los cursos no pueden tener estado 'reclutando'."
            })
        # Los cursos no usan fecha de finalización; para los demás tipos se valida el rango recibido.
        if tipo_act == 'Curso':
            attrs['pin_asistencia'] = None
        else:
            validar_rango_fechas(attrs)

        if 'contenido_bloques' in attrs:
            if tipo_act == 'Curso' or (tipo_act is None and attrs['contenido_bloques']):
                try:
                    attrs['contenido_bloques'] = validar_y_normalizar_contenido_bloques(
                        attrs['contenido_bloques'],
                        exigir_publicable=False,
                    )
                except CursoSchemaError as exc:
                    raise CursoContenidoAPIError(detail={
                        "error": exc.mensaje,
                        "codigo": exc.codigo,
                    })
            elif tipo_act is not None and tipo_act != 'Curso':
                if attrs['contenido_bloques']:
                    raise CursoContenidoAPIError(detail={
                        "error": "El contenido por bloques solo aplica a actividades de tipo Curso.",
                        "codigo": "contenido_bloques_solo_cursos",
                    })
                attrs['contenido_bloques'] = []

        return attrs

# Serializadores de solicitudes de expositor
class CrearSolicitudExpositorSerializer(serializers.Serializer):
    """Valida la postulación de un Alumno o Externo a un Taller o Foro."""
    tema_propuesto = serializers.CharField(max_length=100, required=True, allow_blank=False)
    objetivo_platica = serializers.CharField(required=True, allow_blank=False)
    experiencia = serializers.CharField(required=False, allow_blank=True, default='')

    def validate_tema_propuesto(self, value):
        limpio = value.strip()
        if not limpio:
            raise serializers.ValidationError("El tema propuesto no puede estar vacío.")
        return limpio

    def validate_objetivo_platica(self, value):
        limpio = value.strip()
        if not limpio:
            raise serializers.ValidationError("El objetivo de la plática no puede estar vacío.")
        return limpio

    def validate_experiencia(self, value):
        return (value or '').strip()

class RevisarSolicitudExpositorSerializer(serializers.Serializer):
    """Acepta {'accion': 'aprobar'|'rechazar'} o {'estado': 'aprobada'|'rechazada'}."""
    accion = serializers.ChoiceField(choices=['aprobar', 'rechazar'], required=True)

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'accion' not in mutable and 'estado' in mutable:
            est = str(mutable['estado']).strip().lower()
            if est == 'aprobada':
                mutable['accion'] = 'aprobar'
            elif est == 'rechazada':
                mutable['accion'] = 'rechazar'
        elif 'accion' in mutable and isinstance(mutable['accion'], str):
            mutable['accion'] = mutable['accion'].strip().lower()
        return super().to_internal_value(mutable)

class AsignarExpositorManualSerializer(serializers.Serializer):
    """Valida el alta manual auditable de un expositor (Alumno o Externo) por error humano o último momento."""
    usuario_id = serializers.IntegerField(required=True, min_value=1)

class CrearInvitacionExpositorSerializer(serializers.Serializer):
    """Lista blanca para emitir un enlace/token de invitación de un solo uso para Externo."""
    usuario_invitado_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    horas_vigencia = serializers.IntegerField(required=False, min_value=1, max_value=720, default=168)

class RevocarInvitacionExpositorSerializer(serializers.Serializer):
    """Valida el motivo opcional al revocar manualmente una invitación."""
    motivo_revocacion = serializers.CharField(max_length=240, required=False, allow_blank=True, default='')

    def validate_motivo_revocacion(self, value):
        return (value or '').strip()

class InscribirActividadSerializer(serializers.Serializer):
    """Payload opcional para elegir lista operativa al inscribirse en Taller o Foro (BE-06)."""
    horario_lista_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    por_cuenta_propia = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if attrs.get('horario_lista_id') is not None and attrs.get('por_cuenta_propia'):
            raise serializers.ValidationError(
                "No puedes seleccionar un horario de instructor y 'por_cuenta_propia' al mismo tiempo."
            )
        return attrs

class CambiarListaInscripcionSerializer(serializers.Serializer):
    """DEC-045: Exige elegir explícitamente un horario válido o 'por_cuenta_propia: true'."""
    horario_lista_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    por_cuenta_propia = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        tiene_horario = attrs.get('horario_lista_id') is not None
        cuenta_propia = bool(attrs.get('por_cuenta_propia'))
        if tiene_horario and cuenta_propia:
            raise serializers.ValidationError(
                "Envía solo 'horario_lista_id' o solo 'por_cuenta_propia: true', no ambos."
            )
        if not tiene_horario and not cuenta_propia:
            raise serializers.ValidationError(
                "Debes indicar un 'horario_lista_id' válido o 'por_cuenta_propia: true'."
            )
        return attrs

class CheckinPinSerializer(serializers.Serializer):
    """Paso 1 del check-in presencial: valida formato numérico de 6 dígitos."""
    pin = serializers.CharField(max_length=6, required=True, allow_blank=False)

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'pin' not in mutable and 'pin_asistencia' in mutable:
            mutable['pin'] = mutable['pin_asistencia']
        return super().to_internal_value(mutable)

    def validate_pin(self, value):
        limpio = (value or '').strip()
        if not REGEX_PIN_6_DIGITOS.match(limpio):
            raise serializers.ValidationError("El PIN debe tener exactamente 6 dígitos numéricos.")
        return limpio

class CheckinGpsSerializer(serializers.Serializer):
    """Paso 2 del check-in presencial: valida coordenadas antes de tocar intentos_gps (DEC-042)."""
    latitud = serializers.FloatField(required=True, allow_null=False, min_value=-90.0, max_value=90.0)
    longitud = serializers.FloatField(required=True, allow_null=False, min_value=-180.0, max_value=180.0)

    def validate_latitud(self, value):
        if not math.isfinite(value):
            raise serializers.ValidationError("La latitud proporcionada no es válida.")
        return value

    def validate_longitud(self, value):
        if not math.isfinite(value):
            raise serializers.ValidationError("La longitud proporcionada no es válida.")
        return value

class CorregirAsistenciaSerializer(serializers.Serializer):
    """BE-09: Valida corrección manual de asistencia dentro de la ventana +24 h."""
    estado = serializers.ChoiceField(choices=['asistido', 'ausente'], required=True)
    motivo = serializers.CharField(max_length=500, required=False, allow_blank=True, allow_null=True, default='')

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'estado' in mutable and isinstance(mutable['estado'], str):
            mutable['estado'] = mutable['estado'].strip().lower()
        return super().to_internal_value(mutable)

    def validate_motivo(self, value):
        return (value or '').strip()

class ReversionXPSerializer(serializers.Serializer):
    """DEC-044 / PD-023: Ajuste compensatorio inmutable en historial_xp por Super Admin."""
    usuario_id = serializers.IntegerField(required=True, min_value=1)
    cantidad = serializers.IntegerField(required=True)
    actividad_id = serializers.UUIDField(required=False, allow_null=True)
    motivo = serializers.CharField(max_length=240, required=True, allow_blank=False)
    clave_idempotencia = serializers.CharField(max_length=120, required=False, allow_blank=True, allow_null=True)

    def validate_cantidad(self, value):
        if value == 0:
            raise serializers.ValidationError("La cantidad de XP de la reversión no puede ser 0.")
        return value

    def validate_motivo(self, value):
        limpio = (value or '').strip()
        if not limpio:
            raise serializers.ValidationError("El motivo de la reversión compensatoria es obligatorio.")
        return limpio

    def validate_clave_idempotencia(self, value):
        if value is None:
            return None
        limpio = value.strip()
        return limpio or None