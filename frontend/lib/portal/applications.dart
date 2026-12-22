import 'package:flutter/material.dart';
import '../theme/unix_theme.dart';
import 'api.dart';
import 'courses.dart' show requiredText;
import 'ui.dart';
import 'speaker_invitations.dart';

String applicationStatus(dynamic value) {
  final state = value?.toString().toLowerCase() ?? '';
  return switch (state) {
    'pendiente' => 'Pendiente',
    'aprobada' => 'Aprobada',
    'rechazada' => 'Rechazada',
    _ => state,
  };
}

class SpeakerCapacity extends StatelessWidget {
  final dynamic maximum, approved, available;
  const SpeakerCapacity({
    super.key, required this.maximum, required this.approved,
    required this.available,
  });

  int _number(dynamic value) => int.tryParse('$value') ?? 0;

  @override
  Widget build(BuildContext context) {
    final max = _number(maximum);
    final used = _number(approved);
    final free = available == null ? (max - used).clamp(0, max) : _number(available);
    return panel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Text('Cupo de expositores', style: TextStyle(fontWeight: FontWeight.bold)),
          const SizedBox(height: 8),
          Text('$used / $max aceptados · $free cupos disponibles'),
          const SizedBox(height: 10),
          if (max > 0)
            LinearProgressIndicator(value: (used / max).clamp(0.0, 1.0).toDouble()),
        ],
      ),
    );
  }
}

class ApplicationDialog extends StatefulWidget {
  const ApplicationDialog({super.key, this.title = 'Quiero ser Expositor',
    this.submitLabel = 'Enviar solicitud'});

  final String title;
  final String submitLabel;
  @override
  State<ApplicationDialog> createState() => _ApplicationDialogState();
}

class _ApplicationDialogState extends State<ApplicationDialog> {
  final _key = GlobalKey<FormState>();
  final _topic = TextEditingController();
  final _objective = TextEditingController();
  final _experience = TextEditingController();

  @override
  void dispose() {
    _topic.dispose();
    _objective.dispose();
    _experience.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: Text(widget.title),
    content: SizedBox(
      width: 560,
      child: SingleChildScrollView(
        child: Form(
          key: _key,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextFormField(
                controller: _topic,
                decoration: const InputDecoration(labelText: 'Tema propuesto'),
                validator: requiredText,
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _objective,
                maxLines: 4,
                decoration: const InputDecoration(labelText: 'Objetivo de la plática'),
                validator: requiredText,
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _experience,
                maxLines: 3,
                decoration: const InputDecoration(labelText: 'Experiencia (opcional)'),
              ),
            ],
          ),
        ),
      ),
    ),
    actions: [
      TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancelar')),
      FilledButton(
        onPressed: () {
          if (_key.currentState!.validate()) {
            Navigator.pop(context, {
              'tema_propuesto': _topic.text.trim(),
              'objetivo_platica': _objective.text.trim(),
              'experiencia': _experience.text.trim(),
            });
          }
        },
        child: Text(widget.submitLabel),
      ),
    ],
  );
}

class _SpeakerCandidateDialog extends StatefulWidget {
  const _SpeakerCandidateDialog({required this.activityId});
  final String activityId;

  @override
  State<_SpeakerCandidateDialog> createState() => _SpeakerCandidateDialogState();
}

class _SpeakerCandidateDialogState extends State<_SpeakerCandidateDialog> {
  String _query = '';
  String _role = 'todos';
  late Future<List<Map<String, dynamic>>> _results;

  @override
  void initState() {
    super.initState();
    _results = _search();
  }

  Future<List<Map<String, dynamic>>> _search() async => records(
    await PortalApi.adminRequest(
      '/actividades/${widget.activityId}/candidatos-expositor/',
      query: {'q': _query.trim(), 'rol': _role, 'limit': '30'},
    ),
  );

