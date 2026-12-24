import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'api.dart';
import 'applications.dart' show ApplicationDialog;
import 'ui.dart';

const _invitationPrefix = 'invitacion-expositor';

String? speakerInvitationToken(String route) {
  final segments = Uri.tryParse(route)?.pathSegments;
  if (segments == null || segments.length != 2 ||
      segments.first != _invitationPrefix) return null;
  final token = segments.last;
  return RegExp(r'^[A-Za-z0-9_-]+$').hasMatch(token) ? token : null;
}

RouteSettings speakerInvitationSettings(String? token) => RouteSettings(
  name: token == null ? null : '/$_invitationPrefix/${Uri.encodeComponent(token)}',
);

Widget speakerInvitationDestination({
  required String token,
  required bool isExternal,
  required Widget destination,
}) {
  void continueToPanel(BuildContext context) {
    Navigator.of(context).pushAndRemoveUntil(
      MaterialPageRoute<void>(
        settings: const RouteSettings(name: '/'),
        builder: (_) => destination,
      ),
      (_) => false,
    );
  }

  if (isExternal) {
    return SpeakerInvitationPage(token: token, onContinue: continueToPanel);
  }
  return PortalScaffold(
    showDataNotice: false,
    title: 'Invitación para exponer',
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('Esta invitación requiere una cuenta de Externo.'),
        const SizedBox(height: 16),
        Builder(
          builder: (context) => FilledButton(
            onPressed: () => continueToPanel(context),
            child: const Text('Ir a mi panel'),
          ),
        ),
      ],
    ),
  );
}

class SpeakerInvitationManager extends StatefulWidget {
  const SpeakerInvitationManager({super.key, required this.activityId,
    required this.canGenerate});

  final String activityId;
  final bool canGenerate;

  @override
  State<SpeakerInvitationManager> createState() => _SpeakerInvitationManagerState();
}

class _SpeakerInvitationManagerState extends State<SpeakerInvitationManager> {
  List<Map<String, dynamic>>? _items;
  String? _error;
  String? _link;
  bool _busy = false;

  String get _path => '/actividades/${widget.activityId}/invitaciones/';

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final result = await PortalApi.adminRequest(_path);
      if (!mounted) return;
      setState(() {
        _items = records(result);
        _error = null;
      });
    } catch (error) {
      if (mounted) setState(() => _error = errorText(error));
    }
  }

  Future<void> _generate() async {
    const configured = String.fromEnvironment('PUBLIC_WEB_ORIGIN');
    final origin = kIsWeb ? Uri.base : Uri.tryParse(configured);
    if (origin == null || !['https', 'http'].contains(origin.scheme) ||
        !origin.hasAuthority || origin.host.isEmpty) {
      notice(context, 'Configura el dominio web para compartir invitaciones.');
      return;
    }
    await _run(() async {
      final result = await PortalApi.adminRequest(_path, method: 'POST');
      final route = result is Map ? result['ruta_relativa'] : null;
      if (route is! String || !route.startsWith('/#/invitacion-expositor/')) {
        throw const FormatException('La API no devolvió un enlace válido.');
      }
      if (mounted) setState(() => _link = '${origin.origin}$route');
    });
  }

  Future<void> _revoke(String id) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Revocar invitación'),
        content: const Text('El enlace dejará de estar disponible.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Volver')),
          FilledButton(onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Revocar')),
        ],
      ),
    );
    if (!mounted || confirmed != true) return;
    await _run(() async {
      await PortalApi.adminRequest('/invitaciones-expositor/id/$id/revocar/',
        method: 'PATCH', data: {});
      if (mounted) setState(() => _link = null);
    });
  }

  Future<void> _run(Future<void> Function() action) async {
    if (_busy) return;
    setState(() => _busy = true);
    try {
      await action();
      if (mounted) await _load();
    } catch (error) {
      if (mounted) notice(context, errorText(error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => PortalScaffold(
    showDataNotice: false,
    title: 'Invitaciones de expositores',
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (widget.canGenerate)
          Align(
            alignment: Alignment.centerLeft,
            child: FilledButton.icon(
              onPressed: _busy ? null : _generate,
              icon: const Icon(Icons.link),
              label: const Text('Generar enlace'),
            ),
          ),
        if (_link case final String link)
          ListTile(
            title: const Text('Copia el enlace antes de salir'),
            subtitle: SelectableText(link),
            trailing: IconButton(
              tooltip: 'Copiar enlace',
              icon: const Icon(Icons.copy),
              onPressed: () async {
                await Clipboard.setData(ClipboardData(text: link));
                if (context.mounted) notice(context, 'Enlace copiado.');
              },
            ),
          ),
        if (_busy || (_items == null && _error == null))
          const LinearProgressIndicator(),
        if (_error case final String error)
          errorPanel(error, _load)
        else if (_items?.isEmpty == true)
          emptyPanel('Todavía no hay invitaciones.'),
        for (final item in _items ?? const <Map<String, dynamic>>[])
          ListTile(
            title: Text('Invitación · ${item['estado'] ?? ''}'),
            subtitle: item['expires_at'] == null
                ? null : Text('Vence: ${item['expires_at']}'),
            trailing: item['estado'] == 'pendiente' && item['invitacion_id'] != null
                ? TextButton(
                    onPressed: _busy ? null : () => _revoke('${item['invitacion_id']}'),
                    child: const Text('Revocar'),
                  )
                : null,
          ),
      ],
    ),
  );
}

class MySpeakerInvitationsPage extends StatefulWidget {
  const MySpeakerInvitationsPage({super.key});

  @override
  State<MySpeakerInvitationsPage> createState() =>
      _MySpeakerInvitationsPageState();
}

class _MySpeakerInvitationsPageState extends State<MySpeakerInvitationsPage> {
  late Future<List<Map<String, dynamic>>> _invitations;

  @override
  void initState() {
    super.initState();
    _invitations = _fetch();
  }

  Future<List<Map<String, dynamic>>> _fetch() async =>
      records(await PortalApi.adminRequest('/mis-invitaciones/'));

  void _reload() => setState(() => _invitations = _fetch());

  @override
  Widget build(BuildContext context) => PortalScaffold(
    showDataNotice: false,
    title: 'Mis invitaciones',
    child: FutureBuilder<List<Map<String, dynamic>>>(
      future: _invitations,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const LinearProgressIndicator();
        }
        if (snapshot.hasError) {
          return errorPanel(errorText(snapshot.error!), _reload);
        }
        final invitations = snapshot.data ?? [];
        if (invitations.isEmpty) return emptyPanel('Todavía no tienes invitaciones.');

        return Column(
          children: [
            for (final invitation in invitations)
              _invitationTile(invitation),
          ],
        );
      },
    ),
  );

  Widget _invitationTile(Map<String, dynamic> invitation) {
    final activity = invitation['actividad'];
    final state = invitation['estado']?.toString() ?? '';
    final id = invitation['invitacion_id']?.toString() ?? '';
    final label = switch (state) {
      'pendiente' => 'Pendiente',
      'reclamada' => 'Reclamada',
      'consumida' => 'Utilizada',
      'revocada' => 'Revocada',
      _ => state,
    };
    return ListTile(
      title: Text(activity is Map
          ? activity['titulo']?.toString() ?? 'Invitación para exponer'
          : 'Invitación para exponer'),
      subtitle: label.isEmpty ? null : Text(label),
      trailing: id.isNotEmpty && ['pendiente', 'reclamada'].contains(state)
          ? TextButton(
              onPressed: () async {
                await Navigator.of(context).push(MaterialPageRoute<void>(
                  builder: (_) => SpeakerInvitationPage.internal(
                    invitation: invitation,
                    onContinue: (context) => Navigator.of(context).pop(),
                  ),
                ));
                if (mounted) _reload();
              },
              child: const Text('Ver invitación'),
            )
          : null,
    );
  }
}

