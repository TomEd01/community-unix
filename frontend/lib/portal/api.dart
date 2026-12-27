import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import 'demo_data.dart';
import '../backend_config.dart';

/// Conecta el catálogo de eventos con Django y conserva las rutas de ejemplo.
/// Login, perfiles, usuarios y vínculo con profesor conservan sus servicios originales.
class EventClosureConfirmation implements Exception {
  const EventClosureConfirmation(this.activities);

  final List<Map<String, dynamic>> activities;

  @override
  String toString() => 'Django requiere confirmar el cierre de las actividades.';
}

class PublicationPinRequired implements Exception {
  const PublicationPinRequired();

  @override
  String toString() => 'Se requiere un PIN de 6 dígitos para publicar.';
}

class PortalRequestError implements Exception {
  const PortalRequestError(this.status, this.payload);
  final int status;
  final Map<String, dynamic> payload;
  Object? get code => payload['codigo'];

  @override
  String toString() => '${payload['error'] ?? payload['detail'] ?? 'HTTP $status: $payload'}';
}

class PortalApi {
  static const useExamples = bool.fromEnvironment(
    'PORTAL_EJEMPLOS',
    defaultValue: true,
  );

  static const _backendUrl = String.fromEnvironment(
    'PORTAL_BACKEND_URL',
    defaultValue: backendUrl,
  );
  static const _catalogPath = '/superadmin/eventos/catalogos/';

  static Future<dynamic> request(
    String path, {
    String method = 'GET',
    Map<String, dynamic>? data,
  }) async {
    final normalizedPath = path.startsWith('/') ? path : '/$path';
    if (method.toUpperCase() == 'GET' && normalizedPath == _catalogPath) {
      return _fetchEventCatalog();
    }
    if (useExamples) {
      return PortalExamples.request(path, method: method, data: data);
    }
    // Conectar aquí los servicios reales acordados con Backend/ABD.
    // No se inventan rutas ni se cambia a ejemplos cuando un servicio real falla.
    throw Exception('Conexión pendiente con Backend/ABD para esta sección.');
  }

  static Future<Map<String, dynamic>> _fetchEventCatalog() async =>
      Map<String, dynamic>.from(await adminRequest(_catalogPath) as Map);