  void _reload() => setState(() => _results = _search());

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Asignar expositor'),
    content: SizedBox(
      width: 520,
      height: 400,
      child: Column(
        children: [
          TextField(
            onChanged: (value) => _query = value,
            onSubmitted: (_) => _reload(),
            decoration: InputDecoration(
              labelText: 'Nombre, correo o número de control',
              suffixIcon: IconButton(
                onPressed: _reload,
                icon: const Icon(Icons.search),
                tooltip: 'Buscar',
              ),
            ),
          ),
          DropdownButton<String>(
            value: _role,
            items: const [
              DropdownMenuItem(value: 'todos', child: Text('Todos')),
              DropdownMenuItem(value: 'alumno', child: Text('Alumno')),
              DropdownMenuItem(value: 'externo', child: Text('Externo')),
            ],
            onChanged: (role) {
              if (role == null) return;
              _role = role;
              _reload();
            },
          ),
          Expanded(
            child: FutureBuilder<List<Map<String, dynamic>>>(
              future: _results,
              builder: (context, snapshot) {
                if (snapshot.connectionState != ConnectionState.done) {
                  return const Center(child: CircularProgressIndicator());
                }
                if (snapshot.hasError) {
                  return errorPanel(errorText(snapshot.error!), _reload);
                }
                final candidates = snapshot.data ?? [];
                if (candidates.isEmpty) return emptyPanel('No hay candidatos.');
                return ListView.builder(
                  itemCount: candidates.length,
                  itemBuilder: (_, index) {
                    final candidate = candidates[index];
                    final id = int.tryParse('${candidate['usuario_id']}');
                    final assigned = candidate['ya_es_expositor'] == true;
                    return ListTile(
                      title: Text('${candidate['nombre_completo'] ?? ''}'),
                      subtitle: Text('${candidate['rol'] ?? ''} · ${candidate['numero_control'] ?? ''}'),
                      trailing: assigned ? const Text('Ya asignado') : null,
                      onTap: assigned || id == null ? null : () => Navigator.pop(context, id),
                    );
                  },
                );
              },
            ),
          ),
        ],
      ),
    ),
    actions: [
      TextButton(onPressed: () => Navigator.pop(context), child: const Text('Volver')),
    ],
  );
}

class EventApplications extends StatefulWidget {
  final Map<String, dynamic> event;
  const EventApplications({super.key, required this.event});
  @override
  State<EventApplications> createState() => _EventApplicationsState();
}

