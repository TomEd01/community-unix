import uuid
from django.db import models
from django.conf import settings
from accounts.models import Usuario, Instructor, Alumno, Externo, HorarioClase


class MacroEvento(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    titulo = models.CharField(max_length=180)
    descripcion = models.TextField(blank=True, default='')
    estado = models.CharField(max_length=30, default='borrador')  # borrador, reclutando, publicado
    dificultad = models.CharField(max_length=20, default='basico') #Se agrega dificultad basico
    lugar = models.CharField(max_length=180, null=True, blank=True) # Se agrega la ubicación unicamente informativa
    portada_url = models.CharField(max_length=500, null=True, blank=True)
    fecha_inicio = models.DateTimeField(null=True, blank=True)
    fecha_fin = models.DateTimeField(null=True, blank=True)
    creado_por = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, db_column='creado_por', related_name='macro_eventos_creados'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'macro_eventos'


class Actividad(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    macro_evento = models.ForeignKey(
        MacroEvento, on_delete=models.RESTRICT, db_column='macro_evento_id', related_name='actividades'
    )
    titulo = models.CharField(max_length=180)
    descripcion = models.TextField(blank=True, default='')
    tipo = models.CharField(max_length=30)  # curso, exposicion, taller
    estado = models.CharField(max_length=30, default='borrador')  # reclutando, borrador, publicado
    dificultad = models.CharField(max_length=20, default='basico')
    cupo_maximo = models.IntegerField(null=True, blank=True)
    fecha_inicio = models.DateTimeField(null=True, blank=True)
    fecha_fin = models.DateTimeField(null=True, blank=True)
    lugar = models.CharField(max_length=180, null=True, blank=True)
    latitud_actividad = models.FloatField(null=True, blank=True)
    longitud_actividad = models.FloatField(null=True, blank=True)
    radio_geocerca_m = models.IntegerField(default=50)
    creado_por = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, db_column='creado_por', related_name='actividades_creadas'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Llaves foráneas exactas hacia accounts_instructor y accounts_alumno según base de datos
    instructor = models.ForeignKey(
        Instructor, on_delete=models.RESTRICT, null=True, blank=True, db_column='instructor_id', related_name='actividades_titular'
    )
    instructor_respaldo = models.ForeignKey(
        Instructor, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='instructor_respaldo_id', related_name='actividades_respaldo'
    )
    expositor = models.ForeignKey(
        Alumno, on_delete=models.RESTRICT, null=True, blank=True, db_column='expositor_id', related_name='actividades_expositor'
    )
    expositor_externo = models.ForeignKey(
        Externo, on_delete=models.RESTRICT, null=True, blank=True, db_column='expositor_externo_id', related_name='actividades_expositor_externo'
    )
    puntos_xp = models.IntegerField(null=True, blank=True, default=10)
    pin_asistencia = models.CharField(max_length=6, null=True, blank=True)
    contenido_bloques = models.JSONField(default=list, blank=True)
    portada_url = models.CharField(max_length=500, null=True, blank=True)
    asistencia_cerrada_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'actividades'


class InscripcionMacro(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, db_column='usuario_id', related_name='inscripciones_macro'
    )
    macro_evento = models.ForeignKey(
        MacroEvento, on_delete=models.RESTRICT, db_column='macro_evento_id', related_name='inscritos'
    )
    profesor_referencia = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, null=True, blank=True, db_column='profesor_referencia_id'
    )
    inscrito_at = models.DateTimeField(auto_now_add=True)
    ESTADO_CHOICES = [
        ('reservada', 'Reservada'),
        ('participando', 'Participando'),
        ('cancelada', 'Cancelada'),
    ]
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='reservada')

    # Fotografía histórica académica (Mis clases)
    horario_academico = models.ForeignKey(
        HorarioClase, on_delete=models.SET_NULL, null=True, blank=True,
        db_column='horario_academico_id', related_name='+'
    )
    instructor_academico = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='instructor_academico_id', related_name='+'
    )
    instructor_academico_nombre = models.CharField(max_length=200, null=True, blank=True)
    materia_academica = models.CharField(max_length=150, null=True, blank=True)
    horario_academico_texto = models.CharField(max_length=120, null=True, blank=True)

    # Lista operativa asignada para esta actividad
    por_cuenta_propia = models.BooleanField(default=False)
    horario_lista = models.ForeignKey(
        HorarioClase, on_delete=models.SET_NULL, null=True, blank=True,
        db_column='horario_lista_id', related_name='+'
    )
    instructor_lista = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='instructor_lista_id', related_name='+'
    )
    instructor_lista_nombre = models.CharField(max_length=200, null=True, blank=True)
    materia_lista = models.CharField(max_length=150, null=True, blank=True)
    horario_lista_texto = models.CharField(max_length=120, null=True, blank=True)

    # Check-in presencial (contadores y marcas separados)
    intentos_pin = models.SmallIntegerField(default=0)
    pin_validado_at = models.DateTimeField(null=True, blank=True)
    intentos_gps = models.SmallIntegerField(default=0)
    gps_validado_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'inscripciones_macro'


