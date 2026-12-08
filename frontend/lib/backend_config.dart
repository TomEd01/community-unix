const backendUrl = String.fromEnvironment(
  'BACKEND_URL',
  defaultValue: 'http://127.0.0.1:8000',
);

Uri backendEndpoint(
  String path, {
  String baseUrl = backendUrl,
  Map<String, String>? query,
}) {
  final segments = path.split('/').skipWhile((segment) => segment.isEmpty);
  final resource = segments.skipWhile((segment) => segment == 'api').join('/');
  final endpoint = '/api/$resource';
  final base = baseUrl.trim();
  final url = base.isEmpty
      ? Uri.parse(endpoint)
      : Uri.parse(base).resolve(endpoint);
  return query == null ? url : url.replace(queryParameters: query);
}