class _EventApplicationsState extends State<EventApplications> {
  Map<String, dynamic>? _response;
  String _state = 'pendiente';
  String _query = '';
  bool _loading = true, _busy = false;
  String? _error;
  int _revision = 0;
  final _search = TextEditingController();

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final revision = ++_revision;
    setState(() { _loading = true; _error = null; });
    try {
      final data = await PortalApi.activityApplications(
        widget.event['id'], state: _state, query: _query,
      );
      if (mounted && revision == _revision) {
        setState(() => _response = data);
      }
    } catch (e) {
      if (mounted && revision == _revision) setState(() => _error = errorText(e));
    } finally {
      if (mounted && revision == _revision) setState(() => _loading = false);
    }
  }

  bool get _canAssign {
    final type = PortalApi.apiType(widget.event['tipo']);
    final state = (_response?['actividad_estado'] ?? widget.event['estado'])
        .toString().toLowerCase();
    return !_busy &&
        !_loading &&
        _error == null &&
        widget.event['solo_lectura'] != true &&
        !['finalizado', 'finalizada', 'cancelado', 'cancelada'].contains(state) &&
        (type == 'foro' || type == 'taller') &&
        (int.tryParse('${_response?['cupos_disponibles']}') ?? 0) > 0;
  }

  Future<void> _assignSpeaker() async {
    final activityId = widget.event['id'];
    if (activityId == null || !_canAssign) return;

    final userId = await showDialog<int>(
      context: context,
      builder: (_) => _SpeakerCandidateDialog(activityId: '$activityId'),
    );
    if (!mounted || userId == null || !_canAssign) return;

    setState(() => _busy = true);
    try {
      final result = await PortalApi.adminRequest(
        '/actividades/$activityId/expositores/',
        method: 'POST',
        data: {'usuario_id': userId},
      );
      if (!mounted) return;
      await _load();
      if (mounted) {
        notice(context, result is Map
            ? result['mensaje']?.toString() ?? 'Expositor asignado.'
            : 'Expositor asignado.');
      }
    } catch (e) {
      if (mounted) {
        notice(context, errorText(e));
        await _load();
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _review(Object id, String action) async {
    if (_busy || _loading || widget.event['solo_lectura'] == true) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(action == 'aprobar' ? 'Aprobar solicitud' : 'Rechazar solicitud'),
        content: const Text('¿Confirmas esta decisión?'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancelar')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Confirmar')),
        ],
      ),
    );
    if (confirmed != true || !mounted || _busy || _loading) return;
    setState(() => _busy = true);
    try {
      final result = await PortalApi.reviewApplication(id, action);
      if (!mounted) return;
      final autoRejected = result['auto_rechazadas'];
      final rejectedCount = autoRejected is List ? autoRejected.length : int.tryParse('$autoRejected') ?? 0;
      final closed = result['actividad_estado']?.toString().toLowerCase() == 'borrador' &&
          result['cupos_disponibles'] == 0;
      await _load();
      if (mounted) notice(context, closed
          ? 'Cupo completo. Actividad en borrador. $rejectedCount solicitudes rechazadas automáticamente.'
          : 'Solicitud actualizada.');
    } catch (e) {
      if (mounted) {
        notice(context, errorText(e));
        await _load();
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    final d = _response;
    final counts = d?['contadores'] as Map? ?? {};
    final results = records(d?['solicitudes'] ?? []);
    final state = (d?['actividad_estado'] ?? widget.event['estado']).toString().toLowerCase();
    final historical = widget.event['solo_lectura'] == true ||
        ['finalizado', 'finalizada', 'cancelado', 'cancelada'].contains(state);
    final canAct = !_busy && !_loading && _error == null && !historical;
    return PortalScaffold(
      showDataNotice: false,
      title: 'Solicitudes · ${d?['actividad_titulo'] ?? widget.event['titulo']}',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          heading('Solicitudes de expositores'),
          if (d != null) ...[
            SpeakerCapacity(maximum: d['cupo_expositores_max'],
              approved: d['expositores_aprobados'], available: d['cupos_disponibles']),
            const SizedBox(height: 16),
            Text('Estado: $state'),
            if (widget.event['id'] != null &&
                ['foro', 'taller'].contains(PortalApi.apiType(widget.event['tipo'])))
              Align(
                alignment: Alignment.centerLeft,
                child: OutlinedButton.icon(
                  onPressed: _busy ? null : () async {
                    await Navigator.of(context).push(MaterialPageRoute<void>(
                      builder: (_) => SpeakerInvitationManager(
                        activityId: '${widget.event['id']}',
                        canGenerate: !historical && state == 'reclutando',
                      ),
                    ));
                    if (mounted) await _load();
                  },
                  icon: const Icon(Icons.link),
                  label: const Text('Invitaciones de expositores'),
                ),
              ),
            if (_canAssign)
              Align(
                alignment: Alignment.centerLeft,
                child: OutlinedButton.icon(
                  onPressed: _assignSpeaker,
                  icon: const Icon(Icons.person_add_alt_1),
                  label: const Text('Asignar expositor'),
                ),
              ),
            const SizedBox(height: 12),
          ],
          TextField(
            controller: _search,
            enabled: !_busy,
            onSubmitted: (v) { _query = v.trim(); _load(); },
            decoration: InputDecoration(
              hintText: 'Buscar solicitante por nombre, correo o ID',
              prefixIcon: const Icon(Icons.search),
              suffixIcon: IconButton(
                tooltip: 'Buscar',
                onPressed: _busy ? null : () { _query = _search.text.trim(); _load(); },
                icon: const Icon(Icons.arrow_forward),
              ),
            ),
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            children: [
              for (final s in ['pendiente', 'aprobada', 'rechazada'])
                ChoiceChip(
                  label: Text('${applicationStatus(s)} (${counts[s] ?? 0})'),
                  selected: _state == s,
                  onSelected: _busy ? null : (_) {
                    setState(() => _state = s);
                    _load();
                  },
                ),
            ],
          ),
          const SizedBox(height: 16),
          if (_loading || _busy) const LinearProgressIndicator(),
          if (_error != null) errorPanel(_error!, _load),
          if (!_loading && _error == null && results.isEmpty)
            emptyPanel('No hay solicitudes con estos filtros.'),
          if (!_loading && _error == null)
            for (final s in results)
              Padding(
                padding: const EdgeInsets.only(bottom: 14),
                child: panel(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const CircleAvatar(child: Icon(Icons.person_outline)),
                          const SizedBox(width: 12),
                          Expanded(child: Text(
                            '${(s['solicitante'] as Map?)?['nombre_completo'] ?? 'Solicitante'}',
                            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 18),
                          )),
                          badge(applicationStatus(s['estado'])),
                        ],
                      ),
                      const SizedBox(height: 12),
                      muted('${(s['solicitante'] as Map?)?['rol'] ?? ''} · ${(s['solicitante'] as Map?)?['numero_control'] ?? ''}'),
                      const SizedBox(height: 12),
                      Text('${s['tema_propuesto'] ?? ''}', style: const TextStyle(fontWeight: FontWeight.bold)),
                      Text('${s['objetivo_platica'] ?? ''}'),
                      if ('${s['experiencia'] ?? ''}'.isNotEmpty)
                        Text('Experiencia: ${s['experiencia']}'),
                      const SizedBox(height: 12),
                      if (s['estado'] == 'pendiente' && s['solicitud_id'] != null)
                        Wrap(spacing: 12, children: [
                          OutlinedButton.icon(
                            onPressed: canAct && (d?['cupos_disponibles'] as num? ?? 0) > 0
                                ? () => _review(s['solicitud_id'], 'aprobar') : null,
                            icon: const Icon(Icons.check, color: Colors.green),
                            label: const Text('Aprobar'),
                          ),
                          OutlinedButton.icon(
                            onPressed: canAct ? () => _review(s['solicitud_id'], 'rechazar') : null,
                            icon: const Icon(Icons.close, color: Colors.red),
                            label: const Text('Rechazar'),
                          ),
                        ]),
                    ],
                  ),
                ),
              ),
        ],
      ),
    );
  }
}