class SolicitudExpositor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actividad = models.ForeignKey(
        Actividad, on_delete=models.RESTRICT, db_column='actividad_id', related_name='solicitudes_expositor'
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, db_column='usuario_id', related_name='solicitudes_expositor'
    )
    tema_propuesto = models.CharField(max_length=100)
    objetivo_platica = models.TextField()
    experiencia = models.TextField(blank=True, null=True)
    estado = models.CharField(max_length=20, default='pendiente')
    revisado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, db_column='revisado_por',
        null=True, blank=True, related_name='solicitudes_revisadas'
    )
    revisado_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'solicitudes_expositor'


class AsistenciaActividad(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, db_column='usuario_id', related_name='asistencias_actividades'
    )
    actividad = models.ForeignKey(
        Actividad, on_delete=models.RESTRICT, db_column='actividad_id', related_name='asistencias'
    )
    metodo = models.CharField(max_length=20, default='inscripcion')  # inscripcion, check_in, manual
    latitud_alumno = models.FloatField(null=True, blank=True)
    longitud_alumno = models.FloatField(null=True, blank=True)
    distancia_metros = models.FloatField(null=True, blank=True)
    registrada_por = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, null=True, blank=True, db_column='registrada_por', related_name='asistencias_validadas'
    )
    asistio_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    ESTADO_CHOICES = [
        ('por_asistir', 'Por asistir'),
        ('cursando', 'Cursando'),
        ('asistido', 'Asistido'),
        ('terminado', 'Terminado'),
        ('ausente', 'Ausente'),
        ('cancelada', 'Cancelada'),
    ]
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='por_asistir')  # por_asistir, cursando, asistido, terminado, ausente
    cancelada_at = models.DateTimeField(null=True, blank=True)

    # Fotografía histórica académica (Mis clases)
    horario_academico = models.ForeignKey(
        HorarioClase, on_delete=models.SET_NULL, null=True, blank=True,
        db_column='horario_academico_id', related_name='+'
    )
    instructor_academico = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='instructor_academico_id', related_name='+'
    )
    instructor_academico_nombre = models.CharField(max_length=200, null=True, blank=True)
    materia_academica = models.CharField(max_length=150, null=True, blank=True)
    horario_academico_texto = models.CharField(max_length=120, null=True, blank=True)

    # Lista operativa asignada para esta actividad
    por_cuenta_propia = models.BooleanField(default=False)
    horario_lista = models.ForeignKey(
        HorarioClase, on_delete=models.SET_NULL, null=True, blank=True,
        db_column='horario_lista_id', related_name='+'
    )
    instructor_lista = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='instructor_lista_id', related_name='+'
    )
    instructor_lista_nombre = models.CharField(max_length=200, null=True, blank=True)
    materia_lista = models.CharField(max_length=150, null=True, blank=True)
    horario_lista_texto = models.CharField(max_length=120, null=True, blank=True)

    # Check-in presencial (contadores y marcas separados)
    intentos_pin = models.SmallIntegerField(default=0)
    pin_validado_at = models.DateTimeField(null=True, blank=True)
    intentos_gps = models.SmallIntegerField(default=0)
    gps_validado_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'asistencias_actividad'


