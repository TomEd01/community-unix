import 'package:url_launcher/url_launcher.dart';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../theme/unix_theme.dart';
import 'activity_cover.dart';
import 'api.dart';
import 'enrollment.dart';
import 'checkin.dart';
import 'folios.dart';
import 'ui.dart';
import 'applications.dart';
import 'courses.dart' show requiredText;

String eventDate(dynamic value) {
  final d = DateTime.tryParse('$value')?.toLocal();
  return d == null
      ? ''
      : '${d.day.toString().padLeft(2, '0')}/${d.month.toString().padLeft(2, '0')}/${d.year} · ${d.hour.toString().padLeft(2, '0')}:${d.minute.toString().padLeft(2, '0')}';
}

bool _usesActivityCards(Object? type) {
  return const {'evento', 'taller', 'exposición', 'exposicion', 'foro'}
      .contains(type?.toString().trim().toLowerCase());
}

class PortalEvents extends StatefulWidget {
  final bool adminMode;
  final bool assignedOnly;
  final VoidCallback? onCreate;
  final VoidCallback? onConfigureShift;
  final String? type;

  const PortalEvents({
    super.key,
    this.onCreate,
    this.onConfigureShift,
    this.adminMode = false,
    this.assignedOnly = false,
    this.type,
  });

  @override
  State<PortalEvents> createState() => _PortalEventsState();
}

