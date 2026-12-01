import 'package:flutter/material.dart';
import '../theme/unix_theme.dart';
import 'api.dart';
import 'ui.dart';
import 'courses.dart' show requiredText;

String eventDate(dynamic value) {
  final d = DateTime.tryParse('$value')?.toLocal();
  return d == null
      ? ''
      : '${d.day.toString().padLeft(2, '0')}/${d.month.toString().padLeft(2, '0')}/${d.year} · ${d.hour.toString().padLeft(2, '0')}:${d.minute.toString().padLeft(2, '0')}';
}

class PortalEvents extends StatefulWidget {
  final bool adminMode;
  final VoidCallback? onCreate;
  final String? type;

  const PortalEvents({
    super.key,
    this.onCreate,
    this.adminMode = false,
    this.type,
  });

  @override
  State<PortalEvents> createState() => _PortalEventsState();
}

class _PortalEventsState extends State<PortalEvents> {
  List<Map<String, dynamic>> _events = [];
  String _query = '';
  String _state = 'Todos';
  String _sort = 'Fecha (más reciente)';
  bool _loading = true;
  String? _error;

  bool get _isDark => Theme.of(context).brightness == Brightness.dark;
  Color get _background => _isDark ? const Color(0xFF06172B) : const Color(0xFFF4F7FB);
  Color get _cardBackground => _isDark ? const Color(0xFF0D2743) : Colors.white;
  Color get _borderColor => _isDark ? const Color(0xFF315779) : const Color(0xFFD2DDE8);
  Color get _textColor => _isDark ? Colors.white : const Color(0xFF172B43);
  Color get _muted => _isDark ? const Color(0xFFB3C5D9) : const Color(0xFF60758B);
  static const Color _orange = Color(0xFFFF941F);

  @override
  void initState() {
    super.initState();
    _load();
  }

  int _number(dynamic value) {
    if (value is num) return value.toInt();
    return int.tryParse('$value') ?? 0;
  }

  DateTime? _date(dynamic value) {
    return DateTime.tryParse('$value')?.toLocal();
  }