  // Rutas administrativas reales. El modo de ejemplo sigue reservado a
  // las pantallas de participación que aún no tienen endpoints.
  static Future<dynamic> adminRequest(
    String path, {
    String method = 'GET',
    Map<String, dynamic>? data,
    Map<String, String>? query,
  }) async {
    final token = (await SharedPreferences.getInstance())
        .getString('jwt_token')
        ?.trim();
    if (token == null || token.isEmpty) {
      throw Exception('Inicia sesión para continuar.');
    }

    final url = backendEndpoint(path, baseUrl: _backendUrl, query: query);
    final headers = {
      'Accept': 'application/json',
      'Authorization': 'Bearer $token',
      if (data != null) 'Content-Type': 'application/json',
    };
    final request = http.Request(method, url)..headers.addAll(headers);
    if (data != null) request.body = jsonEncode(data);
    final response = await (() async {
      final streamed = await request.send();
      return http.Response.fromStream(streamed);
    })().timeout(const Duration(seconds: 20));

    final body = utf8.decode(response.bodyBytes);
    dynamic decoded;
    if (body.isNotEmpty) {
      try {
        decoded = jsonDecode(body);
      } on FormatException {
        throw Exception(
          'Respuesta inesperada de Django (HTTP ${response.statusCode}).',
        );
      }
    }
    if (response.statusCode == 409 &&
        decoded is Map &&
        decoded['codigo'] == 'confirmacion_cierre_requerida') {
      throw EventClosureConfirmation(records(decoded['actividades_afectadas']));
    }
    if (response.statusCode == 400 &&
        decoded is Map &&
        decoded['codigo'] == 'pin_requerido_para_publicar') {
      throw const PublicationPinRequired();
    }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      if (decoded is Map) {
        throw PortalRequestError(response.statusCode, Map<String, dynamic>.from(decoded));
      }
      throw Exception(
        'HTTP ${response.statusCode}: ${decoded ?? 'Error de conexión'}',
      );
    }
    return decoded;
  }

  static String apiType(dynamic value) {
    final type = value.toString().trim().toLowerCase();
    return type == 'exposición' || type == 'exposicion' ? 'foro' : type;
  }

  static String uiType(dynamic value) => switch (apiType(value)) {
    'curso' => 'Curso',
    'taller' => 'Taller',
    'foro' => 'Exposición',
    _ => 'Evento',
  };

  static String apiState(Object? value) =>
      switch ((value ?? '').toString().trim().toLowerCase()) {
        '' => 'borrador',
        'en curso' => 'en_curso',
        'publicada' => 'publicado',
        'finalizada' => 'finalizado',
        'cancelada' => 'cancelado',
        final state => state,
      };

  static String stateLabel(Object? value) {
    final state = apiState(value);
    if (state == 'en_curso') return 'En curso';
    return state[0].toUpperCase() + state.substring(1);
  }

  static Map<String, dynamic> adminRecord(Map<String, dynamic> raw) {
    final macro = raw['actividad_id'] == null;
    final state = apiState(raw['estado']);
    final instructor = raw['instructor'];
    final responsables = records(raw['responsables']);
    final respaldo = raw['instructor_respaldo'];
    return {
      ...raw,
      'id': macro ? raw['macro_evento_id'] : raw['actividad_id'],
      'tipo': macro ? 'Evento' : uiType(raw['tipo']),
      'estado': stateLabel(state),
      'fecha': raw['fecha_inicio'],
      'cupo': raw['cupo_maximo'] ?? 0,
      'cupo_ilimitado': raw['cupo_ilimitado'] == true,
      'inscritos': raw['inscritos_actuales'] ?? raw['total_inscritos'] ?? 0,
      'disponibles': raw['lugares_disponibles'],
      'publicado': state == 'publicado',
      'solo_lectura': raw['solo_lectura'] == true || ['finalizado', 'cancelado'].contains(state),
      'encargados': [
        for (final responsable in responsables)
          {
            ...responsable,
            'nombre': responsable['nombre_completo'],
            if (instructor is Map &&
                instructor['usuario_id'] == responsable['usuario_id'])
              'instructor_id': instructor['instructor_id'],
          },
        if (responsables.isEmpty && instructor is Map)
          {
            ...instructor,
            'id': instructor['instructor_id'],
            'tipo_responsabilidad': 'titular',
            'nombre': instructor['nombre_completo'],
          },
      ],
      if (respaldo is Map)
        'instructor_respaldo_id': respaldo['instructor_id'],
      if (macro)
        'subeventos': records(
          raw['subeventos'] ?? [],
        ).map(adminRecord).toList(),
    };
  }

  static String adminPath(dynamic type, [Object? id]) {
    final collection = apiType(type) == 'evento'
        ? 'macro-eventos'
        : 'actividades';
    return '/superadmin/$collection/${id == null ? '' : '$id/'}';
  }

  static Future<List<Map<String, dynamic>>> adminList(String type) async {
    final macro = apiType(type) == 'evento';
    final data = await adminRequest(
      adminPath(type),
      query: macro
          ? null
          : {'tipo': apiType(type), 'solo_individuales': 'true'},
    );
    return records(data).map(adminRecord).toList();
  }

  static Future<Map<String, dynamic>> adminDetail(
    Object id,
    String type,
  ) async => adminRecord(
    Map<String, dynamic>.from(await adminRequest(adminPath(type, id)) as Map),
  );

  static Future<List<Map<String, dynamic>>> publicList(
    String type, {bool assignedOnly = false}
  ) async {
    final macro = apiType(type) == 'evento';
    final response = await adminRequest(
      macro ? '/eventos/' : '/actividades/',
      query: macro ? null : {
        'tipo': apiType(type),
        if (!assignedOnly) 'solo_individuales': 'true',
        if (assignedOnly) 'mis_asignadas': 'true',
      },
    );
    return records(response).map(adminRecord).toList();
  }

  static Future<Map<String, dynamic>> publicDetail(Object id, String type) async {
    final path = apiType(type) == 'evento' ? '/eventos/$id/' : '/actividades/$id/';
    return adminRecord(Map<String, dynamic>.from(await adminRequest(path) as Map));
  }

  static Future<Map<String, dynamic>> enrollmentOptions(Object id) async =>
      Map<String, dynamic>.from(await adminRequest('/actividades/$id/opciones-lista/') as Map);

  static Future<Map<String, dynamic>> enroll(
    Object id, {required bool macro, required Map<String, dynamic> selection}
  ) async {
    final resource = macro ? 'eventos' : 'actividades';
    return Map<String, dynamic>.from(await adminRequest(
      '/$resource/$id/inscribirse/', method: 'POST', data: selection,
    ) as Map);
  }

  static Future<Map<String, dynamic>> myEnrollments() async =>
      Map<String, dynamic>.from(await adminRequest('/mis-inscripciones/') as Map);

  static Future<String> originalRole() async {
    final profile = await adminRequest('/api/auth/perfil/me/');
    return (profile['rol'] ?? profile['Rol'] ?? '').toString().trim().toLowerCase();
  }

  static Future<void> applyForActivity(Object id, Map<String, dynamic> data) async {
    await adminRequest('/actividades/$id/postularse/', method: 'POST', data: data);
  }

  static Future<List<Map<String, dynamic>>> myApplications({String? state}) async {
    final response = await adminRequest('/mis-solicitudes/',
      query: state == null ? null : {'estado': state},
    );
    if (response is List) return records(response);
    if (response is Map) {
      final items = response['solicitudes'] ?? response['results'];
      if (items is List) return records(items);
    }
    throw Exception('Formato de solicitudes inesperado.');
  }

  static Future<Map<String, dynamic>> activityApplications(
    Object id, {String? state, String query = ''}
  ) async {
    return Map<String, dynamic>.from(await adminRequest(
      '/actividades/$id/solicitudes/',
      query: {
        if (state != null) 'estado': state,
        if (query.trim().isNotEmpty) 'q': query.trim(),
      },
    ) as Map);
  }

  static Future<Map<String, dynamic>> reviewApplication(Object id, String action) async {
    return Map<String, dynamic>.from(await adminRequest(
      '/solicitudes/$id/revisar/', method: 'PATCH', data: {'accion': action},
    ) as Map);
  }

  static Map<String, dynamic> activityPayload(Map<String, dynamic> data) {
    final type = apiType(data['tipo']);
    final unlimited = data['cupo_ilimitado'] == true;
    final ids = data['encargados_ids'] as List? ?? [];
    final instructor = ids.isEmpty ? null : ids.single;
    return {
      'titulo': data['titulo'],
      'descripcion': data['descripcion'] ?? '',
      'tipo': type,
      if (data['dificultad'] != null) 'dificultad': data['dificultad'],
      'estado': apiState(data['estado']),
      'fecha_inicio': data['fecha'],
      'fecha_fin': type == 'curso' ? null : data['fecha_fin'],
      'lugar': type == 'curso' ? 'En línea' : data['lugar'],
      'cupo_ilimitado': unlimited,
      'cupo_maximo': unlimited ? null : data['cupo'],
      'instructor_id': data.containsKey('instructor_id')
          ? data['instructor_id']
          : instructor,
      if (data.containsKey('responsables'))
        'responsables': data['responsables'],
      if (data['instructor_respaldo_id'] != null)
        'instructor_respaldo_id': data['instructor_respaldo_id'],
      if (data['puntos_xp'] != null)
        'puntos_xp': data['puntos_xp'],
      if (data.containsKey('contenido_bloques'))
        'contenido_bloques': data['contenido_bloques'],
      if (data.containsKey('portada_url')) 'portada_url': data['portada_url'],
      if ((type == 'foro' || type == 'taller') &&
          data.containsKey('pin_asistencia'))
        'pin_asistencia': data['pin_asistencia'],
    };
  }

  static Future<void> saveAdmin(
    Map<String, dynamic> data, {
    Object? id,
  }) async {
    final macro = apiType(data['tipo']) == 'evento';

    final payload = macro
        ? <String, dynamic>{
            'titulo': data['titulo'],
            'descripcion': data['descripcion'] ?? '',
            'estado': apiState(data['estado']),
            if (data['dificultad'] != null)
              'dificultad': data['dificultad'],
            'fecha_inicio': data['fecha'],
            'fecha_fin': data['fecha_fin'],
            'lugar': data['lugar'],
            if (data.containsKey('portada_url'))
              'portada_url': data['portada_url'],
            if (id != null && data['confirmar_cierre_activas'] == true)
              'confirmar_cierre_activas': true,
            if (id == null)
              'subeventos': records(data['subeventos'] ?? [])
                  .map((sub) => activityPayload({
                    ...sub,
                    'es_subevento': true,
                    if (apiState(data['estado']) == 'finalizado')
                      'estado': 'finalizado',
                  }))
                  .toList(),
          }
        : activityPayload(data);

    await adminRequest(
      adminPath(data['tipo'], id),
      method: id == null ? 'POST' : 'PATCH',
      data: payload,
    );
  }

  static Future<Map<String, dynamic>> saveSubevent(
    Object macroId,
    Map<String, dynamic> data, {
    Object? id,
  }) async {
    final result = await adminRequest(
      adminPath(data['tipo'], id),
      method: id == null ? 'POST' : 'PATCH',
      data: {
        ...activityPayload({...data, 'es_subevento': true}),
        if (id == null) 'macro_evento_id': macroId,
      },
    );
    return adminRecord(Map<String, dynamic>.from(result['actividad'] as Map));
  }

  static Future<void> deleteAdmin(Object id, String type) async {
    await adminRequest(adminPath(type, id), method: 'DELETE');
  }

  // Adaptadores de creación. Los mapas de demostración son internos;
  // no representan el contrato JSON de los serializers de producción.
  static Future<Map<String, dynamic>> creationCatalog() async {
    return {
      'encargados': await request('encargados/'),
      'lugares': [
        'Laboratorio de Sistemas',
        'Biblioteca',
        'Cecilio Chi',
        'Domo',
        'Aula Magna',
        'Esplanada de la Facultad',
        'En linea',
      ],
    };
  }

  static Future<void> createActivity(Map<String, dynamic> data) =>
      saveAdmin(data);

  static Future<void> upload(int module, String name, Uint8List bytes) async {
    if (useExamples) {
      PortalExamples.addDocument(module, name);
      return;
    }
    // Conectar aquí la carga real de documentos.
    throw Exception('Carga de documentos pendiente con Backend/ABD.');
  }
}

List<Map<String, dynamic>> records(dynamic value) {
  if (value is! List) {
    return <Map<String, dynamic>>[];
  }

  return value
      .whereType<Map>()
      .map((item) => Map<String, dynamic>.from(item))
      .toList();
}

String errorText(Object e) => e.toString().replaceFirst('Exception: ', '');