class _PortalEventsState extends State<PortalEvents> {
  List<Map<String, dynamic>> _events = [];
  String _query = '';
  String _originalRole = '';
  bool _showShiftBanner = false;
  late bool _assignedOnly;
  String _catalogType = 'Evento';
  String get _activeType => widget.type ?? _catalogType;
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
    _assignedOnly = widget.assignedOnly;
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
      final data = await PortalApi.publicList(_activeType, assignedOnly: _assignedOnly);
      String role = _originalRole;
      if (!widget.adminMode && role.isEmpty) {
        try {
          role = await PortalApi.originalRole();
        } catch (_) {
          // El catálogo sigue disponible si no carga el perfil.
        }
      }
      var showShiftBanner = data.any((item) => item['mostrar_banner_turno'] == true);
      if (widget.onConfigureShift != null && !showShiftBanner) {
        try {
          final profile = await PortalApi.adminRequest('/api/auth/perfil/me/');
          showShiftBanner = profile is Map && profile['mostrar_banner_turno'] == true;
        } catch (_) {
          // El catálogo puede mostrarse aunque la consulta de perfil falle.
        }
      }
      if (mounted) {
        setState(() {
          _events = data;
          _originalRole = role;
          _showShiftBanner = showShiftBanner;
        });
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
    if (_loading || event['solo_lectura'] == true) return;
    final isMacro = event['tipo'] == 'Evento';

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: isMacro ? const Text('Cancelar evento') : const Text('Eliminar actividad'),
        content: isMacro
            ? const Text('El evento quedará Cancelado y seguirá visible en el historial administrativo.')
            : Text('¿Eliminar "${event['titulo']}"?'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Volver')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(isMacro ? 'Cancelar evento' : 'Eliminar')),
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

  Iterable<Map<String, dynamic>> get _catalogEvents => _events.where(
    (event) => PortalApi.apiType(event['tipo']) == PortalApi.apiType(_activeType),
  );

  List<Map<String, dynamic>> get _visibleEvents {
    final items = _catalogEvents.where((event) {
      final status = PortalApi.apiState(event['estado']);
      final title = '${event['titulo']}'.toLowerCase();

      return (_state == 'Todos' || status == PortalApi.apiState(_state)) &&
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
        Flexible(
          child: Text(text, style: TextStyle(color: _textColor, fontSize: 13)),
        ),
      ],
    );
  }

  Widget _eventCard(Map<String, dynamic> event) {
    final title = '${event['titulo'] ?? 'Actividad'}';
    final withCover = !widget.adminMode && _usesActivityCards(event['tipo']);
    final status = '${event['estado'] ?? 'Sin estado'}';
    final description = '${event['descripcion'] ?? ''}';
    final enrolled = _number(event['inscritos']);
    final capacity = _number(event['cupo']);
    final available = _number(event['disponibles']);
    final unlimited = event['cupo_ilimitado'] == true;
    final date = _date(event['fecha']);
    final reason = event['motivo_bloqueo']?.toString() ?? '';
    final blockedByDifficulty = event['bloqueado_por_dificultad'] == true;


    final progress = unlimited || capacity <= 0
        ? 0.0
        : (enrolled / capacity).clamp(0.0, 1.0).toDouble();

    final statusColor = switch (status) {
      'Publicado' => const Color(0xFF28B77A),
      'Reclutando' => _orange,
      'Finalizado' => const Color(0xFF8798AC),
      'Cancelado' => _isDark ? Colors.redAccent.shade100 : Colors.red.shade800,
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
        if (!widget.adminMode && event['puede_inscribirse'] == false &&
            (blockedByDifficulty || reason.isNotEmpty)) ...[
          const SizedBox(height: 8),
          if (blockedByDifficulty) badge('Dificultad bloqueada'),
          if (reason.isNotEmpty) muted(reason),
        ],
        const SizedBox(height: 12),
        Wrap(
          spacing: 18,
          runSpacing: 9,
          children: [
            if (event['dificultad_etiqueta'] != null)
              badge(event['dificultad_etiqueta'].toString()),
            if (event['turno_actividad'] == 'todos')
              badge('Asíncrono · Todos los turnos')
            else if (event['turno_actividad_etiqueta'] != null)
              badge(event['turno_actividad_etiqueta'].toString()),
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
                      originalRole: _originalRole,
                    ),
                  ),
                );

                if (mounted) await _load();
              },
              icon: const Icon(Icons.visibility_outlined, size: 18),
              label: Text(
                withCover ? 'Ver detalle' : 'Ver ${event['tipo'] == 'Exposición' ? 'foro' : event['tipo'].toString().toLowerCase()}',
              ),
            ),
            if (widget.adminMode)
              OutlinedButton.icon(
                style: OutlinedButton.styleFrom(
                  foregroundColor: _orange,
                  side: const BorderSide(color: _orange),
                ),
                onPressed: event['solo_lectura'] == true ? null : () => _editor(event),
                icon: const Icon(Icons.edit_outlined, size: 18),
                label: const Text('Editar'),
              ),
            if (event['puede_gestionar_solicitudes'] == true)
              OutlinedButton.icon(
                onPressed: () async {
                  await Navigator.push(context, MaterialPageRoute(
                    builder: (_) => EventApplications(event: event),
                  ));
                  if (mounted) await _load();
                },
                icon: const Icon(Icons.people_outline),
                label: const Text('Solicitudes'),
              ),
            if (widget.adminMode)
              OutlinedButton.icon(
                onPressed: _loading || event['solo_lectura'] == true ? null : () => _deleteFromList(event),
                style: OutlinedButton.styleFrom(foregroundColor: Colors.red,
                  side: const BorderSide(color: Colors.red)),
                icon: const Icon(Icons.delete_outline),
                label: Text(event['tipo'] == 'Evento' ? 'Cancelar evento' : 'Eliminar'),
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

    if (withCover) {
      return Container(
        clipBehavior: Clip.antiAlias,
        decoration: BoxDecoration(
          color: _cardBackground,
          border: Border.all(color: _borderColor),
          borderRadius: BorderRadius.circular(18),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            ActivityCover(url: event['portada_url'], ratio: 2.5),
            Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  details,
                  if (status == 'Publicado') ...[
                    const SizedBox(height: 12),
                    muted(
                      unlimited
                          ? 'Cupo ilimitado'
                          : event['disponibles'] == null
                              ? '$enrolled inscritos'
                              : available == 0
                                  ? 'Cupo lleno'
                                  : '$available lugares disponibles',
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      );
    }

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
    final events = _catalogEvents.toList();

    final total = events.length;
    final published = events.where((e) => PortalApi.apiState(e['estado']) == 'publicado').length;
    final recruiting = events.where((e) => PortalApi.apiState(e['estado']) == 'reclutando').length;
    final enrolled = events.fold<int>(
      0,
      (sum, event) => sum + _number(event['inscritos']),
    );

    final filters = [
      'Todos',
      if (widget.adminMode || events.any((e) => PortalApi.apiState(e['estado']) == 'borrador')) 'Borrador',
      'Reclutando',
      'Publicado',
      if (PortalApi.apiType(_activeType) != 'evento') 'En curso',
      'Finalizado',
      if (events.any((e) => PortalApi.apiState(e['estado']) == 'cancelado')) 'Cancelado',
    ];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [

        Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 16,
          runSpacing: 12,
          children: [
            heading(
              _activeType == 'Exposición'
                  ? 'Foros'
                  : _activeType == 'Taller'
                  ? 'Talleres y solicitudes'
                  : _activeType == 'Curso' ? 'Cursos' : 'Eventos',
            ),
            OutlinedButton(
              onPressed: () => Navigator.push(context, MaterialPageRoute(
                builder: (_) => const MyFoliosPage(),
              )),
              child: const Text('Mis folios'),
            ),
            if (!widget.adminMode)
              OutlinedButton(
                onPressed: () async {
                  await Navigator.push(context, MaterialPageRoute(
                    builder: (_) => const MyEnrollmentsPage(),
                  ));
                  if (mounted) await _load();
                },
                child: const Text('Mis inscripciones'),
              ),
            if (widget.adminMode)
              FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: _orange,
                  foregroundColor: Colors.black,
                ),
                onPressed: widget.onCreate ?? () => _editor(),
                icon: const Icon(Icons.add),
                label: Text('Crear ${_activeType == 'Exposición' ? 'foro' : (widget.type ?? 'Evento').toLowerCase()}'),
              ),
          ],
        ),
        if (!widget.adminMode && widget.type == null)
          Wrap(
            spacing: 10,
            children: [
              for (final type in ['Evento', 'Taller'])
                ChoiceChip(
                  label: Text(type == 'Evento' ? 'Eventos' : 'Talleres'),
                  selected: _catalogType == type,
                  onSelected: _loading ? null : (selected) {
                    if (!selected || _catalogType == type) return;
                    setState(() {
                      _catalogType = type;
                      _state = 'Todos';
                      _assignedOnly = false;
                    });
                    _load();
                  },
                ),
            ],
          ),
        if (!widget.adminMode && ['alumno', 'externo'].contains(_originalRole))
          Align(
            alignment: Alignment.centerRight,
            child: OutlinedButton.icon(
              onPressed: () async {
                await Navigator.push(context, MaterialPageRoute(
                  builder: (_) => const MyApplicationsPage(),
                ));
                if (mounted) await _load();
              },
              icon: const Icon(Icons.assignment_outlined),
              label: const Text('Mis solicitudes'),
            ),
          ),
        if (!widget.adminMode && _originalRole == 'instructor' && _activeType != 'Evento')
          Align(
            alignment: Alignment.centerLeft,
            child: FilterChip(
              label: const Text('Mis asignadas'),
              selected: _assignedOnly,
              onSelected: _loading ? null : (value) {
                setState(() { _assignedOnly = value; _state = 'Todos'; });
                _load();
              },
            ),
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
                    title: _activeType == 'Evento' ? 'Total de eventos' : _activeType == 'Exposición' ? 'Total de foros' : _activeType == 'Curso' ? 'Total de cursos' : 'Total de talleres',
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
                hintText: switch (_activeType) {
                  'Evento' => 'Buscar eventos…',
                  'Taller' => 'Buscar talleres…',
                  'Exposición' || 'Foro' => 'Buscar foros…',
                  _ => 'Buscar actividades…',
                },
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
                      ? '$status (${events.length})'
                      : '$status (${events.where((e) => PortalApi.apiState(e['estado']) == PortalApi.apiState(status)).length})',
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
        if (_showShiftBanner && widget.onConfigureShift != null)
          panel(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Define tu turno para filtrar talleres y foros presenciales según tu horario.'),
                TextButton(
                  onPressed: widget.onConfigureShift,
                  child: const Text('Configurar turno'),
                ),
              ],
            ),
          ),
        if (!widget.adminMode && _usesActivityCards(_activeType))
          LayoutBuilder(
            builder: (context, constraints) {
              const gap = 16.0;
              final width = constraints.maxWidth >= 850
                  ? (constraints.maxWidth - gap) / 2
                  : constraints.maxWidth;
              return Wrap(
                spacing: gap,
                runSpacing: gap,
                children: [
                  for (final event in items)
                    SizedBox(width: width, child: _eventCard(event)),
                ],
              );
            },
          )
        else
          for (final event in items) _eventCard(event),
      ],
    );
  }
}