  String _monthName(int month) {
    const months = [
      'ene',
      'feb',
      'mar',
      'abr',
      'may',
      'jun',
      'jul',
      'ago',
      'sep',
      'oct',
      'nov',
      'dic',
    ];
    return months[month - 1];
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });

    try {
      final data = widget.adminMode
          ? await PortalApi.adminList(widget.type ?? 'Evento')
          : records(await PortalApi.request('eventos/'));
      if (mounted) {
        setState(() => _events = data);
      }
    } catch (e) {
      if (mounted) {
        setState(() => _error = errorText(e));
      }
    } finally {
      if (mounted) {
        setState(() => _loading = false);
      }
    }
  }

  Future<void> _editor([Map<String, dynamic>? event]) async {
    try {
      final detail = event == null ? null
          : await PortalApi.adminDetail(event['id'], event['tipo']);
      if (!mounted) return;
      await Navigator.push(context, MaterialPageRoute(
        builder: (_) => EventEditor(
          event: detail, defaultType: widget.type ?? 'Evento',
        ),
      ));
      if (mounted) await _load();
    } catch (e) {
      if (mounted) notice(context, errorText(e));
    }
  }

  Future<void> _deleteFromList(Map<String, dynamic> event) async {
    if (_loading || event['estado'] == 'Finalizado') return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Eliminar actividad'),
        content: Text('¿Eliminar "${event['titulo']}"?'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancelar')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Eliminar')),
        ],
      ),
    );
    if (!mounted || confirmed != true || _loading) return;
    setState(() => _loading = true);
    try {
      await PortalApi.deleteAdmin(event['id'], event['tipo']);
      if (mounted) await _load();
    } catch (e) {
      if (mounted) notice(context, errorText(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  List<Map<String, dynamic>> get _visibleEvents {
    final items = _events.where((event) {
      final status = '${event['estado']}';
      final title = '${event['titulo']}'.toLowerCase();

      return (widget.adminMode || status != 'Borrador') &&
          (widget.type == null || event['tipo'] == widget.type) &&
          (_state == 'Todos' || status == _state) &&
          title.contains(_query);
    }).toList();

    items.sort((a, b) {
      final dateA = _date(a['fecha']);
      final dateB = _date(b['fecha']);

      if (dateA == null && dateB == null) return 0;
      if (dateA == null) return 1;
      if (dateB == null) return -1;

      return _sort == 'Fecha (más reciente)'
          ? dateB.compareTo(dateA)
          : dateA.compareTo(dateB);
    });

    return items;
  }

  Widget _statCard({
    required String title,
    required int value,
    required String subtitle,
    required IconData icon,
    required Color color,
  }) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.10),
        border: Border.all(color: color.withValues(alpha: 0.55)),
        borderRadius: BorderRadius.circular(16),
      ),
      child: Row(
        children: [
          Container(
            width: 46,
            height: 46,
            decoration: BoxDecoration(
              color: color.withValues(alpha: 0.18),
              shape: BoxShape.circle,
            ),
            child: Icon(icon, color: color, size: 25),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: TextStyle(
                    color: _textColor,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                Text(
                  '$value',
                  style: TextStyle(
                    color: _textColor,
                    fontSize: 26,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                Text(
                  subtitle,
                  style: TextStyle(color: _muted, fontSize: 12),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _metadata(IconData icon, String text) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, color: _muted, size: 17),
        const SizedBox(width: 6),
        Text(text, style: TextStyle(color: _textColor, fontSize: 13)),
      ],
    );
  }

  Widget _eventCard(Map<String, dynamic> event) {
    final title = '${event['titulo'] ?? 'Taller'}';
    final status = '${event['estado'] ?? 'Sin estado'}';
    final description = '${event['descripcion'] ?? ''}';
    final enrolled = _number(event['inscritos']);
    final capacity = _number(event['cupo']);
    final available = _number(event['disponibles']);
    final unlimited = event['cupo_ilimitado'] == true;
    final date = _date(event['fecha']);

    final progress = unlimited || capacity <= 0
        ? 0.0
        : (enrolled / capacity).clamp(0.0, 1.0).toDouble();

    final statusColor = switch (status) {
      'Publicado' => const Color(0xFF28B77A),
      'Reclutando' => _orange,
      'Finalizado' => const Color(0xFF8798AC),
      'Borrador' => const Color(0xFF8798AC),
      _ => UnixColors.link,
    };

    final details = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 10,
          runSpacing: 8,
          children: [
            Text(
              title,
              style: TextStyle(
                color: _textColor,
                fontSize: 20,
                fontWeight: FontWeight.bold,
              ),
            ),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 5),
              decoration: BoxDecoration(
                color: statusColor.withValues(alpha: 0.18),
                borderRadius: BorderRadius.circular(20),
              ),
              child: Text(
                status,
                style: TextStyle(
                  color: statusColor,
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
          ],
        ),
        if (description.trim().isNotEmpty) ...[
          const SizedBox(height: 7),
          Text(
            description,
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(color: _textColor, fontSize: 14),
          ),
        ],
        const SizedBox(height: 12),
        Wrap(
          spacing: 18,
          runSpacing: 9,
          children: [
            if (date != null)
              _metadata(
                Icons.calendar_today_outlined,
                '${date.day.toString().padLeft(2, '0')} '
                '${_monthName(date.month)} ${date.year}',
              ),
            if (date != null)
              _metadata(
                Icons.access_time,
                '${date.hour.toString().padLeft(2, '0')}:'
                '${date.minute.toString().padLeft(2, '0')}',
              ),
            if ('${event['lugar'] ?? ''}'.trim().isNotEmpty)
              _metadata(Icons.location_on_outlined, '${event['lugar']}'),
          ],
        ),
        const SizedBox(height: 14),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            FilledButton.icon(
              style: FilledButton.styleFrom(
                backgroundColor: _orange,
                foregroundColor: Colors.black,
              ),
              onPressed: () async {
                await Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (_) => EventDetail(
                      id: event['id'],
                      type: event['tipo'],
                      adminMode: widget.adminMode,
                    ),
                  ),
                );

                if (mounted) await _load();
              },
              icon: const Icon(Icons.visibility_outlined, size: 18),
              label: Text(
                'Ver ${event['tipo'] == 'Exposición' ? 'foro' : event['tipo'].toString().toLowerCase()}',
              ),
            ),
            if (widget.adminMode)
              OutlinedButton.icon(
                style: OutlinedButton.styleFrom(
                  foregroundColor: _orange,
                  side: const BorderSide(color: _orange),
                ),
                onPressed: status == 'Finalizado' ? null : () => _editor(event),
                icon: const Icon(Icons.edit_outlined, size: 18),
                label: const Text('Editar'),
              ),
            if (widget.adminMode && event['permite_solicitudes'] == true)
              Tooltip(
                message: 'Solicitudes pendientes de integración',
                child: OutlinedButton.icon(
                  onPressed: null,
                  icon: Icon(Icons.people_outline),
                  label: Text('Solicitudes'),
                ),
              ),
            if (widget.adminMode)
              OutlinedButton.icon(
                onPressed: _loading || status == 'Finalizado' ? null : () => _deleteFromList(event),
                style: OutlinedButton.styleFrom(foregroundColor: Colors.red,
                  side: const BorderSide(color: Colors.red)),
                icon: const Icon(Icons.delete_outline),
                label: const Text('Eliminar'),
              ),
          ],
        ),
      ],
    );

    final enrollment = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          event['tipo'] == 'Evento' && widget.adminMode || unlimited ? '$enrolled inscritos' : '$enrolled / $capacity inscritos',
          style: TextStyle(
            color: _textColor,
            fontWeight: FontWeight.w600,
          ),
        ),
        const SizedBox(height: 10),
        if (!unlimited && capacity > 0)
          ClipRRect(
            borderRadius: BorderRadius.circular(20),
            child: LinearProgressIndicator(
              minHeight: 10,
              value: progress,
              backgroundColor: const Color(0xFF344D6B),
              valueColor: AlwaysStoppedAnimation<Color>(
                progress >= 1 ? Colors.redAccent : const Color(0xFF52E5B0),
              ),
            ),
          ),
        const SizedBox(height: 10),
        Text(
          event['tipo'] == 'Evento' && widget.adminMode
              ? '${event['total_subeventos'] ?? 0} subeventos'
              : unlimited ? 'Cupo ilimitado' : '$available lugares disponibles',
          style: TextStyle(color: _muted, fontSize: 13),
        ),
        if (!unlimited && capacity > 0) ...[
          const SizedBox(height: 4),
          Text(
            '${(progress * 100).round()}% ocupado',
            style: TextStyle(color: _muted, fontSize: 12),
          ),
        ],
      ],
    );

    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: _cardBackground,
        border: Border.all(color: _borderColor),
        borderRadius: BorderRadius.circular(18),
      ),
      child: LayoutBuilder(
        builder: (context, constraints) {
          final compact = constraints.maxWidth < 700;

          return Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                width: 58,
                height: 58,
                decoration: BoxDecoration(
                  color: const Color(0xFF163B60),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: const Icon(
                  Icons.school_outlined,
                  color: Color(0xFF55B8FF),
                  size: 32,
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: compact
                    ? Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          details,
                          const SizedBox(height: 18),
                          enrollment,
                        ],
                      )
                    : Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(flex: 3, child: details),
                          const SizedBox(width: 24),
                          Expanded(flex: 2, child: enrollment),
                        ],
                      ),
              ),
            ],
          );
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    final items = _visibleEvents;
    final events = _events.where(
      (event) => widget.type == null || event['tipo'] == widget.type,
    );

    final total = events.length;
    final published = events.where((e) => e['estado'] == 'Publicado').length;
    final recruiting = events.where((e) => e['estado'] == 'Reclutando').length;
    final enrolled = events.fold<int>(
      0,
      (sum, event) => sum + _number(event['inscritos']),
    );

    final filters = [
      'Todos',
      if (widget.adminMode) 'Borrador',
      if (!widget.adminMode || widget.type != 'Evento') 'Reclutando',
      'Publicado',
      'Finalizado',
    ];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (!widget.adminMode) portalDataNotice(),
        Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 16,
          runSpacing: 12,
          children: [
            heading(
              widget.type == 'Exposición'
                  ? 'Foros'
                  : widget.type == 'Taller'
                  ? 'Talleres y solicitudes'
                  : 'Eventos',
            ),
            if (widget.adminMode)
              FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: _orange,
                  foregroundColor: Colors.black,
                ),
                onPressed: widget.onCreate ?? () => _editor(),
                icon: const Icon(Icons.add),
                label: Text('Crear ${widget.type == 'Exposición' ? 'foro' : (widget.type ?? 'Evento').toLowerCase()}'),
              ),
          ],
        ),
        const SizedBox(height: 18),
        LayoutBuilder(
          builder: (context, constraints) {
            final columns = constraints.maxWidth >= 1050
                ? 4
                : constraints.maxWidth >= 650
                ? 2
                : 1;

            const spacing = 12.0;
            final cardWidth =
                (constraints.maxWidth - spacing * (columns - 1)) / columns;

            return Wrap(
              spacing: spacing,
              runSpacing: spacing,
              children: [
                SizedBox(
                  width: cardWidth,
                  child: _statCard(
                    title: widget.type == 'Evento' ? 'Total de eventos' : widget.type == 'Exposición' ? 'Total de foros' : 'Total de talleres',
                    value: total,
                    subtitle: 'Registrados en el sistema',
                    icon: Icons.school_outlined,
                    color: const Color(0xFF55B8FF),
                  ),
                ),
                SizedBox(
                  width: cardWidth,
                  child: _statCard(
                    title: 'Publicados',
                    value: published,
                    subtitle: 'Disponibles para inscripción',
                    icon: Icons.check_circle_outline,
                    color: const Color(0xFF52D6A1),
                  ),
                ),
                SizedBox(
                  width: cardWidth,
                  child: _statCard(
                    title: 'Reclutando',
                    value: recruiting,
                    subtitle: 'Solicitudes abiertas',
                    icon: Icons.people_outline,
                    color: _orange,
                  ),
                ),
                SizedBox(
                  width: cardWidth,
                  child: _statCard(
                    title: 'Inscritos',
                    value: enrolled,
                    subtitle: 'En las actividades listadas',
                    icon: Icons.group_outlined,
                    color: const Color(0xFFB49AFF),
                  ),
                ),
              ],
            );
          },
        ),
        const SizedBox(height: 18),
        LayoutBuilder(
          builder: (context, constraints) {
            final compact = constraints.maxWidth < 760;

            final search = TextField(
              onChanged: (value) {
                setState(() => _query = value.trim().toLowerCase());
              },
              style: TextStyle(color: _textColor),
              decoration: InputDecoration(
                hintText: 'Buscar por nombre del taller...',
                hintStyle: TextStyle(color: _muted),
                prefixIcon: Icon(Icons.search, color: _muted),
                filled: true,
                fillColor: _background,
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(13),
                  borderSide: BorderSide(color: _borderColor),
                ),
                enabledBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(13),
                  borderSide: BorderSide(color: _borderColor),
                ),
              ),
            );

            final sort = Container(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              decoration: BoxDecoration(
                color: _background,
                border: Border.all(color: _borderColor),
                borderRadius: BorderRadius.circular(13),
              ),
              child: DropdownButtonHideUnderline(
                child: DropdownButton<String>(
                  value: _sort,
                  dropdownColor: _cardBackground,
                  style: TextStyle(color: _textColor),
                  iconEnabledColor: _muted,
                  items: const [
                    DropdownMenuItem(
                      value: 'Fecha (más reciente)',
                      child: Text('Fecha (más reciente)'),
                    ),
                    DropdownMenuItem(
                      value: 'Fecha (más antigua)',
                      child: Text('Fecha (más antigua)'),
                    ),
                  ],
                  onChanged: (value) {
                    if (value != null) setState(() => _sort = value);
                  },
                ),
              ),
            );

            return compact
                ? Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [search, const SizedBox(height: 10), sort],
                  )
                : Row(
                    children: [
                      Expanded(child: search),
                      const SizedBox(width: 12),
                      sort,
                    ],
                  );
          },
        ),
        const SizedBox(height: 14),
        Wrap(
          spacing: 10,
          runSpacing: 8,
          children: [
            for (final status in filters)
              ChoiceChip(
                label: Text(
                  status == 'Todos'
                      ? '$status (${_events.length})'
                      : '$status (${_events.where((e) => e['estado'] == status).length})',
                ),
                selected: _state == status,
                selectedColor: _orange,
                backgroundColor: _isDark ? _background : Colors.white,
                labelStyle: TextStyle(
                  color: _state == status ? Colors.black : _textColor,
                  fontWeight: FontWeight.w600,
                ),
                side: BorderSide(color: _borderColor),
                onSelected: (_) => setState(() => _state = status),
              ),
          ],
        ),
        const SizedBox(height: 18),
        if (_loading) const LinearProgressIndicator(),
        if (_error != null) errorPanel(_error!, _load),
        if (!_loading && _error == null && items.isEmpty)
          emptyPanel('No hay actividades que coincidan con los filtros.'),
        for (final event in items) _eventCard(event),
      ],
    );
  }
}

class EventDetail extends StatefulWidget {
  final Object id;
  final String? type;
  final bool adminMode;

  const EventDetail({super.key, required this.id, this.type, this.adminMode = false});

  @override
  State<EventDetail> createState() => _EventDetailState();
}

class _EventDetailState extends State<EventDetail> {
  Map<String, dynamic>? _event;

  String? _error;

  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  // TIPO DE ACTIVIDAD

  String _activityLabel(dynamic type) {
    return switch (type.toString().trim().toLowerCase()) {
      'taller' => 'taller',
      'exposición' || 'exposicion' || 'foro' => 'foro',
      'curso' => 'curso',
      _ => 'evento',
    };
  }

  // CARGAR INFORMACIÓN

