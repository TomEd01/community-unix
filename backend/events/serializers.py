from rest_framework import serializers

def normalizar_tipo_actividad(valor):
    if not isinstance(valor, str):
        return valor
    limpio = valor.strip().lower().replace('ó', 'o')
    if limpio == 'foro':
        return 'exposicion'
    return limpio

class SubeventoSerializer(serializers.Serializer):
    """Misma estructura que una actividad general para crear subeventos junto al Macro Evento."""
    titulo = serializers.CharField(max_length=160, required=True)
    descripcion = serializers.CharField(required=False, allow_blank=True, default='')
    tipo = serializers.ChoiceField(choices=['curso', 'exposicion', 'taller'], default='taller')
    estado = serializers.ChoiceField(
        choices=['borrador', 'reclutando', 'publicado', 'finalizado'],
        required=False
    )
    fecha_inicio = serializers.DateTimeField(required=False, allow_null=True)
    fecha_fin = serializers.DateTimeField(required=False, allow_null=True)
    lugar = serializers.CharField(max_length=200, required=False, allow_blank=True, allow_null=True)
    latitud_actividad = serializers.FloatField(required=False, allow_null=True)
    longitud_actividad = serializers.FloatField(required=False, allow_null=True)
    radio_geocerca_m = serializers.IntegerField(required=False, min_value=5, max_value=1000, default=50)
    cupo_ilimitado = serializers.BooleanField(required=False, default=False)
    cupo_maximo = serializers.IntegerField(required=False, allow_null=True, min_value=1, default=30)
    instructor_id = serializers.IntegerField(required=False, allow_null=True)
    puntos_xp = serializers.IntegerField(required=False, min_value=1, default=10)

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'tipo' in mutable:
            mutable['tipo'] = normalizar_tipo_actividad(mutable['tipo'])
        if 'estado' in mutable and isinstance(mutable['estado'], str):
            mutable['estado'] = mutable['estado'].strip().lower()
        return super().to_internal_value(mutable)

    def validate(self, attrs):
        if attrs.get('tipo') == 'curso' and attrs.get('estado') == 'reclutando':
            raise serializers.ValidationError({
                "estado": "Los cursos no pueden tener estado 'reclutando'."
            })
        return attrs

class SuperAdminMacroEventoSerializer(serializers.Serializer):
    """Valida creación y edición de un Evento (sin estado 'reclutando')."""
    titulo = serializers.CharField(max_length=160, required=True)
    descripcion = serializers.CharField(required=False, allow_blank=True, default='')
    estado = serializers.ChoiceField(
        choices=['borrador', 'publicado', 'finalizado'],
        default='borrador'
    )
    fecha_inicio = serializers.DateTimeField(required=False, allow_null=True)
    fecha_fin = serializers.DateTimeField(required=False, allow_null=True)
    subeventos = SubeventoSerializer(many=True, required=False)

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'estado' in mutable and isinstance(mutable['estado'], str):
            mutable['estado'] = mutable['estado'].strip().lower()
        return super().to_internal_value(mutable)

class SuperAdminActividadSerializer(serializers.Serializer):
    """Valida creación y edición de los bloques de las Actividades (Cursos, Talleres, Foros y Subeventos)."""
    macro_evento_id = serializers.UUIDField(required=False, allow_null=True)
    titulo = serializers.CharField(max_length=160, required=True)
    descripcion = serializers.CharField(required=False, allow_blank=True, default='')
    tipo = serializers.ChoiceField(choices=['curso', 'exposicion', 'taller'], required=True)
    estado = serializers.ChoiceField(
        choices=['borrador', 'reclutando', 'publicado', 'finalizado'],
        default='borrador'
    )

    cupo_ilimitado = serializers.BooleanField(required=False, default=False)
    cupo_maximo = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    fecha_inicio = serializers.DateTimeField(required=False, allow_null=True)
    fecha_fin = serializers.DateTimeField(required=False, allow_null=True)
    lugar = serializers.CharField(max_length=200, required=False, allow_blank=True, allow_null=True)
    latitud_actividad = serializers.FloatField(required=False, allow_null=True)
    longitud_actividad = serializers.FloatField(required=False, allow_null=True)
    radio_geocerca_m = serializers.IntegerField(required=False, min_value=5, max_value=1000, default=50)
    # Solo profesores pueden asignarse como Encargados desde esta interfaz
    instructor_id = serializers.IntegerField(required=False, allow_null=True)
    puntos_xp = serializers.IntegerField(required=False, min_value=1, default=10)
    pin_asistencia = serializers.CharField(max_length=20, required=False, allow_blank=True, allow_null=True)
    contenido_bloques = serializers.ListField(
        child=serializers.DictField(), required=False, default=list
    )

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'tipo' in mutable:
            mutable['tipo'] = normalizar_tipo_actividad(mutable['tipo'])
        if 'estado' in mutable and isinstance(mutable['estado'], str):
            mutable['estado'] = mutable['estado'].strip().lower()
        return super().to_internal_value(mutable)

    def validate(self, attrs):
        if attrs.get('tipo') == 'curso' and attrs.get('estado') == 'reclutando':
            raise serializers.ValidationError({
                "estado": "Los cursos no pueden tener estado 'reclutando'."
            })
        return attrs