class MyApplicationsPage extends StatefulWidget {
  const MyApplicationsPage({super.key});
  @override
  State<MyApplicationsPage> createState() => _MyApplicationsPageState();
}

class _MyApplicationsPageState extends State<MyApplicationsPage> {
  String? _state;
  List<Map<String, dynamic>> _items = [];
  bool _loading = true;
  String? _error;
  int _revision = 0;

  @override
  void initState() { super.initState(); _load(); }

  Future<void> _load() async {
    final revision = ++_revision;
    setState(() { _loading = true; _error = null; });
    try {
      final items = await PortalApi.myApplications(state: _state);
      if (mounted && revision == _revision) setState(() => _items = items);
    } catch (e) {
      if (mounted && revision == _revision) setState(() => _error = errorText(e));
    } finally {
      if (mounted && revision == _revision) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return PortalScaffold(
      showDataNotice: false,
      title: 'Mis solicitudes',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Wrap(spacing: 8, children: [
            for (final s in <String?>[null, 'pendiente', 'aprobada', 'rechazada'])
              ChoiceChip(
                label: Text(s == null ? 'Todas' : applicationStatus(s)),
                selected: _state == s,
                onSelected: (_) { setState(() => _state = s); _load(); },
              ),
            IconButton(onPressed: _load, icon: const Icon(Icons.refresh), tooltip: 'Actualizar'),
          ]),
          const SizedBox(height: 16),
          if (_loading) const LinearProgressIndicator()
          else if (_error != null) errorPanel(_error!, _load)
          else if (_items.isEmpty) emptyPanel('No tienes solicitudes con este estado.')
          else
            for (final s in _items)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: panel(child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(alignment: WrapAlignment.spaceBetween, spacing: 12, children: [
                      Text('${s['actividad_titulo'] ?? (s['actividad'] is Map ? s['actividad']['titulo'] : s['actividad']) ?? 'Actividad'}',
                        style: const TextStyle(fontWeight: FontWeight.bold)),
                      badge(applicationStatus(s['estado'])),
                    ]),
                    const SizedBox(height: 8),
                    Text('${s['tema_propuesto'] ?? ''}'),
                    muted('${s['objetivo_platica'] ?? ''}'),
                  ],
                )),
              ),
        ],
      ),
    );
  }
}