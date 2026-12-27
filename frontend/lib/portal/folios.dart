import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'api.dart';
import 'ui.dart';

class MyFoliosPage extends StatefulWidget {
  const MyFoliosPage({super.key});

  @override
  State<MyFoliosPage> createState() => _MyFoliosPageState();
}

class _MyFoliosPageState extends State<MyFoliosPage> {
  late Future<dynamic> _folios = PortalApi.adminRequest('/mis-folios/');
  String _query = '';

  @override
  Widget build(BuildContext context) {
    return PortalScaffold(
      title: 'Mis folios',
      showDataNotice: false,
      child: FutureBuilder<dynamic>(
        future: _folios,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snapshot.hasError) {
            return errorPanel(errorText(snapshot.error!),
                () => setState(() => _folios = PortalApi.adminRequest('/mis-folios/')));
          }
          final folios = records(snapshot.data).where((folio) =>
              ['codigo', 'evento_titulo', 'actividad_titulo', 'estado_actual']
                  .any((key) => '${folio[key] ?? ''}'.toLowerCase().contains(_query)));
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              TextField(
                onChanged: (value) => setState(() => _query = value.trim().toLowerCase()),
                decoration: const InputDecoration(
                  labelText: 'Buscar por código, título o estado',
                  prefixIcon: Icon(Icons.search),
                ),
              ),
              const SizedBox(height: 12),
              if (folios.isEmpty) const Text('No se encontraron folios.'),
              for (final folio in folios) _FolioCard(folio: folio),
            ],
          );
        },
      ),
    );
  }
}

class VerifyFolioPage extends StatefulWidget {
  const VerifyFolioPage({super.key, this.embedded = false});

  final bool embedded;

  @override
  State<VerifyFolioPage> createState() => _VerifyFolioPageState();
}

class _VerifyFolioPageState extends State<VerifyFolioPage> {
  final _code = TextEditingController();
  bool _busy = false;
  Map? _result;
  String? _message;

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  Future<void> _verify() async {
    final code = _code.text.replaceAll(RegExp(r'\s+'), '').toUpperCase();
    if (_busy || code.isEmpty) return;
    _code.text = code;
    setState(() {
      _busy = true;
      _result = null;
      _message = null;
    });
    try {
      final folio = await PortalApi.adminRequest('/folios/verificar/${Uri.encodeComponent(code)}/');
      if (mounted) _result = folio as Map;
    } on PortalRequestError catch (error) {
      if (mounted) {
        _message = switch (error.status) {
          403 => 'Tu rol no tiene permiso para verificar folios.',
          404 => 'No encontramos ese folio. Comprueba que el código esté completo.',
          _ => errorText(error),
        };
      }
    } catch (error) {
      if (mounted) _message = errorText(error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final content = Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          TextField(
            controller: _code,
            enabled: !_busy,
            onSubmitted: (_) => _verify(),
            decoration: const InputDecoration(labelText: 'Código de folio, ej. UNIX-…'),
          ),
          const SizedBox(height: 12),
          FilledButton(onPressed: _busy ? null : _verify, child: const Text('Verificar')),
          if (_busy) const LinearProgressIndicator(),
          if (_message != null) Card(child: ListTile(
            leading: const Icon(Icons.info_outline), title: Text(_message!),
          )),
          if (_result case final result?) _FolioCard(folio: result, showMember: true),
        ],
    );
    if (widget.embedded) return content;
    return PortalScaffold(title: 'Verificar folios', showDataNotice: false, child: content);
  }
}

class _FolioCard extends StatelessWidget {
  const _FolioCard({required this.folio, this.showMember = false});

  final Map folio;
  final bool showMember;

  @override
  Widget build(BuildContext context) {
    final code = '${folio['codigo']}';
    final state = '${folio['estado_actual'] ?? (folio['valido'] == true ? 'válido' : 'inválido')}';
    final label = state.isEmpty ? 'Estado no disponible' : state.replaceAll('_', ' ');
    final theme = Theme.of(context);
    final color = switch (state.toLowerCase()) {
      'revocado' || 'ausente' || 'inválido' => theme.colorScheme.error,
      'asistido' || 'terminado' || 'válido' => Colors.green,
      'cancelada' || 'cancelado' => theme.colorScheme.outline,
      'participando' || 'cursando' => theme.colorScheme.tertiary,
      _ => theme.colorScheme.primary,
    };
    final dates = MaterialLocalizations.of(context);
    final issued = DateTime.tryParse('${folio['emitido_at']}');
    final revoked = DateTime.tryParse('${folio['revocado_at']}');

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Chip(label: Text(switch (folio['tipo_folio']) {
              'evento_padre' => 'Evento Padre',
              'cinco_exposiciones' => 'Logro',
              _ => 'Actividad',
            })),
            Text(label[0].toUpperCase() + label.substring(1),
                style: theme.textTheme.titleLarge?.copyWith(color: color)),
            Row(children: [
              Expanded(child: SelectableText(code, style: const TextStyle(fontFamily: 'monospace'))),
              IconButton(
                tooltip: 'Copiar código',
                icon: const Icon(Icons.copy),
                onPressed: () async {
                  await Clipboard.setData(ClipboardData(text: code));
                  if (context.mounted) notice(context, 'Código copiado.');
                },
              ),
            ]),
            if (showMember) ...[
              Text('${folio['nombre_miembro'] ?? ''}', style: theme.textTheme.titleMedium),
              Text('${folio['numero_control'] ?? 'Sin número de control'}',
                  style: const TextStyle(fontWeight: FontWeight.bold)),
              Text('${folio['rol_miembro'] ?? ''}'),
            ],
            if (folio['evento_titulo'] != null) Text('${folio['evento_titulo']}'),
            if (folio['actividad_titulo'] != null) Text('${folio['actividad_titulo']}'),
            if (issued != null) Text('Emitido el ${dates.formatShortDate(issued.toLocal())}'),
            if (revoked != null || folio['motivo_revocacion'] != null)
              Text([
                if (revoked != null) 'Revocado el ${dates.formatShortDate(revoked.toLocal())}',
                if (folio['motivo_revocacion'] != null) '${folio['motivo_revocacion']}',
              ].join('\n'), style: TextStyle(color: theme.colorScheme.error)),
          ],
        ),
      ),
    );
  }
}