  Future<void> _load() async {
    try {
      final data = Map<String, dynamic>.from(
        widget.adminMode
            ? await PortalApi.adminDetail(widget.id, widget.type ?? 'Evento')
            : await PortalApi.request('eventos/${widget.id}/'),
      );

      if (mounted) {
        setState(() {
          _event = data;
          _error = null;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() => _error = errorText(e));
      }
    }
  }

  // REGISTRAR O CANCELAR ASISTENCIA

  Future<void> _attend() async {
    if (widget.adminMode || _busy || _event == null) return;

    setState(() => _busy = true);

    try {
      await PortalApi.request(
        'eventos/${widget.id}/asistencia/',
        method: _event!['inscrito'] == true ? 'DELETE' : 'POST',
      );

      if (mounted) await _load();
    } catch (e) {
      if (mounted) {
        notice(context, errorText(e));
        await _load();
      }
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  // ENVIAR SOLICITUD

  Future<void> _apply() async {
    if (widget.adminMode || _busy || _event == null) return;

    final data = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (_) => const ApplicationDialog(),
    );

    if (data == null || !mounted || _busy || widget.adminMode) {
      return;
    }

    setState(() => _busy = true);

    try {
      await PortalApi.request(
        'eventos/${widget.id}/solicitudes/',
        method: 'POST',
        data: data,
      );

      if (mounted) {
        await _load();
      }

      if (mounted) {
        notice(context, 'Tu solicitud está pendiente de revisión.');
      }
    } catch (e) {
      if (mounted) {
        notice(context, errorText(e));
        await _load();
      }
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  // ELIMINAR ACTIVIDAD

  Future<void> _deleteActivity() async {
    if (_busy || _event == null || !widget.adminMode) {
      return;
    }

    final event = _event!;
    final tipo = _activityLabel(event['tipo']);

    final confirmed = await showDialog<bool>(
      context: context,

      builder: (dialogContext) => AlertDialog(
        title: Text('Eliminar $tipo'),

        content: Text(
          '¿Seguro que deseas eliminar el $tipo '
          '"${event['titulo']}"? '
          'Esta acción no se puede deshacer.',
        ),

        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),

            child: const Text('Cancelar'),
          ),

          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: Colors.red,
              foregroundColor: Colors.white,
            ),

            onPressed: () => Navigator.pop(dialogContext, true),

            child: const Text('Eliminar'),
          ),
        ],
      ),
    );

    if (confirmed != true || !mounted || _busy) {
      return;
    }

    setState(() => _busy = true);

    try {
      await PortalApi.deleteAdmin(event['id'], event['tipo']);

      if (mounted) {
        Navigator.pop(context);
      }
    } catch (error) {
      if (mounted) {
        notice(context, errorText(error));
      }
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  Future<void> _openSubevent(int index) async {
    if (_event == null || _busy) return;

    final subevents = records(
      _event!['subeventos'] ?? [],
    );

    final sub = subevents[index];

    final tipo = _activityLabel(sub['tipo']);

    final cupo =
        int.tryParse(
          '${sub['cupo'] ?? sub['cupo_maximo'] ?? 30}',
        ) ??
        30;

    final inscritos =
        int.tryParse('${sub['inscritos'] ?? 0}') ?? 0;

    final ilimitado = sub['cupo_ilimitado'] == true;

    final encargados = records(
      sub['encargados'] ?? [],
    );

    final disponibles =
        (cupo - inscritos).clamp(0, cupo);

    final accion = await Navigator.push<String>(
      context,
      MaterialPageRoute(
        builder: (pageContext) => PortalScaffold(
          showDataNotice: !widget.adminMode,
          title: 'Subevento · ${sub['titulo']}',

          child: panel(
            child: Column(
              crossAxisAlignment:
                  CrossAxisAlignment.stretch,

              children: [
                // NOMBRE Y ESTADO

                Wrap(
                  alignment: WrapAlignment.spaceBetween,

                  children: [
                    heading('${sub['titulo']}'),

                    badge(
                      '${sub['estado'] ?? 'Borrador'}',
                    ),
                  ],
                ),

                Text('${sub['descripcion'] ?? ''}'),

                const SizedBox(height: 24),

                // INFORMACIÓN GENERAL

                Wrap(
                  spacing: 24,
                  runSpacing: 14,

                  children: [
                    Text(
                      'Tipo: ${tipo[0].toUpperCase()}'
                      '${tipo.substring(1)}',
                    ),

                    Text(
                      '📅 ${eventDate(sub['fecha'] ?? _event!['fecha'])}',
                    ),

                    Text(
                      'Lugar: ${sub['lugar'] ?? 'Sin asignar'}',
                    ),

                    Text(
                      ilimitado
                          ? 'Cupo: ilimitado'
                          : 'Cupo: $cupo personas',
                    ),
                  ],
                ),

                const SizedBox(height: 22),

                // INSCRITOS

                Text(
                  ilimitado
                      ? '$inscritos inscritos · Cupo ilimitado'
                      : '$inscritos inscritos · '
                          '$disponibles lugares disponibles',
                ),

                const SizedBox(height: 10),

                if (!ilimitado && cupo > 0)
                  LinearProgressIndicator(
                    value: (inscritos / cupo)
                        .clamp(0.0, 1.0)
                        .toDouble(),

                    color: disponibles == 0
                        ? Colors.red
                        : UnixColors.link,
                  ),

                const SizedBox(height: 24),

                // ENCARGADOS

                const Text(
                  'Encargados',

                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                  ),
                ),

                const SizedBox(height: 10),

                if (encargados.isEmpty)
                  muted('Sin encargados asignados.'),

                Wrap(
                  spacing: 8,
                  runSpacing: 8,

                  children: [
                    for (final encargado in encargados)
                      Chip(
                        avatar: const Icon(
                          Icons.person_outline,
                          size: 18,
                        ),

                        label: Text(
                          '${encargado['nombre'] ?? encargado['nombre_completo'] ?? ''}',
                        ),
                      ),
                  ],
                ),

                const SizedBox(height: 24),

                // BOTONES DE ADMINISTRACIÓN

                if (widget.adminMode && sub['estado'] != 'Finalizado' && _event?['estado'] != 'Finalizado')
                  Wrap(
                    spacing: 12,
                    runSpacing: 12,

                    children: [
                      OutlinedButton.icon(
                        onPressed: () {
                          Navigator.pop(
                            pageContext,
                            'editar',
                          );
                        },

                        icon: const Icon(
                          Icons.edit_outlined,
                        ),

                        label: const Text('Editar'),
                      ),

                      OutlinedButton.icon(
                        style: OutlinedButton.styleFrom(
                          foregroundColor: Colors.red,

                          side: const BorderSide(
                            color: Colors.red,
                          ),
                        ),

                        onPressed: () {
                          Navigator.pop(
                            pageContext,
                            'eliminar',
                          );
                        },

                        icon: const Icon(
                          Icons.delete_outline,
                        ),

                        label: const Text('Eliminar'),
                      ),
                    ],
                  ),
              ],
            ),
          ),
        ),
      ),
    );

    if (!mounted || !widget.adminMode) return;

    // EDITAR SUBEVENTO

    if (accion == 'editar') {
      final result =
          await Navigator.push<Map<String, dynamic>>(
        context,

        MaterialPageRoute(
          builder: (_) => EventEditor(
            event: sub,
            isSubevent: true,
            initialDate: DateTime.tryParse(
              '${_event!['fecha']}',
            )?.toLocal(),

            initialPlace:
                '${_event!['lugar'] ?? ''}',
          ),
        ),
      );

      if (result == null || !mounted) return;

      await _saveSubeventChange(sub, result);
    }

    // ELIMINAR SUBEVENTO

    if (accion == 'eliminar') {
      final confirmed = await showDialog<bool>(
        context: context,

        builder: (dialogContext) => AlertDialog(
          title: Text('Eliminar $tipo'),

          content: Text(
            '¿Seguro que deseas eliminar '
            '"${sub['titulo']}"? '
            'Esta acción no se puede deshacer.',
          ),

          actions: [
            TextButton(
              onPressed: () => Navigator.pop(
                dialogContext,
                false,
              ),

              child: const Text('Cancelar'),
            ),

            FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: Colors.red,
                foregroundColor: Colors.white,
              ),

              onPressed: () => Navigator.pop(
                dialogContext,
                true,
              ),

              child: const Text('Eliminar'),
            ),
          ],
        ),
      );

      if (confirmed != true || !mounted) return;