class EventDetail extends StatefulWidget {
  final Object id;
  final String? type;
  final bool adminMode;

  final String originalRole;

  const EventDetail({
    super.key,
    required this.id,
    this.type,
    this.adminMode = false,
    this.originalRole = '',
  });

  @override
  State<EventDetail> createState() => _EventDetailState();
}

class _EventDetailState extends State<EventDetail> {
  Map<String, dynamic>? _event;

  String? _error;
  Map<String, dynamic>? _myEnrollment;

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
        await PortalApi.publicDetail(widget.id, widget.type ?? 'Evento'),
      );

      if (mounted) {
        setState(() {
          _event = data;
          _myEnrollment = null;
          _error = null;
        });
      }
      if (!widget.adminMode && data['ya_inscrito'] == true) {
        try {
          final history = await PortalApi.myEnrollments();
          final macro = PortalApi.apiType(data['tipo']) == 'evento';
          final entries = records(history[macro ? 'eventos' : 'actividades']);
          final entry = entries.where((item) =>
              item[macro ? 'macro_evento_id' : 'actividad_id'] == widget.id.toString() &&
              item['estado_inscripcion'] != 'cancelada').firstOrNull;
          if (mounted) setState(() => _myEnrollment = entry);
        } catch (_) {
          // Keep the activity available if its separate enrollment request fails.
        }
      }
    } catch (e) {
      if (mounted) {
        setState(() => _error = errorText(e));
      }
    }
  }

  Future<void> _proposeTopic(String title) async {
    const recipient = String.fromEnvironment('COURSE_PROPOSALS_EMAIL');
    if (recipient.trim().isEmpty) {
      notice(context, 'Falta configurar el correo de propuestas.');
      return;
    }
    final subject = Uri.encodeComponent('Propuesta de tema para $title');
    final uri = Uri(scheme: 'mailto', path: recipient.trim(), query: 'subject=$subject');
    try {
      if (await launchUrl(uri)) return;
    } catch (_) {
      // El dispositivo puede no tener un cliente de correo configurado.
    }
    if (mounted) notice(context, 'No se pudo abrir la aplicación de correo.');
  }

  // REGISTRAR O CANCELAR ASISTENCIA

  Future<void> _attend() async {
    final event = _event;
    if (widget.adminMode || _busy || event == null ||
        event['puede_inscribirse'] != true) return;
    final macro = PortalApi.apiType(event['tipo']) == 'evento';
    if (macro && PortalApi.apiState(event['estado']) != 'publicado') return;

    setState(() => _busy = true);
    try {
      Map<String, dynamic>? selection = {};
      if (!macro) {
        final options = await PortalApi.enrollmentOptions(widget.id);
        if (!mounted) return;
        selection = await enrollmentSelection(context, options);
      }
      if (!mounted || selection == null) return;
      final receipt = await PortalApi.enroll(
        widget.id, macro: macro, selection: selection,
      );
      if (!mounted) return;
      await _load();
      if (!mounted) return;
      final code = enrollmentFolio(receipt['folio']);
      final parentCode = enrollmentFolio(receipt['folio_evento_padre']);
      final enrolledInParent = receipt['auto_inscrito_evento_padre'] == true;
      final viewEnrollments = await showDialog<bool>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          title: const Text('Inscripción confirmada'),
          content: Text([
            enrollmentStatus(receipt['estado']),
            if (code != null) 'Folio: $code',
            if (enrolledInParent) 'También te inscribimos automáticamente al evento padre.',
            if (enrolledInParent && parentCode != null) 'Folio del evento: $parentCode',
          ].join('\n')),
          actions: [
            TextButton(onPressed: () => Navigator.pop(dialogContext),
                child: const Text('Cerrar')),
            FilledButton(onPressed: () => Navigator.pop(dialogContext, true),
                child: const Text('Mis inscripciones')),
          ],
        ),
      );
      if (mounted && viewEnrollments == true) {
        await Navigator.push(context, MaterialPageRoute(
          builder: (_) => const MyEnrollmentsPage(),
        ));
        if (mounted) await _load();
      }
    } catch (error) {
      if (!mounted) return;
      notice(context, errorText(error));
      if (error is PortalRequestError &&
          const {'ya_inscrito_evento', 'ya_inscrito_actividad', 'cupo_lleno'}.contains(error.code)) {
        await _load();
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  // ENVIAR SOLICITUD

  Future<void> _apply() async {
   if (widget.adminMode ||
        _busy ||
        _event?['puede_postularse'] != true ||
        _event?['solo_lectura'] == true) {
      return;
    }   

    final data = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (_) => const ApplicationDialog(),
    );

    if (data == null || !mounted || _busy || widget.adminMode) {
      return;
    }

    setState(() => _busy = true);

    try {
      await PortalApi.applyForActivity(widget.id, data);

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
    if (_busy || _event == null || !widget.adminMode || _event?['solo_lectura'] == true) {
      return;
    }

    final event = _event!;
    final tipo = _activityLabel(event['tipo']);

    final isMacro = event['tipo'] == 'Evento';

    final confirmed = await showDialog<bool>(
      context: context,

      builder: (dialogContext) => AlertDialog(
        title: isMacro ? const Text('Cancelar evento') : Text('Eliminar $tipo'),

        content: isMacro
            ? const Text('El evento quedará Cancelado y seguirá visible en el historial administrativo.')
            : Text(
          '¿Seguro que deseas eliminar el $tipo '
          '"${event['titulo']}"? '
          'Esta acción no se puede deshacer.',
        ),

        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),

            child: const Text('Volver'),
          ),

          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: Colors.red,
              foregroundColor: Colors.white,
            ),

            onPressed: () => Navigator.pop(dialogContext, true),

            child: Text(isMacro ? 'Cancelar evento' : 'Eliminar'),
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
    final sub = records(_event!['subeventos'] ?? [])[index];
    if (sub['id'] == null) return;
    await Navigator.push(context, MaterialPageRoute(
      builder: (_) => EventDetail(
        id: sub['id'],
        type: sub['tipo'],
        adminMode: widget.adminMode,
        originalRole: widget.originalRole,
      ),
    ));
    if (mounted) await _load();
  }

  // DISEÑO DE LA VENTANA

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    final e = _event;

    if (e == null || _error != null) {
      return PortalScaffold(
        showDataNotice: false,
        title: 'Actividad',

        child: _error != null
            ? errorPanel(_error!, _load)
            : const Center(child: CircularProgressIndicator()),
      );
    }

    final tipo = _activityLabel(e['tipo']);

    final full = e['cupo_ilimitado'] != true && e['disponibles'] == 0;
    final isMacro = PortalApi.apiType(e['tipo']) == 'evento';
    final alreadyEnrolled = e['ya_inscrito'] == true;
    final canEnroll = e['puede_inscribirse'] == true && !alreadyEnrolled &&
        (!isMacro || PortalApi.apiState(e['estado']) == 'publicado');

    final isAdmin = widget.adminMode;
    final useSummaryStrip = _usesActivityCards(tipo);
    final colors = Theme.of(context).colorScheme;
    final status = e['estado']?.toString() ?? '';
    final dark = Theme.of(context).brightness == Brightness.dark;
    final statusColor = switch (status.toLowerCase()) {
      'cancelado' || 'cancelada' => colors.error,
      'publicado' || 'publicada' =>
        dark ? const Color(0xFF80E0AD) : const Color(0xFF17633F),
      _ => colors.onSecondaryContainer,
    };
    final rawEnrolled = e['inscritos'];
    final enrolled = rawEnrolled is num ? rawEnrolled : 0;
    final rawCapacity = e['cupo'];
    final capacity = rawCapacity is num ? rawCapacity : 0;
    final unlimited = e['cupo_ilimitado'] == true;
    final available = e['disponibles'];
    final enrollmentLabel = unlimited
        ? '$enrolled inscritos · Cupo ilimitado'
        : available == null
            ? '$enrolled inscritos'
            : '$enrolled inscritos · $available lugares disponibles';

    Widget detailItem(IconData icon, String text) {
      return Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 17, color: colors.onSurfaceVariant),
          const SizedBox(width: 6),
          Flexible(child: Text(text)),
        ],
      );
    }

    final metadata = Wrap(
      spacing: 18,
      runSpacing: 12,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        if (e['dificultad_etiqueta'] != null)
          badge(e['dificultad_etiqueta'].toString()),
        if (e['fecha'] != null)
          detailItem(Icons.calendar_today_outlined, eventDate(e['fecha'])),
        if (e['fecha_fin'] != null)
          detailItem(Icons.schedule_outlined, 'Fin: ${eventDate(e['fecha_fin'])}'),
        if (e['lugar'] != null)
          detailItem(Icons.location_on_outlined, 'Lugar: ${e['lugar']}'),
        if (useSummaryStrip)
          detailItem(Icons.people_outline, enrollmentLabel)
        else if (unlimited)
          const Text('Cupo: ilimitado'),
        if (capacity > 0 && !unlimited)
          Text('Cupo: $capacity personas'),
        if (e['pin_asistencia'] != null &&
            e['pin_asistencia'].toString().isNotEmpty)
          detailItem(Icons.lock_outline, 'PIN de asistencia: ${e['pin_asistencia']}'),
        if (e['puntos_xp'] != null && (isAdmin || e['genera_xp'] == true))
          detailItem(Icons.star_outline, 'Experiencia: ${e['puntos_xp']} XP'),
      ],
    );

    return PortalScaffold(
      showDataNotice: false,
      title: tipo[0].toUpperCase() + tipo.substring(1),

      child: panel(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,

          children: [
            if (useSummaryStrip) ...[
              ClipRRect(
                borderRadius: BorderRadius.circular(14),
                child: ActivityCover(url: e['portada_url'], ratio: 3),
              ),
              const SizedBox(height: 20),
            ],
            // NOMBRE Y ESTADO

            Wrap(
              alignment: WrapAlignment.spaceBetween,

              spacing: 12,
              runSpacing: 8,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                heading('${e['titulo']}'),
                if (useSummaryStrip)
                  DecoratedBox(
                    decoration: BoxDecoration(
                      color: statusColor.withValues(alpha: 0.14),
                      borderRadius: BorderRadius.circular(20),
                    ),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                      child: Text(status, style: TextStyle(
                        color: statusColor, fontWeight: FontWeight.w600,
                      )),
                    ),
                  )
                else
                  badge(status),
              ],
            ),

            Text('${e['descripcion']}'),

            const SizedBox(height: 24),

            if (useSummaryStrip)
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                decoration: BoxDecoration(
                  color: colors.surfaceContainerHighest.withValues(alpha: 0.45),
                  border: Border.all(color: colors.outlineVariant),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: metadata,
              )
            else
              metadata,

            const SizedBox(height: 22),

            if (!useSummaryStrip) ...[
              Text(enrollmentLabel),
              const SizedBox(height: 10),
            ],

            if (!unlimited && capacity > 0)
              LinearProgressIndicator(
                value: (enrolled / capacity).clamp(0, 1).toDouble(),
                color: full ? colors.error : UnixColors.link,
                borderRadius: BorderRadius.circular(8),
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

            if (e['tipo'] == 'Curso') ...[
              heading('Contenido del curso'),
              for (final block in records(e['contenido_bloques'] ?? []))
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: block['tipo'] == 'enlace'
                      ? TextButton(onPressed: () => openPortalLink(context, '${block['contenido'] ?? ''}'), child: Text('${block['contenido'] ?? ''}'))
                      : Text('${block['contenido'] ?? ''}'),
                ),
            ],

            if (e['solo_lectura'] == true)
              muted('Actividad en modo consulta histórica.'),
            if (e['es_expositor_aprobado'] == true)
              badge('Expositor aprobado'),
            if (e['cupo_expositores_max'] is num) ...[
              const SizedBox(height: 12),
              SpeakerCapacity(
                maximum: e['cupo_expositores_max'],
                approved: e['expositores_aprobados'],
                available: e['cupos_expositores_disponibles'],
              ),
              const SizedBox(height: 12),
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

            if (useSummaryStrip) ...[
              const Divider(height: 24),
              const SizedBox(height: 4),
            ],

            // BOTONES SEGÚN EL ROL
            Wrap(
              spacing: 12,
              runSpacing: 12,

              children: [
                if (!isAdmin && widget.originalRole == 'instructor' &&
                    PortalApi.apiType(e['tipo']) == 'evento' &&
                    PortalApi.apiState(e['estado']) == 'borrador')
                  OutlinedButton.icon(
                    onPressed: _busy ? null : () => _proposeTopic('${e['titulo'] ?? 'Evento'}'),
                    icon: const Icon(Icons.mail_outline),
                    label: const Text('Proponer tema'),
                  ),
                // BOTONES EXCLUSIVOS DEL SUPER ADMIN

                if (isAdmin) ...[
                  OutlinedButton.icon(
                    onPressed: _busy || e['solo_lectura'] == true ? null : () async {
                      try {
                        final detail = await PortalApi.adminDetail(e['id'], e['tipo']);
                        if (!mounted) return;
                        final result = await Navigator.push(context, MaterialPageRoute(
                          builder: (_) => EventEditor(
                            event: detail,
                            defaultType: detail['tipo'],
                            isSubevent: detail['es_subevento'] == true,
                          ),
                        ));
                        if (!mounted) return;
                        if (result is Map<String, dynamic> && detail['es_subevento'] == true) {
                          await PortalApi.saveSubevent(detail['macro_evento_id'], result, id: detail['id']);
                        }
                        if (mounted) await _load();
                      } catch (error) {
                        if (mounted) notice(context, errorText(error));
                      }
                    },
                    icon: const Icon(Icons.edit_outlined),
                    label: const Text('Editar'),
                  ),
                  OutlinedButton.icon(
                    style: OutlinedButton.styleFrom(foregroundColor: Colors.red,
                      side: const BorderSide(color: Colors.red)),
                    onPressed: _busy || e['solo_lectura'] == true ? null : _deleteActivity,
                    icon: const Icon(Icons.delete_outline),
                    label: Text(e['tipo'] == 'Evento' ? 'Cancelar evento' : 'Eliminar'),
                  ),
                ]
                // BOTONES EXCLUSIVOS DE PARTICIPANTES
                else ...[
                  if (_myEnrollment?['puede_hacer_checkin'] == true)
                    FilledButton.icon(
                      onPressed: _busy ? null : () async {
                        await Navigator.push(context, MaterialPageRoute(
                          builder: (_) => CheckinPage(id: widget.id, initial: _myEnrollment!),
                        ));
                        if (mounted) await _load();
                      },
                      icon: const Icon(Icons.location_on_outlined),
                      label: const Text('Registrar asistencia'),
                    ),
                  if (alreadyEnrolled)
                    OutlinedButton.icon(
                      onPressed: _busy ? null : () async {
                        await Navigator.push(context, MaterialPageRoute(
                          builder: (_) => const MyEnrollmentsPage(),
                        ));
                        if (mounted) await _load();
                      },
                      icon: const Icon(Icons.assignment_turned_in_outlined),
                      label: Text(enrollmentStatus(
                        _myEnrollment?['estado_inscripcion'] ?? e['mi_estado_inscripcion'],
                      )),
                    )
                  else
                    FilledButton.icon(
                      onPressed: _busy || !canEnroll ? null : _attend,
                      icon: const Icon(Icons.event_available),
                      label: Text(isMacro ? 'Inscribirme al evento' : 'Inscribirme'),
                    ),
                ],
                if (e['puede_gestionar_solicitudes'] == true)
                  OutlinedButton.icon(
                    onPressed: _busy ? null : () async {
                      await Navigator.push(context, MaterialPageRoute(
                        builder: (_) => EventApplications(event: e),
                      ));
                      if (mounted) await _load();
                    },
                    icon: const Icon(Icons.people_outline),
                    label: const Text('Revisar solicitudes'),
                  ),
                if (!isAdmin && e['puede_postularse'] == true && e['solo_lectura'] != true)
                  OutlinedButton.icon(
                    onPressed: _busy ? null : _apply,
                    icon: const Icon(Icons.mic_none),
                    label: const Text('Quiero ser Expositor'),
                  ),
              ],
            ),

            if (enrollmentFolio(_myEnrollment?['folio']) case final code?)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: SelectableText('Folio: $code'),
              ),

            if (!isAdmin && isMacro && PortalApi.apiState(e['estado']) == 'reclutando')
              Padding(
                padding: const EdgeInsets.only(top: 14),
                child: muted('Convocatoria abierta. Podrás inscribirte cuando se publique el evento.'),
              ),

            if (!isAdmin && !canEnroll && !alreadyEnrolled &&
                (e['motivo_bloqueo']?.toString().isNotEmpty ?? false))
              Padding(
                padding: const EdgeInsets.only(top: 14),
                child: muted(e['motivo_bloqueo'].toString()),
              ),

            if (!isAdmin && e['mi_solicitud'] is Map)
              Padding(
                padding: const EdgeInsets.only(top: 14),

                child: Text(
                  'Solicitud de expositor: '
                  '${applicationStatus(e['mi_solicitud']['estado'])}',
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
  late final TextEditingController _pin;

  final _coverUrl = TextEditingController();

  final _search = TextEditingController();

  late DateTime _date;
  DateTime? _endDate;
  bool _hasStartDate = true;
  late String _state, _type;
  late String _difficulty;
  static const _difficultyLabels = {
    'basico': 'Básico',
    'intermedio': 'Intermedio',
    'avanzado': 'Avanzado',
  };

  String get _typeLabel => _type == 'Exposición' ? 'foro' : _type.toLowerCase();

  List<Map<String, dynamic>> _instructors = [];
  List<Map<String, dynamic>> _selected = [];
  Object? _backupInstructorId;
  String? _backupInstructorName;
  List<Map<String, dynamic>> _subevents = [];

  final _content = <Map<String, dynamic>>[];

  List<String> _places = [];

  int _catalogRevision = 0;
  bool _loading = true;
  bool _saving = false;
  bool _unlimited = false;

  String? _error;

  bool get _permitePin =>
      const {'taller', 'foro'}.contains(PortalApi.apiType(_type));

  void _generarPin() {
    final random = Random.secure();
    _pin.text = random.nextInt(1000000).toString().padLeft(6, '0');
  }

  @override
  void initState() {
    super.initState();

    final e = widget.event;

    _coverUrl.text = coverUri(e?['portada_url'])?.toString() ?? '';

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

    // NUEVO: PIN DE ASISTENCIA
    _pin = TextEditingController(
      text: e?['pin_asistencia']?.toString() ?? '',
    );

    _date = DateTime.tryParse(
          '${e?['fecha'] ?? ''}',
        )?.toLocal() ??
        widget.initialDate ??
        DateTime.now().add(const Duration(days: 1));

    _hasStartDate = e == null || e['fecha'] != null || widget.initialDate != null;
    _endDate = DateTime.tryParse('${e?['fecha_fin'] ?? ''}')?.toLocal();
    _state = PortalApi.stateLabel(e?['estado']);

    _type = e?['tipo'] ?? widget.defaultType;

    final difficulty = e?['dificultad'];

    _difficulty = _difficultyLabels.containsKey(difficulty)
        ? difficulty.toString()
        : 'basico';

    if (widget.isSubevent) {
      _type = switch (_type.toLowerCase()) {
        'taller' => 'Taller',
        'curso' => 'Curso',
        'foro' || 'exposición' || 'exposicion' => 'Exposición',
        _ => 'Taller',
      };
    }

    final responsables = records(e?['encargados']);
    _selected = [
      ...responsables.where((r) => r['tipo_responsabilidad'] == 'titular'),
      ...responsables.where((r) => r['tipo_responsabilidad'] != 'titular'),
    ];
    _backupInstructorId = e?['instructor_respaldo_id'];
    final respaldo = e?['instructor_respaldo'];
    if (respaldo is Map) {
      _backupInstructorName = respaldo['nombre_completo']?.toString();
    }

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
    _pin.dispose();
    _search.dispose();
    _coverUrl.dispose();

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
    if (sub['id'] == null) {
      notice(context, 'Guarda el evento para consultar solicitudes.');
      return;
    }
    try {
      final detail = await PortalApi.publicDetail(sub['id'], sub['tipo']);
      if (!mounted) return;
      if (detail['puede_gestionar_solicitudes'] != true) {
        notice(context, 'No tienes permiso para gestionar solicitudes.');
        return;
      }
      await Navigator.push(context, MaterialPageRoute(
        builder: (_) => EventApplications(event: detail),
      ));
      if (!mounted) return;
      final refreshed = await PortalApi.publicDetail(sub['id'], sub['tipo']);
      if (mounted) setState(() => _subevents[index] = refreshed);
    } catch (e) {
      if (mounted) notice(context, errorText(e));
    }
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
                  onPressed: _saving || (sub['id'] != null && (sub['solo_lectura'] == true || ['Finalizado', 'Cancelado'].contains(sub['estado']))) ? null : () => _editSubevent(index),

                  icon: const Icon(Icons.edit_outlined),

                  label: const Text('Editar'),
                ),

                // SOLICITUDES
                if (sub['puede_gestionar_solicitudes'] == true || (sub['id'] != null && sub['permite_solicitudes'] == true))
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

                  onPressed: _saving || (sub['id'] != null && (sub['solo_lectura'] == true || ['Finalizado', 'Cancelado'].contains(sub['estado']))) ? null : () => _deleteSubevent(index),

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

    final isMacro = widget.event?['tipo'] == 'Evento';

    final confirmed = await showDialog<bool>(
      context: context,

      builder: (dialogContext) => AlertDialog(
        title: isMacro ? const Text('Cancelar evento') : Text('Eliminar $_typeLabel'),

        content: isMacro
            ? const Text('El evento quedará Cancelado y seguirá visible en el historial administrativo.')
            : Text(
          '¿Seguro que deseas eliminar el $_typeLabel '
          '"${_title.text.trim()}"? '
          'Esta acción no se puede deshacer.',
        ),

        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),

            child: const Text('Volver'),
          ),

          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: Colors.red,
              foregroundColor: Colors.white,
            ),

            onPressed: () => Navigator.pop(dialogContext, true),

            child: Text(isMacro ? 'Cancelar evento' : 'Eliminar'),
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

  Future<bool?> _confirmEventClosure(EventClosureConfirmation error) {
    return showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Finalizar evento'),
        content: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              const Text('Al finalizar el evento se cerrarán actividades hijas.'),
              for (final activity in error.activities)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(
                    '${activity['titulo'] ?? 'Actividad'} — '
                    '${switch (activity['accion_al_confirmar']) {
                      'cancelado' => 'Se cancelará',
                      'finalizado' => 'Se finalizará',
                      _ => 'Se cerrará',
                    }}',
                  ),
                ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Volver'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Confirmar cierre'),
          ),
        ],
      ),
    );
  }

  Future<void> _save() async {
    if (_saving || (widget.event?['id'] != null && (widget.event?['solo_lectura'] == true || ['Finalizado', 'Cancelado'].contains(widget.event?['estado']))) || !_key.currentState!.validate()) {
      return;
    }

    final state = _state;
    final cover = _coverUrl.text.trim();

    if (_type != 'Curso' && _endDate != null && (!_hasStartDate || _endDate!.isBefore(_date))) {
      notice(context, 'Selecciona una fecha inicial y una fecha final igual o posterior.');
      return;
    }
    final isMacroEvent = _type == 'Evento';
    final titular = _selected.firstOrNull;
    final titularInstructorId = titular?['instructor_id'];
    final backupId = _backupInstructorId ?? titularInstructorId;
    if (!isMacroEvent && titular == null) {
      notice(context, 'Selecciona un responsable titular.');
      return;
    }
    if (!isMacroEvent && backupId == null) {
      notice(context, 'Selecciona un instructor de respaldo.');
      return;
    }
    setState(() => _saving = true);

    try {
      final capacity = isMacroEvent || _unlimited
          ? 30
          : int.parse(_capacity.text.trim());

      final data = <String, dynamic>{
        'titulo': _title.text.trim(),

        'descripcion': _description.text.trim(),

        'lugar': _type == 'Curso'
            ? _online
            : _normalizePlace(_place.text),


        'fecha': _hasStartDate ? _date.toUtc().toIso8601String() : null,
        'fecha_fin': _type == 'Curso' ? null : _endDate?.toUtc().toIso8601String(),

        'tipo': _type,

        'estado': state,
        'portada_url': cover.isEmpty ? null : cover,
        'dificultad': _difficulty,

        if (_permitePin && _pin.text.trim().isNotEmpty)
          'pin_asistencia': _pin.text.trim(),

        if (!isMacroEvent) ...{
          'cupo': capacity,
          'cupo_ilimitado': _unlimited,
          'instructor_id': titularInstructorId,
          'instructor_respaldo_id': backupId,
          'responsables': [
            for (final (index, persona) in _selected.indexed)
              {
                'usuario_id': persona['usuario_id'],
                'tipo_responsabilidad': index == 0 ? 'titular' : 'colaborador',
              },
          ],
          'puntos_xp': int.parse(_xp.text.trim()),
        },

        if (!widget.isSubevent && _type == 'Evento')
          'subeventos': _subevents,

        if (!widget.isSubevent && _type == 'Curso')
          'contenido_bloques': _content,
      };

      // GUARDAR SUBEVENTO DENTRO DEL EVENTO PRINCIPAL.

      if (widget.isSubevent) {
        final subevent = <String, dynamic>{
          ...?widget.event,
          ...data,

          'encargados': [
            for (final (index, persona) in _selected.indexed)
              {
                ...persona,
                'tipo_responsabilidad': index == 0 ? 'titular' : 'colaborador',
              },
          ],
          'instructor_respaldo': {
            'instructor_id': backupId,
            'nombre_completo': _backupInstructorId == null
              ? (titular?['nombre'])
              : _backupInstructorName,
          },

          'inscritos': widget.event?['inscritos'] ?? 0,

          if (widget.event?.containsKey('cupo_maximo') == true)
            'cupo_maximo': capacity,
        };

        if (!_permitePin) subevent.remove('pin_asistencia');

        if (mounted) {
          Navigator.pop(context, subevent);
        }

        return;
      }

      // GUARDAR ACTIVIDAD PRINCIPAL.

      final event = widget.event;

      final id = event?['id'];
      try {
        await PortalApi.saveAdmin(data, id: id);
      } on EventClosureConfirmation catch (error) {
        if (!isMacroEvent || id == null || state != 'Finalizado') rethrow;
        if (!mounted) return;

        final confirmed = await _confirmEventClosure(error);
        if (!mounted || confirmed != true) return;

        await PortalApi.saveAdmin(
          {...data, 'confirmar_cierre_activas': true},
          id: id,
        );
      }

      if (mounted) {
        Navigator.pop(context, _type);
      }
    } on PublicationPinRequired {
      if (mounted) notice(context, 'Ingresa un PIN de 6 dígitos para publicar.');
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

  Widget _coverEditor() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        TextFormField(
          controller: _coverUrl,
          enabled: !_saving,
          maxLength: 500,
          keyboardType: TextInputType.url,
          onChanged: (_) => setState(() {}),
          decoration: const InputDecoration(
            labelText: 'URL de portada (opcional)',
            hintText: 'https://…',
            prefixIcon: Icon(Icons.link),
          ),
          validator: (value) {
            final url = value?.trim() ?? '';
            if (url.length > 500) return 'Usa hasta 500 caracteres.';
            if (url.isNotEmpty && coverUri(url) == null) {
              return 'Ingresa un enlace HTTP o HTTPS válido.';
            }
            return null;
          },
        ),
        const SizedBox(height: 12),
        const Text('Vista previa en el catálogo'),
        const SizedBox(height: 8),
        ClipRRect(
          borderRadius: BorderRadius.circular(14),
          child: ActivityCover(url: _coverUrl.text),
        ),
        if (_coverUrl.text.isNotEmpty)
          TextButton.icon(
            onPressed: _saving ? null : () => setState(_coverUrl.clear),
            icon: const Icon(Icons.delete_outline),
            label: const Text('Quitar portada'),
          ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    final q = _search.text.trim().toLowerCase();

    final matches = _instructors
        .where(
          (i) =>
              i['usuario_id'] != null &&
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
          TextButton(onPressed: () => setState(() { _hasStartDate = false; _endDate = null; }), child: const Text('Sin fecha inicial')),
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

        // DIFICULTAD
        DropdownButtonFormField<String>(
          initialValue: _difficulty,
          decoration: InputDecoration(
            labelText: 'Dificultad',
            helperText: _type == 'Evento' ? 'Informativa para el evento' : null,
          ),
          items: _difficultyLabels.entries.map((entry) =>
            DropdownMenuItem(value: entry.key, child: Text(entry.value)),
          ).toList(),
          onChanged: _saving ? null : (value) {
            if (value == null) return;
            setState(() => _difficulty = value);
          },
        ),
        const SizedBox(height: 16),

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
                    if ((_type == 'Curso' && _state == 'Reclutando') ||
                        (_type == 'Evento' && _state == 'En curso')) {
                      _state = 'Borrador';
                    }
                  });
                },
        ),

        const SizedBox(height: 16),

        // LUGAR O MODALIDAD
        if (_type == 'Curso')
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

          items: ['Borrador', if (_type != 'Curso' || _state == 'Reclutando') 'Reclutando', 'Publicado', if (_type != 'Evento' || _state == 'En curso') 'En curso', 'Finalizado', if (_state == 'Cancelado') 'Cancelado'].map((s) {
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
            for (final (index, i) in _selected.indexed)
              InputChip(
                label: Text('${index == 0 ? 'Titular' : 'Colaborador'}: ${i['nombre']}'),

                onDeleted: () {
                  setState(() {
                    _selected.removeAt(index);
                  });
                },
              ),
          ],
        ),

        muted(
          'Instructor de respaldo: ${_backupInstructorName ?? (_selected.firstOrNull?['instructor_id'] != null ? _selected.first['nombre'] : 'Selecciona un instructor')}',
        ),
        if (_backupInstructorId != null)
          TextButton(
            onPressed: () => setState(() {
              _backupInstructorId = null;
              _backupInstructorName = null;
            }),
            child: const Text('Usar el titular como respaldo'),
          ),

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

                        trailing: PopupMenuButton<String>(
                          tooltip: 'Asignar función',
                          onSelected: (role) {
                            setState(() {
                              if (role == 'respaldo') {
                                _backupInstructorId = i['instructor_id'];
                                _backupInstructorName = i['nombre']?.toString();
                              } else if (role == 'titular') {
                                _selected.removeWhere(
                                  (r) => r['usuario_id'] == i['usuario_id'],
                                );
                                _selected.insert(0, i);
                              } else {
                                _selected.add(i);
                              }
                            });
                          },
                          itemBuilder: (_) => [
                            const PopupMenuItem(
                              value: 'titular',
                              child: Text('Asignar como titular'),
                            ),
                            if (_selected.isNotEmpty &&
                                !_selected.any((r) => r['usuario_id'] == i['usuario_id']))
                              const PopupMenuItem(
                                value: 'colaborador',
                                child: Text('Agregar como colaborador'),
                              ),
                            const PopupMenuItem(
                              value: 'respaldo',
                              child: Text('Asignar como respaldo'),
                            ),
                          ],
                        ),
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

        // PIN DE ASISTENCIA
        if (_permitePin) ...[
          panel(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Row(
                  children: [
                    Icon(Icons.lock_outline, color: portalOrange),
                    SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'PIN de asistencia',
                        style: TextStyle(fontWeight: FontWeight.w700),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                muted('Genera un código de seis dígitos para registrar asistencia.'),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _pin,
                  enabled: !_saving,
                  maxLength: 6,
                  keyboardType: TextInputType.number,
                  inputFormatters: [
                    FilteringTextInputFormatter.digitsOnly,
                  ],
                  decoration: const InputDecoration(
                    labelText: 'PIN de asistencia',
                    prefixIcon: Icon(Icons.lock_outline),
                  ),
                  validator: (value) {
                    final pin = value?.trim() ?? '';
                    if (pin.isEmpty &&
                        (_state == 'Publicado' || _state == 'En curso')) {
                      return 'Ingresa un PIN de 6 dígitos para publicar.';
                    }
                    if (pin.isEmpty) return null;
                    if (!RegExp(r'^\d{6}$').hasMatch(pin)) {
                      return 'El PIN debe tener 6 dígitos';
                    }
                    return null;
                  },
                ),
                OutlinedButton.icon(
                  onPressed: _saving ? null : _generarPin,
                  icon: const Icon(Icons.refresh),
                  label: const Text('Generar PIN'),
                ),
              ],
            ),
          ),
          const SizedBox(height: 18),
        ],

        // PUNTOS DE EXPERIENCIA

        if (_type != 'Evento')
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
          absorbing: _saving || (widget.event?['id'] != null && (widget.event?['solo_lectura'] == true || ['Finalizado', 'Cancelado'].contains(widget.event?['estado']))),

          child: Column(
            children: [
              if (_saving) const LinearProgressIndicator(),

              panel(
                child: LayoutBuilder(
                  builder: (ctx, c) {
                    final isEvent = _type == 'Evento';
                    final side = isEvent ? _coverEditor() : people;
                    final mainFields = !isEvent
                        ? Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              info,
                              const SizedBox(height: 20),
                              panel(child: _coverEditor()),
                            ],
                          )
                        : info;

                    if (c.maxWidth < 750) {
                      return Column(
                        children: [
                          mainFields,
                          const SizedBox(height: 28),
                          side,
                        ],
                      );
                    }

                    return Row(
                      crossAxisAlignment: CrossAxisAlignment.start,

                      children: [
                        Expanded(child: mainFields),

                        const SizedBox(width: 28),
                        Expanded(child: side),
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
                        'Añade y administra los talleres, cursos y foros del evento principal.'
                        '${widget.event == null ? '' : ' Los cambios de los subeventos se guardan inmediatamente.'}',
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

                    label: Text(widget.event?['tipo'] == 'Evento' ? 'Cancelar evento' : 'Eliminar'),
                  ),

                FilledButton(
                  onPressed: _saving || (widget.event?['id'] != null && (widget.event?['solo_lectura'] == true || ['Finalizado', 'Cancelado'].contains(widget.event?['estado']))) ? null : _save,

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