class HistorialXP(models.Model):
    """Registra los movimientos de XP y permite identificar su origen."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, db_column='usuario_id', related_name='historial_xp'
    )
    cantidad = models.IntegerField()
    tipo = models.CharField(max_length=30)
    # Identifica opcionalmente el objeto que originó este movimiento de XP.
    referencia_tipo = models.CharField(max_length=40, null=True, blank=True)
    referencia_id = models.UUIDField(null=True, blank=True)
    clave_idempotencia = models.CharField(max_length=120, unique=True, null=True, blank=True) # Permite reconocer reintentos y evitar registrar dos veces la misma operación.
    descripcion = models.CharField(max_length=240, default='')
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, db_column='creado_por',
        null=True, blank=True, related_name='xp_otorgado'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'historial_xp'


class Folio(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    codigo = models.CharField(max_length=80, unique=True)
    usuario = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, db_column='usuario_id', related_name='folios'
    )
    actividad = models.ForeignKey(
        Actividad, on_delete=models.RESTRICT, null=True, blank=True, db_column='actividad_id', related_name='folios_emitidos'
    )
    macro_evento = models.ForeignKey(
        MacroEvento, on_delete=models.RESTRICT, null=True, blank=True, db_column='macro_evento_id', related_name='folios_emitidos'
    )
    tipo_logro = models.CharField(max_length=60)
    emitido_at = models.DateTimeField(auto_now_add=True)
    emitido_por = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, null=True, blank=True, db_column='emitido_por'
    )
    revocado_at = models.DateTimeField(null=True, blank=True)
    motivo_revocacion = models.CharField(max_length=240, null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'folios'

class ActividadResponsable(models.Model):
    id = models.BigAutoField(primary_key=True)
    actividad = models.ForeignKey(
        Actividad, on_delete=models.RESTRICT, db_column='actividad_id', related_name='responsables'
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, db_column='usuario_id', related_name='actividades_responsable'
    )
    tipo_responsabilidad = models.CharField(max_length=20)  # titular, colaborador
    asignado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, db_column='asignado_por', related_name='responsables_asignados'
    )
    asignado_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'actividad_responsables'
        unique_together = ('actividad', 'usuario')

class ActividadExpositor(models.Model):
    id = models.BigAutoField(primary_key=True)
    actividad = models.ForeignKey(
        Actividad, on_delete=models.RESTRICT, db_column='actividad_id', related_name='expositores_asignados'
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, db_column='usuario_id', related_name='exposiciones_asignadas'
    )
    origen = models.CharField(max_length=20)  # solicitud, manual, invitacion
    solicitud = models.OneToOneField(
        SolicitudExpositor, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='solicitud_id', related_name='asignacion_expositor'
    )
    asignado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='asignado_por', related_name='expositores_asignados_por_mi'
    )
    asignado_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'actividad_expositores'
        unique_together = ('actividad', 'usuario')

class Notificacion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, db_column='usuario_id', related_name='notificaciones'
    )
    tipo = models.CharField(max_length=50)
    titulo = models.CharField(max_length=255)
    mensaje = models.TextField()
    leida = models.BooleanField(default=False)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    actividad = models.ForeignKey(
        Actividad, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='actividad_id', related_name='notificaciones'
    )
    macro_evento = models.ForeignKey(
        MacroEvento, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='macro_evento_id', related_name='notificaciones'
    )
    clave_idempotencia = models.CharField(max_length=160, null=True, blank=True, unique=True)

    class Meta:
        managed = False
        db_table = 'notificaciones'

class InvitacionExpositor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actividad = models.ForeignKey(
        Actividad, on_delete=models.RESTRICT, db_column='actividad_id', related_name='invitaciones_expositor'
    )
    token_hash = models.CharField(max_length=64, unique=True)
    estado = models.CharField(max_length=20, default='pendiente')
    usuario_invitado = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='usuario_invitado_id', related_name='invitaciones_recibidas'
    )
    usuario_reclamante = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='usuario_reclamante_id', related_name='invitaciones_reclamadas'
    )
    primer_acceso_at = models.DateTimeField(null=True, blank=True)
    consumido_at = models.DateTimeField(null=True, blank=True)
    solicitud = models.OneToOneField(
        SolicitudExpositor, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='solicitud_id', related_name='invitacion_origen'
    )
    expires_at = models.DateTimeField()
    revocado_at = models.DateTimeField(null=True, blank=True)
    revocado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, null=True, blank=True,
        db_column='revocado_por', related_name='invitaciones_revocadas'
    )
    motivo_revocacion = models.CharField(max_length=240, null=True, blank=True)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, db_column='creado_por', related_name='invitaciones_creadas'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'invitaciones_expositor'

class AsistenciaCorreccion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    asistencia = models.ForeignKey(
        AsistenciaActividad, on_delete=models.RESTRICT, db_column='asistencia_id', related_name='correcciones'
    )
    estado_anterior = models.CharField(max_length=30)
    estado_nuevo = models.CharField(max_length=30)
    corregido_por = models.ForeignKey(
        Usuario, on_delete=models.RESTRICT, db_column='corregido_por', related_name='+'
    )
    motivo = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'asistencia_correcciones'