      await _saveSubeventChange(sub, null);
    }
  }

  Future<void> _saveSubeventChange(
    Map<String, dynamic> sub, Map<String, dynamic>? result,
  ) async {
    if (_busy || !widget.adminMode) return;
    setState(() => _busy = true);
    try {
      if (result == null) {
        await PortalApi.deleteAdmin(sub['id'], sub['tipo']);
      } else {
        await PortalApi.saveSubevent(widget.id, result, id: sub['id']);
      }
      if (mounted) await _load();
    } catch (e) {
      if (mounted) notice(context, errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  // DISEÑO DE LA VENTANA

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    final e = _event;

    if (e == null || _error != null) {
      return PortalScaffold(
        showDataNotice: !widget.adminMode,
        title: 'Actividad',

        child: _error != null
            ? errorPanel(_error!, _load)
            : const Center(child: CircularProgressIndicator()),
      );
    }

    final tipo = _activityLabel(e['tipo']);

    final date = DateTime.tryParse('${e['fecha']}')?.toLocal();

    final open =
        ['Reclutando', 'Publicado'].contains(e['estado']) &&
        (date?.isAfter(DateTime.now()) ?? false);

    final full = e['cupo_ilimitado'] != true && e['disponibles'] == 0;

    final attended = e['inscrito'] == true;

    final isAdmin = widget.adminMode;

    return PortalScaffold(
      showDataNotice: !widget.adminMode,
      title: tipo[0].toUpperCase() + tipo.substring(1),

      child: panel(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,

          children: [
            // NOMBRE Y ESTADO

            Wrap(
              alignment: WrapAlignment.spaceBetween,

              children: [heading('${e['titulo']}'), badge('${e['estado']}')],
            ),

            Text('${e['descripcion']}'),

            const SizedBox(height: 24),

            // INFORMACIÓN GENERAL
            Wrap(
              spacing: 24,
              runSpacing: 14,

              children: [
                if (e['fecha'] != null) Text('📅 ${eventDate(e['fecha'])}'),
                if (e['fecha_fin'] != null) Text('Fin: ${eventDate(e['fecha_fin'])}'),

                if (e['tipo'] != 'Evento' || !isAdmin) Text('Lugar: ${e['lugar']}'),

                if (e['tipo'] != 'Evento' || !isAdmin) Text(
                  e['cupo_ilimitado'] == true
                      ? 'Cupo: ilimitado'
                      : 'Cupo: ${e['cupo']} personas',
                ),

                if (e['puntos_xp'] != null && e['es_subevento'] != true)
                  Text('Experiencia: ${e['puntos_xp']} XP'),
              ],
            ),

            const SizedBox(height: 22),

            // INSCRITOS
            Text(
              isAdmin && e['tipo'] == 'Evento'
                  ? '${e['inscritos']} inscritos'
                  : e['cupo_ilimitado'] == true
                  ? '${e['inscritos']} inscritos · Cupo ilimitado'
                  : '${e['inscritos']} inscritos · '
                        '${e['disponibles']} lugares disponibles',
            ),

            const SizedBox(height: 10),

            if (e['cupo_ilimitado'] != true && (e['cupo'] as num? ?? 0) > 0)
              LinearProgressIndicator(
                value: ((e['inscritos'] as num) / (e['cupo'] as num))
                    .clamp(0, 1)
                    .toDouble(),

                color: full ? Colors.red : UnixColors.link,
              ),

            const SizedBox(height: 20),

            // ENCARGADOS
            if (records(e['encargados'] ?? []).isNotEmpty) ...[
              const Text(
                'Encargados',

                style: TextStyle(fontWeight: FontWeight.bold),
              ),

              const SizedBox(height: 8),

              Wrap(
                spacing: 8,
                runSpacing: 8,

                children: [
                  for (final i in records(e['encargados'] ?? []))
                    Chip(
                      avatar: const Icon(Icons.person_outline, size: 18),

                      label: Text('${i['nombre']}'),
                    ),
                ],
              ),

              const SizedBox(height: 16),
            ],

            if (isAdmin && e['tipo'] == 'Curso') ...[
              heading('Contenido del curso'),
              for (final block in records(e['contenido_bloques'] ?? []))
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: block['tipo'] == 'enlace'
                      ? TextButton(onPressed: () => openPortalLink(context, '${block['contenido'] ?? ''}'), child: Text('${block['contenido'] ?? ''}'))
                      : Text('${block['contenido'] ?? ''}'),
                ),
            ],

            // SUBEVENTOS

            if (records(e['subeventos'] ?? []).isNotEmpty) ...[
              const SizedBox(height: 12),

              const Text(
                'Subeventos',

                style: TextStyle(
                  fontSize: 20,
                  fontWeight: FontWeight.bold,
                ),
              ),

              const SizedBox(height: 12),

              for (
                var i = 0;
                i < records(e['subeventos'] ?? []).length;
                i++
              )
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),

                  child: OutlinedButton.icon(
                    style: OutlinedButton.styleFrom(
                      padding: const EdgeInsets.all(18),

                      alignment: Alignment.centerLeft,
                    ),

                    onPressed: _busy
                        ? null
                        : () => _openSubevent(i),

                    icon: const Icon(
                      Icons.event_note_outlined,
                    ),

                    label: Row(
                      children: [
                        Expanded(
                          child: Text(
                            'Subevento · '
                            '${e['subeventos'][i]['titulo']}',
                          ),
                        ),

                        const Icon(
                          Icons.arrow_forward_ios_rounded,
                          size: 16,
                        ),
                      ],
                    ),
                  ),
                ),

              const SizedBox(height: 20),
            ],

            if (_busy) const LinearProgressIndicator(),

            // BOTONES SEGÚN EL ROL
            Wrap(
              spacing: 12,
              runSpacing: 12,

              children: [
                // BOTONES EXCLUSIVOS DEL SUPER ADMIN

                if (isAdmin) ...[
                  OutlinedButton.icon(
                    onPressed: _busy || e['estado'] == 'Finalizado' ? null : () async {
                      await Navigator.push(context, MaterialPageRoute(
                        builder: (_) => EventEditor(event: e, defaultType: e['tipo']),
                      ));
                      if (mounted) await _load();
                    },
                    icon: const Icon(Icons.edit_outlined),
                    label: const Text('Editar'),
                  ),
                  if (e['permite_solicitudes'] == true)
                    Tooltip(
                      message: 'Solicitudes pendientes de integración',
                      child: OutlinedButton.icon(
                        onPressed: null,
                        icon: Icon(Icons.people_outline),
                        label: Text('Revisar solicitudes'),
                      ),
                    ),
                  OutlinedButton.icon(
                    style: OutlinedButton.styleFrom(
                      foregroundColor: Colors.red,

                      side: const BorderSide(color: Colors.red),
                    ),

                    onPressed: _busy || e['estado'] == 'Finalizado' ? null : _deleteActivity,

                    icon: const Icon(Icons.delete_outline),

                    label: const Text('Eliminar'),
                  ),
                ]
                // BOTONES EXCLUSIVOS DE PARTICIPANTES
                else ...[
                  FilledButton.icon(
                    onPressed: _busy || (!attended && (!open || full))
                        ? null
                        : _attend,

                    icon: Icon(
                      attended
                          ? Icons.event_busy
                          : full
                          ? Icons.lock_outline
                          : Icons.event_available,
                    ),

                    label: Text(
                      attended
                          ? 'Cancelar asistencia'
                          : !open
                          ? 'Inscripciones cerradas'
                          : full
                          ? 'Agotado'
                          : 'Asistir',
                    ),
                  ),

                  if (e['solicitud'] == null &&
                      (e['tipo'] == 'Exposición' ||
                          e['tipo'] == 'Foro' ||
                          (e['estado'] == 'Reclutando' &&
                              (date?.isAfter(DateTime.now()) ?? false))))
                    OutlinedButton.icon(
                      onPressed: _busy ||
                              e['estado'] != 'Reclutando' ||
                              !(date?.isAfter(DateTime.now()) ?? false)
                          ? null
                          : _apply,

                      icon: const Icon(Icons.mic_none),

                      label: const Text('Quiero ser Expositor'),
                    ),
                ],
              ],
            ),

            if (!isAdmin && e['solicitud'] != null)
              Padding(
                padding: const EdgeInsets.only(top: 14),

                child: Text(
                  'Solicitud de expositor: '
                  '${e['solicitud']}',
                ),
              ),

            if (full)
              Padding(
                padding: const EdgeInsets.only(top: 14),

                child: muted('El $tipo alcanzó su límite de asistentes.'),
              ),
          ],
        ),
      ),
    );
  }
}

class ApplicationDialog extends StatefulWidget {
  const ApplicationDialog({super.key});
  @override
  State<ApplicationDialog> createState() => _ApplicationDialogState();
}