/// Se monta con el token de la ruta una vez que Externo terminó el acceso.
class SpeakerInvitationPage extends StatefulWidget {
  const SpeakerInvitationPage({
    super.key,
    required this.token,
    required this.onContinue,
  }) : invitation = null;

  const SpeakerInvitationPage.internal({
    super.key,
    required Map<String, dynamic> this.invitation,
    required this.onContinue,
  }) : token = null;

  final String? token;
  final Map<String, dynamic>? invitation;
  final void Function(BuildContext) onContinue;

  @override
  State<SpeakerInvitationPage> createState() => _SpeakerInvitationPageState();
}

class _SpeakerInvitationPageState extends State<SpeakerInvitationPage> {
  Map<String, dynamic>? _invitation;
  String? _error;
  String? _success;
  bool _loading = true;
  bool _submitting = false;

  String get _path => '/invitaciones-expositor/${Uri.encodeComponent(widget.token!)}/';

  @override
  void initState() {
    super.initState();
    _invitation = widget.invitation;
    _loading = widget.invitation == null;
    if (_loading) _load();
  }

  Future<void> _load() async {
    setState(() { _loading = true; _error = null; });
    try {
      final result = await PortalApi.adminRequest(_path);
      if (result is! Map || result['valida'] != true ||
          result['invitacion'] is! Map) {
        throw const FormatException('La invitación no está disponible.');
      }
      if (!mounted) return;
      setState(() {
        _invitation = Map<String, dynamic>.from(result['invitacion'] as Map);
        if (result['ya_consumida'] == true) {
          _success = 'Ya completaste esta invitación.';
        }
      });
    } catch (error) {
      if (mounted) setState(() => _error = errorText(error));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _accept() async {
    if (_submitting || _loading || _success != null) return;
    final form = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (_) => const ApplicationDialog(
        title: 'Aceptar invitación',
        submitLabel: 'Aceptar invitación',
      ),
    );
    if (!mounted || form == null || _submitting) return;
    setState(() => _submitting = true);
    try {
      final internalId = widget.invitation?['invitacion_id'];
      final path = internalId == null
          ? '${_path}aceptar/'
          : '/invitaciones-expositor/id/${Uri.encodeComponent('$internalId')}/aceptar/';
      final result = await PortalApi.adminRequest(path, method: 'POST', data: form);
      if (mounted) setState(() => _success = result is Map
          ? result['mensaje']?.toString() ?? 'Invitación aceptada.'
          : 'Invitación aceptada.');
    } catch (error) {
      if (mounted) notice(context, errorText(error));
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final activity = _invitation?['actividad'];
    return PortalScaffold(
      showDataNotice: false,
      title: 'Invitación para exponer',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (_loading || _submitting) const LinearProgressIndicator(),
          if (_error case final String error)
            errorPanel(error, _load)
          else if (activity is Map) ...[
            heading('${activity['titulo'] ?? 'Actividad'}'),
            if (activity['lugar'] != null) Text('${activity['lugar']}'),
            const SizedBox(height: 16),
            if (_success case final String success)
              Text(success)
            else
              FilledButton(
                onPressed: _submitting ? null : _accept,
                child: const Text('Aceptar invitación'),
              ),
          ],
          const SizedBox(height: 16),
          TextButton(
            onPressed: _submitting ? null : () => widget.onContinue(context),
            child: Text(widget.invitation == null ? 'Ir a mi panel' : 'Volver a invitaciones'),
          ),
        ],
      ),
    );
  }
}