class _ApplicationDialogState extends State<ApplicationDialog> {
  final _key = GlobalKey<FormState>();
  final _experience = TextEditingController(),
      _proposal = TextEditingController();
  @override
  void dispose() {
    _experience.dispose();
    _proposal.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Quiero ser Expositor'),
    content: SizedBox(
      width: 560,
      child: SingleChildScrollView(
        child: Form(
          key: _key,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextFormField(
                controller: _experience,
                maxLines: 3,
                maxLength: 2000,
                decoration: const InputDecoration(
                  labelText: 'Breve descripción de tu experiencia',
                ),
                validator: requiredText,
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _proposal,
                maxLines: 4,
                maxLength: 3000,
                decoration: const InputDecoration(
                  labelText: '¿Qué te gustaría presentar?',
                ),
                validator: requiredText,
              ),
            ],
          ),
        ),
      ),
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('Cancelar'),
      ),
      FilledButton(
        onPressed: () {
          if (_key.currentState!.validate()) {
            Navigator.pop(context, {
              'experiencia': _experience.text.trim(),
              'propuesta': _proposal.text.trim(),
            });
          }
        },
        child: const Text('Enviar solicitud'),
      ),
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
  List<Map<String, dynamic>> _items = [];
  String _state = 'Pendiente', _query = '';
  bool _loading = true, _busy = false;
  String? _error;
  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = records(
        await PortalApi.request('eventos/${widget.event['id']}/solicitudes/'),
      );
      if (mounted) setState(() => _items = data);
    } catch (e) {
      if (mounted) setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _review(int id, String state) async {
    if (_busy) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(
          state == 'Aprobada' ? 'Aprobar solicitud' : 'Rechazar solicitud',
        ),
        content: const Text('¿Confirmas esta decisión?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Confirmar'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    setState(() => _busy = true);
    try {
      await PortalApi.request(
        'solicitudes/$id/',
        method: 'PATCH',
        data: {'estado': state},
      );
      await _load();
    } catch (e) {
      if (mounted) notice(context, errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    final results = _items
        .where(
          (s) =>
              s['estado'] == _state &&
              '${s['nombre']}'.toLowerCase().contains(_query),
        )
        .toList();
    return PortalScaffold(
      title: 'Solicitudes · ${widget.event['titulo']}',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          heading('Solicitudes de expositores'),
          TextField(
            onChanged: (v) => setState(() => _query = v.trim().toLowerCase()),
            decoration: const InputDecoration(
              hintText: 'Buscar solicitante por nombre',
              prefixIcon: Icon(Icons.search),
            ),
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            children: [
              for (final s in ['Pendiente', 'Aprobada', 'Rechazada'])
                ChoiceChip(
                  label: Text(
                    '$s (${_items.where((a) => a['estado'] == s).length})',
                  ),
                  selected: _state == s,
                  onSelected: (_) => setState(() => _state = s),
                ),
            ],
          ),
          const SizedBox(height: 16),
          if (_loading || _busy) const LinearProgressIndicator(),
          if (_error != null) errorPanel(_error!, _load),
          if (!_loading && _error == null && results.isEmpty)
            emptyPanel('No hay solicitudes con estos filtros.'),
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
                        Expanded(
                          child: Text(
                            '${s['nombre']}',
                            style: const TextStyle(
                              fontWeight: FontWeight.bold,
                              fontSize: 18,
                            ),
                          ),
                        ),
                        badge('${s['estado']}'),
                      ],
                    ),
                    const SizedBox(height: 14),
                    Text('Experiencia: ${s['experiencia']}'),
                    const SizedBox(height: 12),
                    ExpansionTile(
                      tilePadding: EdgeInsets.zero,
                      title: const Text('Ver propuesta'),
                      children: [
                        Align(
                          alignment: Alignment.centerLeft,
                          child: Text('${s['propuesta']}'),
                        ),
                      ],
                    ),
                    if (s['estado'] == 'Pendiente')
                      Wrap(
                        spacing: 12,
                        children: [
                          OutlinedButton.icon(
                            onPressed: _busy
                                ? null
                                : () => _review(s['id'], 'Aprobada'),
                            icon: const Icon(Icons.check, color: Colors.green),
                            label: const Text('Aprobar'),
                          ),
                          OutlinedButton.icon(
                            onPressed: _busy
                                ? null
                                : () => _review(s['id'], 'Rechazada'),
                            icon: const Icon(Icons.close, color: Colors.red),
                            label: const Text('Rechazar'),
                          ),
                        ],
                      ),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class EventEditor extends StatefulWidget {
  final Map<String, dynamic>? event;
  final String defaultType;
  final bool isSubevent;
  final DateTime? initialDate;
  final String initialPlace;

  const EventEditor({
    super.key,
    this.event,
    this.defaultType = 'Evento',
    this.isSubevent = false,
    this.initialDate,
    this.initialPlace = '',
  });

  @override
  State<EventEditor> createState() => _EventEditorState();
}

class _EventEditorState extends State<EventEditor> {
  static const _online = 'En línea';

  static String _normalizePlace(String value) {
    final place = value.trim();

    return place.toLowerCase().replaceAll('í', 'i') == 'en linea'
        ? _online
        : place;
  }

  final _key = GlobalKey<FormState>();

  late final TextEditingController _title;
  late final TextEditingController _description;
  late final TextEditingController _place;
  late final TextEditingController _capacity;
  late final TextEditingController _xp;

  final _search = TextEditingController();

  late DateTime _date;
  DateTime? _endDate;
  bool _hasStartDate = true;
  late String _state, _type;

  String get _typeLabel => _type == 'Exposición' ? 'foro' : _type.toLowerCase();

  List<Map<String, dynamic>> _instructors = [];
  List<Map<String, dynamic>> _selected = [];
  List<Map<String, dynamic>> _subevents = [];

  final _content = <Map<String, dynamic>>[];

  List<String> _places = [];

  int _catalogRevision = 0;
  bool _loading = true;
  bool _saving = false;
  bool _unlimited = false;

  String? _error;

  @override
  void initState() {
    super.initState();

    final e = widget.event;

    _unlimited = e?['cupo_ilimitado'] == true;

    _subevents = records(e?['subeventos'] ?? []);

    _title = TextEditingController(
      text: e?['titulo'] ?? '',
    );

    _description = TextEditingController(
      text: e?['descripcion'] ?? '',
    );

    final lugar = _normalizePlace(
      '${e?['lugar'] ?? widget.initialPlace}',
    );

    _place = TextEditingController(
      text: widget.isSubevent &&
              lugar.toLowerCase() == 'laboratorio de ejemplo'
          ? ''
          : lugar,
    );

    _capacity = TextEditingController(
      text: '${_unlimited ? 30 : e?['cupo'] ?? e?['cupo_maximo'] ?? 30}',
    );

    _xp = TextEditingController(
      text: '${e?['puntos_xp'] ?? 10}',
    );

    _date = DateTime.tryParse(
          '${e?['fecha'] ?? ''}',
        )?.toLocal() ??
        widget.initialDate ??
        DateTime.now().add(const Duration(days: 1));

    _hasStartDate = e == null || e['fecha'] != null || widget.initialDate != null;
    _endDate = DateTime.tryParse('${e?['fecha_fin'] ?? ''}')?.toLocal();
    _state = e?['estado'] ?? 'Borrador';

    _type = e?['tipo'] ?? widget.defaultType;

    if (widget.isSubevent) {
      _type = switch (_type.toLowerCase()) {
        'taller' => 'Taller',
        'curso' => 'Curso',
        'foro' || 'exposición' || 'exposicion' => 'Exposición',
        _ => 'Taller',
      };
    }

    _selected = records(e?['encargados'] ?? []);

    _content.addAll(
      records(e?['contenido_bloques'] ?? []),
    );

    _load();
  }

  @override
  void dispose() {
    _title.dispose();
    _description.dispose();
    _place.dispose();
    _capacity.dispose();
    _xp.dispose();
    _search.dispose();

    super.dispose();
  }

  // CARGAR CATÁLOGOS

  Future<void> _load() async {
    final revision = ++_catalogRevision;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final catalog = Map<String, dynamic>.from(
        await PortalApi.adminRequest('/superadmin/eventos/catalogos/',
          query: {'q': _search.text.trim()},
        ) as Map,
      );
      if (!mounted || revision != _catalogRevision) return;
      setState(() {
        _places = records(catalog['lugares_itc'])
            .map((item) => item['nombre'].toString()).toList();
        _instructors = records(catalog['instructores']).map((item) => {
          ...item,
          'id': item['instructor_id'],
          'nombre': item['nombre_completo'],
        }).toList();
      });
    } catch (e) {
      if (mounted && revision == _catalogRevision) {
        setState(() => _error = errorText(e));
      }
    } finally {
      if (mounted && revision == _catalogRevision) {
        setState(() => _loading = false);
      }
    }
  }

  // SELECCIONAR FECHA

  Future<void> _chooseDate() async {
    final d = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: DateTime(2020),
      lastDate: DateTime(2100),
    );

    if (d == null || !mounted) return;

    setState(() {
      _date = DateTime(d.year, d.month, d.day, _date.hour, _date.minute);
      _hasStartDate = true;
    });
  }

  // SELECCIONAR HORA

  Future<void> _chooseTime() async {
    final t = await showTimePicker(
      context: context,
      initialTime: TimeOfDay.fromDateTime(_date),
    );

    if (t == null || !mounted) return;

    setState(() {
      _date = DateTime(_date.year, _date.month, _date.day, t.hour, t.minute);
      _hasStartDate = true;
    });
  }

  // TIPO VISUAL DEL SUBEVENTO

  String _subeventType(Map<String, dynamic> sub) {
    return switch (sub['tipo'].toString().trim().toLowerCase()) {
      'taller' => 'taller',
      'curso' => 'curso',
      'exposición' || 'exposicion' || 'foro' => 'foro',
      _ => 'subevento',
    };
  }

  // VER SUBEVENTO

  Future<void> _viewSubevent(int index) async {
    final sub = _subevents[index];
    final tipo = _subeventType(sub);

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text('Ver $tipo'),

        content: SizedBox(
          width: 520,

          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,

              children: [
                heading('${sub['titulo']}'),

                badge('${sub['estado'] ?? 'Borrador'}'),

                const SizedBox(height: 16),

                Text('${sub['descripcion'] ?? ''}'),

                const SizedBox(height: 16),

                if (sub['fecha'] != null)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: const Icon(Icons.calendar_today),
                    title: const Text('Fecha y hora'),
                    subtitle: Text(eventDate(sub['fecha'])),
                  ),

                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const Icon(Icons.location_on_outlined),
                  title: const Text('Lugar'),
                  subtitle: Text('${sub['lugar'] ?? 'Sin asignar'}'),
                ),

                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const Icon(Icons.people_outline),
                  title: const Text('Cupo'),

                  subtitle: Text(
                    sub['cupo_ilimitado'] == true
                        ? 'Ilimitado'
                        : '${sub['cupo'] ?? sub['cupo_maximo'] ?? 30} personas',
                  ),
                ),

                if (sub['inscritos'] != null)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: const Icon(Icons.groups_outlined),
                    title: const Text('Inscritos'),
                    subtitle: Text('${sub['inscritos']}'),
                  ),

              ],
            ),
          ),
        ),

        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Cerrar'),
          ),
        ],
      ),
    );
  }

  // SOLICITUDES DEL SUBEVENTO

  Future<void> _subeventApplications(int index) async {
    final sub = _subevents[index];

    await showDialog<void>(
      context: context,

      builder: (dialogContext) => AlertDialog(
        title: Text('Solicitudes · ${sub['titulo']}'),

        content: SizedBox(
          width: 460,

          child: Column(
            mainAxisSize: MainAxisSize.min,

            children: [
              Icon(Icons.people_outline, size: 48, color: UnixColors.link),

              const SizedBox(height: 16),

              const Text(
                'Solicitudes del subevento',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
              ),

              const SizedBox(height: 12),

              muted(
                'La consulta de solicitudes de este subevento '
                'está pendiente de integración con el backend.',
              ),
            ],
          ),
        ),

        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Cerrar'),
          ),
        ],
      ),
    );
  }

  // ELIMINAR SUBEVENTO

  Future<void> _deleteSubevent(int index) async {
    final sub = _subevents[index];

    final tipo = _subeventType(sub);

    final confirmed = await showDialog<bool>(
      context: context,

      builder: (dialogContext) => AlertDialog(
        title: Text('Eliminar $tipo'),

        content: Text(
          '¿Seguro que deseas eliminar el $tipo '
          '"${sub['titulo']}"? ' +
          (widget.event == null
              ? 'El cambio se aplicará al guardar el evento principal.'
              : 'El cambio se guardará inmediatamente.'),
        ),

        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),

            child: const Text('Cancelar'),
          ),

          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: Colors.red,
              foregroundColor: Colors.white,
            ),

            onPressed: () => Navigator.pop(dialogContext, true),

            child: const Text('Eliminar'),
          ),
        ],
      ),
    );

    if (confirmed != true || !mounted) return;

    if (widget.event != null) {
      setState(() => _saving = true);
      try {
        await PortalApi.deleteAdmin(sub['id'], sub['tipo']);
      } catch (e) {
        if (mounted) notice(context, errorText(e));
        return;
      } finally {
        if (mounted) setState(() => _saving = false);
      }
    }
    if (mounted) setState(() => _subevents.remove(sub));
  }

  // DISEÑO DE LAS TARJETAS DE SUBEVENTOS

  Widget _buildSubeventCard(int index) {
    final sub = _subevents[index];

    final tipo = _subeventType(sub);

    final cupo =
        int.tryParse('${sub['cupo'] ?? sub['cupo_maximo'] ?? 30}') ?? 30;

    final ilimitado = sub['cupo_ilimitado'] == true;

    final inscritos = int.tryParse('${sub['inscritos'] ?? ''}');

    final disponibles = inscritos == null
        ? null
        : (cupo - inscritos).clamp(0, cupo);

    final icon = switch (tipo) {
      'curso' => Icons.menu_book_outlined,
      'foro' => Icons.co_present_outlined,
      'taller' => Icons.school_outlined,
      _ => Icons.event_outlined,
    };

    return Padding(
      padding: const EdgeInsets.only(bottom: 14),

      child: panel(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,

          children: [
            // NOMBRE, ICONO Y ESTADO

            Row(
              children: [
                Icon(icon, color: UnixColors.link, size: 25),

                const SizedBox(width: 12),

                Expanded(
                  child: Text(
                    '${sub['titulo']}',

                    style: const TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ),

                badge('${sub['estado'] ?? 'Borrador'}'),
              ],
            ),

            const SizedBox(height: 10),

            // TIPO Y LUGAR
            muted(
              '${tipo[0].toUpperCase()}${tipo.substring(1)}'
              ' · ${sub['lugar'] ?? 'Sin asignar'}',
            ),

            if (sub['fecha'] != null) muted(eventDate(sub['fecha'])),

            const SizedBox(height: 10),

            // DESCRIPCIÓN
            if ('${sub['descripcion'] ?? ''}'.isNotEmpty)
              Text(
                '${sub['descripcion']}',

                maxLines: 3,

                overflow: TextOverflow.ellipsis,
              ),

            const SizedBox(height: 12),

            // CUPO E INSCRITOS
            Text(
              ilimitado
                  ? inscritos == null
                        ? 'Cupo ilimitado'
                        : '$inscritos inscritos · Cupo ilimitado'
                  : inscritos == null
                  ? 'Cupo: $cupo personas'
                  : '$inscritos inscritos · '
                        '$disponibles lugares disponibles',
            ),

            const SizedBox(height: 8),

            // BARRA DE OCUPACIÓN
            if (!ilimitado && inscritos != null && cupo > 0)
              LinearProgressIndicator(
                value: (inscritos / cupo).clamp(0.0, 1.0).toDouble(),

                color: disponibles == 0 ? Colors.red : UnixColors.link,
              ),

            const SizedBox(height: 14),

            // BOTONES DE ADMINISTRACIÓN
            Wrap(
              spacing: 10,
              runSpacing: 10,

              children: [
                // VER

                FilledButton(
                  onPressed: _saving ? null : () => _viewSubevent(index),

                  child: Text('Ver $tipo'),
                ),

                // EDITAR
                OutlinedButton.icon(
                  onPressed: _saving || (sub['id'] != null && sub['estado'] == 'Finalizado') ? null : () => _editSubevent(index),

                  icon: const Icon(Icons.edit_outlined),

                  label: const Text('Editar'),
                ),

                // SOLICITUDES
                if (tipo == 'taller' || tipo == 'foro')
                  OutlinedButton.icon(
                    onPressed: _saving
                        ? null
                        : () => _subeventApplications(index),

                    icon: const Icon(Icons.people_outline),

                    label: const Text('Solicitudes'),
                  ),

                // ELIMINAR
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: Colors.red,

                    side: const BorderSide(color: Colors.red),
                  ),

                  onPressed: _saving || (sub['id'] != null && sub['estado'] == 'Finalizado') ? null : () => _deleteSubevent(index),

                  icon: const Icon(Icons.delete_outline),

                  label: const Text('Eliminar'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  // CREAR O EDITAR SUBEVENTOS

  Future<void> _editSubevent([int? index]) async {
    final previous = index == null
        ? null
        : _subevents[index];

    final result = await Navigator.push<Map<String, dynamic>>(
      context,
      MaterialPageRoute(
        builder: (_) => EventEditor(
          event: previous,
          defaultType: 'Taller',
          isSubevent: true,
          initialDate: _date,
          initialPlace: _place.text.trim(),
        ),
      ),
    );

    if (result == null || !mounted) return;

    if (widget.event != null) {
      setState(() => _saving = true);
      try {
        final saved = await PortalApi.saveSubevent(
          widget.event!['id'], result, id: previous?['id'],
        );
        if (!mounted) return;
        setState(() {
          if (index == null) {
            _subevents.add(saved);
          } else {
            _subevents[index] = saved;
          }
        });
      } catch (e) {
        if (mounted) notice(context, errorText(e));
      } finally {
        if (mounted) setState(() => _saving = false);
      }
    } else {
      setState(() {
        if (index == null) {
          _subevents.add(result);
        } else {
          _subevents[index] = result;
        }
      });
    }
  }

  // ELIMINAR ACTIVIDAD PRINCIPAL

  Future<void> _confirmDelete() async {
    if (_saving || widget.event == null) return;

    final confirmed = await showDialog<bool>(
      context: context,

      builder: (dialogContext) => AlertDialog(
        title: Text('Eliminar $_typeLabel'),

        content: Text(
          '¿Seguro que deseas eliminar el $_typeLabel '
          '"${_title.text.trim()}"? '
          'Esta acción no se puede deshacer.',
        ),

        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),

            child: const Text('Cancelar'),
          ),

          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: Colors.red,
              foregroundColor: Colors.white,
            ),

            onPressed: () => Navigator.pop(dialogContext, true),

            child: const Text('Eliminar'),
          ),
        ],
      ),
    );

    if (confirmed != true || !mounted || _saving) {
      return;
    }

    setState(() => _saving = true);

    try {
      await PortalApi.deleteAdmin(widget.event!['id'], _type);

      if (mounted) {
        Navigator.pop(context, '__deleted__');
      }
    } catch (e) {
      if (mounted) {
        notice(context, errorText(e));
      }
    } finally {
      if (mounted) {
        setState(() => _saving = false);
      }
    }
  }

  // GUARDAR ACTIVIDAD

  Future<void> _save() async {
    if (_saving || (widget.event?['id'] != null && widget.event?['estado'] == 'Finalizado') || !_key.currentState!.validate()) {
      return;
    }

    final state = _state;

    if (widget.event == null && _hasStartDate && state != 'Borrador' &&
        state != 'Finalizado' && !_date.isAfter(DateTime.now())) {
      notice(context, 'Selecciona una fecha futura.');
      return;
    }

    if (_hasStartDate && _type != 'Curso' && _endDate != null && _endDate!.isBefore(_date)) {
      notice(context, 'La fecha final no puede ser anterior a la inicial.');
      return;
    }
    setState(() => _saving = true);

    try {
      final capacity = _type == 'Evento' || _unlimited
          ? 30
          : int.parse(_capacity.text.trim());

      final data = <String, dynamic>{
        'titulo': _title.text.trim(),

        'descripcion': _description.text.trim(),

        'lugar': _type == 'Curso'
            ? _online
            : _normalizePlace(_place.text),

        'cupo': capacity,

        'cupo_ilimitado': _unlimited,

        'fecha': _hasStartDate ? _date.toUtc().toIso8601String() : null,
        'fecha_fin': _type == 'Curso' ? null : _endDate?.toUtc().toIso8601String(),

        'tipo': _type,

        'estado': state,

        'encargados_ids': _selected
            .map((i) => i['id'])
            .toList(),

        if (!widget.isSubevent && _type != 'Evento')
          'puntos_xp': int.parse(_xp.text.trim()),

        if (!widget.isSubevent && _type == 'Evento')
          'subeventos': _subevents.map((sub) {
            return Map<String, dynamic>.from(sub)
              ..remove('puntos_xp');
          }).toList(),

        if (!widget.isSubevent && _type == 'Curso')
          'contenido_bloques': _content,
      };

      // GUARDAR SUBEVENTO DENTRO DEL EVENTO PRINCIPAL.

      if (widget.isSubevent) {
        final subevent = <String, dynamic>{
          ...?widget.event,
          ...data,

          'encargados': _selected
              .map((i) => Map<String, dynamic>.from(i))
              .toList(),

          'inscritos': widget.event?['inscritos'] ?? 0,

          if (widget.event?.containsKey('cupo_maximo') == true)
            'cupo_maximo': capacity,
        };

        subevent.remove('puntos_xp');

        if (mounted) {
          Navigator.pop(context, subevent);
        }

        return;
      }

      // GUARDAR ACTIVIDAD PRINCIPAL.

      final event = widget.event;

      await PortalApi.saveAdmin(data, id: event?['id']);

      if (mounted) {
        Navigator.pop(context, _type);
      }
    } catch (e) {
      if (mounted) {
        notice(context, errorText(e));
      }
    } finally {
      if (mounted) {
        setState(() => _saving = false);
      }
    }
  }

  // DISEÑO PRINCIPAL

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    final q = _search.text.trim().toLowerCase();

    final matches = _instructors
        .where(
          (i) =>
              !_selected.any((s) => s['id'] == i['id']) &&
              '${i['nombre']} ${i['numero_control']} ${i['email']}'.toLowerCase().contains(q),
        )
        .toList();

    // COLUMNA IZQUIERDA

    final info = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,

      children: [
        TextFormField(
          controller: _title,

          maxLength: 160,

          decoration: const InputDecoration(labelText: 'Nombre'),

          validator: requiredText,
        ),

        const SizedBox(height: 16),

        TextFormField(
          controller: _description,

          maxLines: 4,

          decoration: const InputDecoration(labelText: 'Descripción'),
        ),

        const SizedBox(height: 16),

        Row(
          children: [
            Expanded(
              child: OutlinedButton.icon(
                onPressed: _chooseDate,

                icon: const Icon(Icons.calendar_today),

                label: Text(_hasStartDate ? '${_date.day}/${_date.month}/${_date.year}' : 'Fecha inicial'),
              ),
            ),

            const SizedBox(width: 12),

            Expanded(
              child: OutlinedButton.icon(
                onPressed: _chooseTime,

                icon: const Icon(Icons.schedule),

                label: Text(
                  '${_date.hour.toString().padLeft(2, '0')}:'
                  '${_date.minute.toString().padLeft(2, '0')}',
                ),
              ),
            ),
          ],
        ),

        const SizedBox(height: 16),

        if (_hasStartDate)
          TextButton(onPressed: () => setState(() => _hasStartDate = false), child: const Text('Sin fecha inicial')),
        if (_type != 'Curso') ...[
          Row(children: [
            Expanded(child: OutlinedButton.icon(
              icon: const Icon(Icons.event),
              label: Text(_endDate == null ? 'Fecha final (opcional)' : eventDate(_endDate!.toIso8601String())),
              onPressed: () async {
                final day = await showDatePicker(
                  context: context,
                  initialDate: _endDate ?? _date,
                  firstDate: DateTime(2020),
                  lastDate: DateTime(2100),
                );
                if (day == null || !mounted) return;
                final time = await showTimePicker(
                  context: context,
                  initialTime: TimeOfDay.fromDateTime(_endDate ?? _date),
                );
                if (time == null || !mounted) return;
                setState(() => _endDate = DateTime(day.year, day.month, day.day, time.hour, time.minute));
              },
            )),
            if (_endDate != null)
              IconButton(
                tooltip: 'Quitar fecha final',
                onPressed: () => setState(() => _endDate = null),
                icon: const Icon(Icons.close),
              ),
          ]),
          const SizedBox(height: 16),
        ],

        // TIPO DE ACTIVIDAD
        DropdownButtonFormField<String>(
          initialValue: _type,
          isExpanded: true,
          decoration: const InputDecoration(
            labelText: 'Tipo de actividad',
          ),
          items: [
            if (!widget.isSubevent) 'Evento',
            'Taller',
            'Exposición',
            if (widget.isSubevent ||
                widget.event == null ||
                _type == 'Curso')
              'Curso',
          ].map((s) {
            return DropdownMenuItem<String>(
              value: s,
              child: Text(s == 'Exposición' ? 'Foro' : s),
            );
          }).toList(),
          onChanged: widget.event != null && !widget.isSubevent
              ? null
              : (value) {
                  if (value == null) return;
                  setState(() {
                    if (_type == 'Curso' &&
                        value != 'Curso' &&
                        _place.text == _online) {
                      _place.clear();
                    }
                    _type = value;
                    if ((_type == 'Evento' || _type == 'Curso') && _state == 'Reclutando') {
                      _state = 'Borrador';
                    }
                  });
                },
        ),

        const SizedBox(height: 16),

        // LUGAR O MODALIDAD
        if (_type == 'Evento')
          const SizedBox.shrink()
        else if (_type == 'Curso')
          const InputDecorator(
            decoration: InputDecoration(
              labelText: 'Lugar o modalidad',
            ),
            child: Text(_online),
          )
        else
          DropdownButtonFormField<String>(
            key: ValueKey((_places.length, _type)),
            initialValue: _place.text.isEmpty ? null : _place.text,
            isExpanded: true,
            decoration: const InputDecoration(
              labelText: 'Lugar o modalidad',
            ),
            items: <String>{
              ..._places.map(_normalizePlace).where(
                (place) => place.isNotEmpty &&
                    (!widget.isSubevent ||
                        place.toLowerCase() != 'laboratorio de ejemplo'),
              ),
              if (_place.text.isNotEmpty) _place.text,
            }.map((place) {
              return DropdownMenuItem<String>(
                value: place,
                child: Text(place),
              );
            }).toList(),
            onChanged: _loading
                ? null
                : (value) => _place.text = value ?? '',
            validator: requiredText,
          ),

        const SizedBox(height: 32),

        // ESTADO
        DropdownButtonFormField<String>(
          key: ValueKey(_type),
          initialValue: _state,

          decoration: const InputDecoration(labelText: 'Estado'),

          items: ['Borrador', if (_type != 'Evento' && _type != 'Curso') 'Reclutando', 'Publicado', 'Finalizado'].map((s) {
            return DropdownMenuItem<String>(value: s, child: Text(s));
          }).toList(),

          onChanged: (v) {
            if (v != null) {
              setState(() => _state = v);
            }
          },
        ),
      ],
    );

    // COLUMNA DERECHA

    final people = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,

      children: [
        const Text(
          'Encargados',

          style: TextStyle(fontWeight: FontWeight.w700, fontSize: 18),
        ),

        const SizedBox(height: 12),

        TextField(
          controller: _search,

          onChanged: (_) => _load(),

          decoration: const InputDecoration(
            hintText: 'Buscar por nombre, correo o ID',
            prefixIcon: Icon(Icons.search),
          ),
        ),

        const SizedBox(height: 10),

        Wrap(
          spacing: 6,
          runSpacing: 6,

          children: [
            for (final i in _selected)
              InputChip(
                label: Text('${i['nombre']}'),

                onDeleted: () {
                  setState(() {
                    _selected.removeWhere((s) => s['id'] == i['id']);
                  });
                },
              ),
          ],
        ),

        muted('${_selected.length} encargado seleccionado'),

        const SizedBox(height: 8),

        if (_loading) const LinearProgressIndicator(),

        if (_error != null) errorPanel(_error!, _load),

        if (!_loading && _error == null)
          Container(
            constraints: const BoxConstraints(maxHeight: 210),

            child: matches.isEmpty
                ? muted('No hay profesores que coincidan.')
                : ListView.builder(
                    shrinkWrap: true,
                    primary: false,
                    itemCount: matches.length,

                    itemBuilder: (_, index) {
                      final i = matches[index];

                      return ListTile(
                        contentPadding: EdgeInsets.zero,

                        leading: const Icon(Icons.person_add_alt_1),

                        title: Text('${i['nombre']}'),

                        subtitle: Text('ID: ${i['numero_control']}'),

                        trailing: const Icon(Icons.add),

                        onTap: () {
                          setState(() {
                            _selected
                              ..clear()
                              ..add(i);
                            _search.clear();
                          });
                          _load();
                        },
                      );
                    },
                  ),
          ),

        const SizedBox(height: 18),

        // LÍMITE DE ASISTENTES
        panel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,

            children: [
              const Text(
                'Límite de asistentes',

                style: TextStyle(fontWeight: FontWeight.w700),
              ),

              SwitchListTile(
                contentPadding: EdgeInsets.zero,

                title: const Text('Cupo ilimitado'),

                subtitle: const Text(
                  'Desactívalo para indicar el máximo de asistentes.',
                ),

                value: _unlimited,

                onChanged: (value) {
                  setState(() => _unlimited = value);
                },
              ),

              const SizedBox(height: 10),

              if (!_unlimited)
                Row(
                  children: [
                    IconButton(
                      tooltip: 'Reducir cupo',

                      onPressed: () {
                        final n = int.tryParse(_capacity.text) ?? 1;

                        if (n > 1) {
                          setState(() {
                            _capacity.text = '${n - 1}';
                          });
                        }
                      },

                      icon: const Icon(Icons.remove_circle_outline),
                    ),

                    Expanded(
                      child: TextFormField(
                        controller: _capacity,

                        keyboardType: TextInputType.number,

                        textAlign: TextAlign.center,

                        decoration: const InputDecoration(labelText: 'Cupo'),

                        validator: (v) {
                          final n = int.tryParse(v ?? '');

                          final count = int.tryParse(
                            '${widget.event?['inscritos'] ?? 0}',
                          ) ?? 0;

                          return n == null || n < 1 || n > 100000
                              ? 'De 1 a 100000'
                              : n < count
                              ? 'Ya hay $count inscritos'
                              : null;
                        },
                      ),
                    ),

                    IconButton(
                      tooltip: 'Aumentar cupo',

                      onPressed: () {
                        final n = int.tryParse(_capacity.text) ?? 0;

                        if (n < 100000) {
                          setState(() {
                            _capacity.text = '${n + 1}';
                          });
                        }
                      },

                      icon: const Icon(Icons.add_circle_outline),
                    ),
                  ],
                ),

              const SizedBox(height: 10),

              muted(
                _unlimited
                    ? 'Esta actividad no tendrá límite de asistentes.'
                    : '${widget.event?['inscritos'] ?? 0} inscritos. '
                          'El cupo no puede ser menor a los inscritos actuales.',
              ),
            ],
          ),
        ),

        const SizedBox(height: 18),

        // PUNTOS DE EXPERIENCIA

        if (!widget.isSubevent && _type != 'Evento')
          panel(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,

              children: [
                const Row(
                  children: [
                    Icon(
                      Icons.bolt_rounded,
                      color: portalOrange,
                    ),

                    SizedBox(width: 8),

                    Expanded(
                      child: Text(
                        'Puntos de experiencia (XP)',
                        style: TextStyle(
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ],
                ),

                const SizedBox(height: 8),

                muted(
                  'Define los puntos de experiencia del $_typeLabel.',
                ),

                const SizedBox(height: 14),

                TextFormField(
                  controller: _xp,

                  keyboardType: TextInputType.number,

                  decoration: InputDecoration(
                    labelText: 'Valor del $_typeLabel',

                    prefixIcon: const Icon(
                      Icons.star_outline,
                    ),

                    suffixText: 'XP',
                  ),

                  validator: (value) {
                    final xp = int.tryParse(
                      value?.trim() ?? '',
                    );

                    if (xp == null || xp < 1) {
                      return 'Ingresa una cantidad de XP válida.';
                    }

                    return null;
                  },
                ),
              ],
            ),
          ),
      ],
    );

    // VENTANA PRINCIPAL

    return PortalScaffold(
      showDataNotice: false,
      title: widget.isSubevent
          ? (widget.event == null
              ? 'Añadir subevento'
              : 'Editar subevento')
          : (widget.event == null
              ? 'Crear $_typeLabel'
              : 'Editar $_typeLabel'),

      child: Form(
        key: _key,

        child: AbsorbPointer(
          absorbing: _saving || (widget.event?['id'] != null && widget.event?['estado'] == 'Finalizado'),

          child: Column(
            children: [
              if (_saving) const LinearProgressIndicator(),

              panel(
                child: LayoutBuilder(
                  builder: (ctx, c) {
                    if (c.maxWidth < 750) {
                      return Column(
                        children: [info, if (_type != 'Evento') ...[const SizedBox(height: 28), people]],
                      );
                    }

                    return Row(
                      crossAxisAlignment: CrossAxisAlignment.start,

                      children: [
                        Expanded(child: info),

                        if (_type != 'Evento') ...[
                          const SizedBox(width: 28),
                          Expanded(child: people),
                        ],
                      ],
                    );
                  },
                ),
              ),

              const SizedBox(height: 20),

              // NUEVA SECCIÓN DE SUBEVENTOS
              if (!widget.isSubevent && _type == 'Evento')
                panel(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,

                    children: [
                      const Text(
                        'Subeventos',

                        style: TextStyle(
                          fontSize: 20,
                          fontWeight: FontWeight.bold,
                        ),
                      ),

                      const SizedBox(height: 8),

                      muted(
                        'Añade y administra los talleres, '
                        'cursos y foros del evento principal.' +
                        (widget.event == null ? '' : ' Los cambios de los subeventos se guardan inmediatamente.'),
                      ),

                      const SizedBox(height: 16),

                      if (_subevents.isEmpty)
                        const Padding(
                          padding: EdgeInsets.symmetric(vertical: 12),

                          child: Text('Todavía no has añadido subeventos.'),
                        ),

                      // TARJETAS DE SUBEVENTOS
                      for (var i = 0; i < _subevents.length; i++)
                        _buildSubeventCard(i),

                      const SizedBox(height: 12),

                      // AÑADIR SUBEVENTO
                      OutlinedButton.icon(
                        onPressed: _saving ? null : () => _editSubevent(),

                        icon: const Icon(Icons.add),

                        label: const Text('Añadir subevento'),
                      ),
                    ],
                  ),
                ),

              const SizedBox(height: 20),

              // CONTENIDO DEL CURSO
              if (!widget.isSubevent && _type == 'Curso')
                panel(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,

                    children: [
                      const Text('Contenido del curso'),

                      for (final block in _content)
                        Padding(
                          key: ObjectKey(block),

                          padding: const EdgeInsets.symmetric(vertical: 8),

                          child: TextFormField(
                            initialValue: block['contenido'] as String,

                            maxLines: block['tipo'] == 'enlace' ? 1 : 3,

                            decoration: InputDecoration(
                              labelText: block['tipo'] == 'enlace'
                                  ? 'Enlace'
                                  : 'Párrafo',

                              suffixIcon: IconButton(
                                tooltip: 'Quitar bloque',

                                icon: const Icon(Icons.delete_outline),

                                onPressed: () {
                                  setState(() {
                                    _content.remove(block);
                                  });
                                },
                              ),
                            ),

                            onChanged: (value) {
                              block['contenido'] = value.trim();
                            },

                            validator: (value) {
                              final missing = requiredText(value);

                              if (missing != null) {
                                return missing;
                              }

                              if (block['tipo'] == 'enlace') {
                                final uri = Uri.tryParse(value!.trim());

                                if (uri == null ||
                                    uri.host.isEmpty ||
                                    !['https', 'http'].contains(uri.scheme)) {
                                  return 'Ingresa un enlace HTTP o HTTPS válido.';
                                }
                              }

                              return null;
                            },
                          ),
                        ),

                      Wrap(
                        spacing: 12,

                        children: [
                          for (final kind in ['parrafo', 'enlace'])
                            TextButton.icon(
                              icon: const Icon(Icons.add),

                              label: Text(
                                kind == 'parrafo'
                                    ? 'Añadir párrafo'
                                    : 'Añadir enlace',
                              ),

                              onPressed: () {
                                setState(() {
                                  _content.add({'tipo': kind, 'contenido': ''});
                                });
                              },
                            ),
                        ],
                      ),
                    ],
                  ),
                ),

              const SizedBox(height: 16),

              // BOTONES INFERIORES
            Wrap(
              spacing: 12,
              runSpacing: 12,

              children: [
                if (widget.isSubevent)
                  OutlinedButton(
                    onPressed: _saving
                        ? null
                        : () => Navigator.pop(context),

                    child: const Text('Cancelar'),
                  ),

                if (!widget.isSubevent && widget.event != null)
                  OutlinedButton.icon(
                    style: OutlinedButton.styleFrom(
                      foregroundColor: Colors.red,

                      side: const BorderSide(
                        color: Colors.red,
                      ),
                    ),

                    onPressed: _saving
                        ? null
                        : _confirmDelete,

                    icon: const Icon(Icons.delete_outline),

                    label: const Text('Eliminar'),
                  ),

                FilledButton(
                  onPressed: _saving || (widget.event?['id'] != null && widget.event?['estado'] == 'Finalizado') ? null : _save,

                  child: Text(
                    _saving
                        ? 'Guardando…'
                        : widget.isSubevent
                            ? 'Guardar subevento'
                            : 'Guardar $_typeLabel',
                  ),
                ),
              ],
            ),
            ],
          ),
        ),
      ),
    );
  }
}



