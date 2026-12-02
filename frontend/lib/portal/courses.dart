import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:file_selector/file_selector.dart';
import '../theme/unix_theme.dart';
import 'api.dart';
import 'events.dart' show EventEditor, EventDetail;
import 'ui.dart';
import 'video.dart';

// Lecciones de demostración compartidas entre las vistas de administración y alumno.
// Se mantienen en memoria durante la sesión; todavía no se guardan en el backend.
final Map<String, List<Map<String, dynamic>>> _demoLessonsStore = {};

class PortalCourses extends StatefulWidget {
  final bool adminMode;
  final VoidCallback? onCreate;
  final String? levelFilter;

  const PortalCourses({
    super.key,
    this.onCreate,
    this.adminMode = false,
    this.levelFilter,
  });

  @override
  State<PortalCourses> createState() => _PortalCoursesState();
}

class _PortalCoursesState extends State<PortalCourses> {
  List<Map<String, dynamic>> _courses = [];

  bool _loading = true;
  bool _deleting = false;

  String? _error;
  String _query = '';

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
        widget.adminMode
            ? await PortalApi.adminList('Curso')
            : await PortalApi.request('cursos/'),
      );

      if (mounted) {
        setState(() => _courses = data);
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

  // CREAR O EDITAR CURSO

  Future<void> _edit([Map<String, dynamic>? course]) async {
    if (widget.adminMode) {
      try {
        final detail = course == null
            ? null
            : await PortalApi.adminDetail(course['id'], 'Curso');
        if (!mounted) return;
        await Navigator.push(
          context,
          MaterialPageRoute(
            builder: (_) => EventEditor(event: detail, defaultType: 'Curso'),
          ),
        );
        if (mounted) await _load();
      } catch (e) {
        if (mounted) notice(context, errorText(e));
      }
      return;
    }
    final data = await courseForm(context, course);

    if (data == null || !mounted) return;

    try {
      if (data['__delete__'] == true && course != null) {
        await _removeCourse(course);
      } else {
        await PortalApi.request(
          course == null ? 'cursos/' : 'cursos/${course['id']}/',

          method: course == null ? 'POST' : 'PATCH',

          data: data,
        );

        if (mounted) await _load();
      }
    } catch (e) {
      if (mounted) {
        notice(context, errorText(e));
      }
    }
  }

  // ELIMINAR CURSO

  Future<void> _removeCourse(Map<String, dynamic> course) async {
    if (_deleting || !mounted) return;

    setState(() => _deleting = true);

    try {
      if (widget.adminMode) {
        await PortalApi.deleteAdmin(course['id'], 'Curso');
      } else {
        await PortalApi.request('cursos/${course['id']}/', method: 'DELETE');
      }

      if (mounted) await _load();
    } catch (error) {
      if (mounted) {
        notice(context, errorText(error));
      }
    } finally {
      if (mounted) {
        setState(() => _deleting = false);
      }
    }
  }

  Future<void> _deleteCourse(Map<String, dynamic> course) async {
    if (_deleting) return;

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Eliminar curso'),

        content: Text(
          '¿Seguro que deseas eliminar el curso '
          '"${course['titulo']}"? '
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

    if (confirmed != true || !mounted) return;

    await _removeCourse(course);
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    final scheme = Theme.of(context).colorScheme;

    final courses = _courses.where((c) {
      final isPublished = widget.adminMode || c['publicado'] == true;

      final matchesSearch = '${c['titulo'] ?? ''}'.toLowerCase().contains(
        _query,
      );

      final courseLevel = '${c['nivel'] ?? ''}'.trim().toLowerCase();

      final selectedLevel = widget.levelFilter?.trim().toLowerCase();

      final matchesLevel =
          selectedLevel == null ||
          selectedLevel.isEmpty ||
          courseLevel == selectedLevel;

      return isPublished && matchesSearch && matchesLevel;
    }).toList();

    return LayoutBuilder(
      builder: (context, constraints) {
        final availableWidth = constraints.maxWidth.isFinite
            ? constraints.maxWidth
            : 900.0;
        final columns = availableWidth >= 1050
            ? 3
            : availableWidth >= 620
            ? 2
            : 1;
        const spacing = 16.0;
        final cardWidth = (availableWidth - spacing * (columns - 1)) / columns;

        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            heading(widget.adminMode ? 'Administrar cursos' : 'Cursos'),

            if (widget.adminMode) ...[
              const SizedBox(height: 16),
              Align(
                alignment: Alignment.centerRight,
                child: FilledButton.icon(
                  onPressed: _deleting ? null : () => _edit(),
                  icon: const Icon(Icons.add_rounded),
                  label: const Text('Crear curso'),
                  style: FilledButton.styleFrom(
                    backgroundColor: const Color(0xFF2563EB),
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(
                      horizontal: 18,
                      vertical: 14,
                    ),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                  ),
                ),
              ),
            ],

            if (widget.adminMode)
              Align(
                alignment: Alignment.centerRight,
                child: FilledButton.icon(
                  onPressed: widget.onCreate ?? () => _edit(),
                  icon: const Icon(Icons.add),
                  label: const Text('Crear curso'),
                ),
              ),
            const SizedBox(height: 18),

            // BUSCADOR
            TextField(
              onChanged: (value) {
                setState(() => _query = value.trim().toLowerCase());
              },
              style: TextStyle(color: UnixColors.text),
              decoration: InputDecoration(
                hintText: 'Buscar cursos...',
                hintStyle: TextStyle(color: UnixColors.muted),
                prefixIcon: Icon(Icons.search_rounded, color: UnixColors.muted),
                filled: true,
                fillColor: UnixColors.card,
                contentPadding: const EdgeInsets.symmetric(
                  horizontal: 18,
                  vertical: 16,
                ),
                enabledBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(15),
                  borderSide: BorderSide(color: UnixColors.border),
                ),
                focusedBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(15),
                  borderSide: const BorderSide(
                    color: Color(0xFF3B82F6),
                    width: 1.5,
                  ),
                ),
              ),
            ),

            const SizedBox(height: 18),

            if (_loading || _deleting)
              ClipRRect(
                borderRadius: BorderRadius.circular(10),
                child: const LinearProgressIndicator(minHeight: 3),
              ),

            if (_error != null) errorPanel(_error!, _load),

            if (!_loading && _error == null && courses.isEmpty)
              emptyPanel('No hay cursos que mostrar.'),

            // TARJETAS RESPONSIVAS
            if (courses.isNotEmpty)
              Wrap(
                spacing: spacing,
                runSpacing: spacing,
                children: [
                  for (var index = 0; index < courses.length; index++)
                    _buildCourseCard(courses[index], cardWidth, index, scheme),
                ],
              ),
          ],
        );
      },
    );
  }

  String? _youtubeThumbnailForCourse(Map<String, dynamic> course) {
    // El listado puede traer el video directamente o incluir módulos.
    // Usamos el primer enlace de YouTube disponible como miniatura del curso.
    final explicitThumbnail =
        '${course['miniatura_url'] ?? course['thumbnail_url'] ?? ''}'.trim();
    if (explicitThumbnail.startsWith('https://') ||
        explicitThumbnail.startsWith('http://')) {
      return explicitThumbnail;
    }

    final candidates = <dynamic>[
      course['video_url'],
      course['video_embed'],
      course['youtube_url'],
    ];

    final modules = course['modulos'];
    if (modules is List) {
      for (final module in modules) {
        if (module is Map) {
          candidates.add(module['video_url']);
          candidates.add(module['video_embed']);
        }
      }
    }

    for (final candidate in candidates) {
      final value = candidate?.toString().trim() ?? '';
      if (value.isEmpty) continue;

      // Si el backend ya entrega una miniatura, úsala tal cual.
      if (value.startsWith('https://') &&
          (value.contains('ytimg.com') ||
              value.contains('youtube-nocookie.com') &&
                  value.contains('thumbnail'))) {
        return value;
      }

      final uri = Uri.tryParse(value);
      if (uri == null) continue;

      String? videoId;
      if (uri.host == 'youtu.be' || uri.host.endsWith('.youtu.be')) {
        videoId = uri.pathSegments.isNotEmpty ? uri.pathSegments.first : null;
      } else if (uri.host.contains('youtube.com') ||
          uri.host.contains('youtube-nocookie.com')) {
        if (uri.path == '/watch') {
          videoId = uri.queryParameters['v'];
        } else if (uri.pathSegments.isNotEmpty &&
            ['embed', 'shorts', 'live'].contains(uri.pathSegments.first)) {
          videoId = uri.pathSegments.length > 1 ? uri.pathSegments[1] : null;
        }
      }

      if (videoId != null && videoId.isNotEmpty) {
        return 'https://img.youtube.com/vi/$videoId/hqdefault.jpg';
      }
    }

    return null;
  }

  Widget _buildCourseCard(
    Map<String, dynamic> course,
    double width,
    int index,
    ColorScheme scheme,
  ) {
    final title = '${course['titulo'] ?? 'Curso'}';
    final description =
        '${course['descripcion'] ?? 'Sin descripción disponible.'}';
    final published = course['publicado'] == true;
    final xp = course['puntos_xp'];
    final rawProgress = course['progreso'];
    final progress = rawProgress is num
        ? (rawProgress.toDouble().clamp(0.0, 100.0).toDouble() / 100.0)
        : 0.0;
    const accentColors = [
      Color(0xFF2563EB),
      Color(0xFF0F4C81),
      Color(0xFF0E7490),
      Color(0xFF1D4ED8),
    ];
    final accent = accentColors[index % accentColors.length];
    final courseIcon = _iconForCourse(title);
    final thumbnailUrl = _youtubeThumbnailForCourse(course);
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final secondaryTextColor = isDark
        ? const Color(0xFFD1DCEB)
        : UnixColors.muted;

    return SizedBox(
      width: width,
      child: Container(
        decoration: BoxDecoration(
          color: UnixColors.card,
          borderRadius: BorderRadius.circular(19),
          border: Border.all(color: UnixColors.border),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(
                alpha: Theme.of(context).brightness == Brightness.dark
                    ? 0.12
                    : 0.045,
              ),
              blurRadius: 14,
              offset: const Offset(0, 5),
            ),
          ],
        ),
        clipBehavior: Clip.antiAlias,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // FRANJA VISUAL DEL CURSO
            Container(
              height: 102,
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [accent, Color.lerp(accent, Colors.black, 0.24)!],
                ),
              ),
              child: Stack(
                fit: StackFit.expand,
                children: [
                  if (thumbnailUrl != null)
                    Image.network(
                      thumbnailUrl,
                      fit: BoxFit.cover,
                      errorBuilder: (context, error, stackTrace) =>
                          const SizedBox.shrink(),
                    )
                  else ...[
                    Positioned(
                      right: -8,
                      bottom: -33,
                      child: Icon(
                        courseIcon,
                        size: 142,
                        color: Colors.white.withValues(alpha: 0.13),
                      ),
                    ),
                    Positioned(
                      left: 18,
                      top: 17,
                      child: Container(
                        width: 57,
                        height: 57,
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.16),
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(
                            color: Colors.white.withValues(alpha: 0.24),
                          ),
                        ),
                        child: Icon(courseIcon, color: Colors.white, size: 31),
                      ),
                    ),
                  ],
                  if (thumbnailUrl != null)
                    Center(
                      child: Container(
                        width: 48,
                        height: 48,
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.58),
                          shape: BoxShape.circle,
                          border: Border.all(
                            color: Colors.white.withValues(alpha: 0.75),
                          ),
                        ),
                        child: const Icon(
                          Icons.play_arrow_rounded,
                          color: Colors.white,
                          size: 34,
                        ),
                      ),
                    ),
                  Positioned(
                    right: 13,
                    top: 13,
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 11,
                        vertical: 6,
                      ),
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.92),
                        borderRadius: BorderRadius.circular(30),
                      ),
                      child: Text(
                        course['estado']?.toString() ??
                            (published ? 'Publicado' : 'Borrador'),
                        style: TextStyle(
                          color: published
                              ? const Color(0xFF176B43)
                              : const Color(0xFF80551A),
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),

            Padding(
              padding: const EdgeInsets.fromLTRB(17, 16, 17, 15),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        child: Text(
                          title,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            color: UnixColors.text,
                            fontSize: 17,
                            fontWeight: FontWeight.w800,
                            height: 1.2,
                          ),
                        ),
                      ),
                      if (xp != null) ...[
                        const SizedBox(width: 8),
                        Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 9,
                            vertical: 6,
                          ),
                          decoration: BoxDecoration(
                            color: UnixColors.selected,
                            borderRadius: BorderRadius.circular(9),
                          ),
                          child: Text(
                            '$xp XP',
                            style: TextStyle(
                              color: UnixColors.link,
                              fontSize: 11,
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                        ),
                      ],
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    description,
                    maxLines: 3,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      color: secondaryTextColor,
                      fontSize: 12.5,
                      height: 1.4,
                    ),
                  ),
                  const SizedBox(height: 15),
                  if (!widget.adminMode) ...[
                    ClipRRect(
                      borderRadius: BorderRadius.circular(20),
                      child: LinearProgressIndicator(
                        value: progress,
                        minHeight: 7,
                        backgroundColor: UnixColors.selected,
                        valueColor: const AlwaysStoppedAnimation<Color>(
                          Color(0xFF3B82F6),
                        ),
                      ),
                    ),
                    const SizedBox(height: 7),
                    Text(
                      'Progreso: ${rawProgress ?? 0}%',
                      style: TextStyle(
                        color: secondaryTextColor,
                        fontSize: 11,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 8),
                  ],
                  Divider(height: 1, color: UnixColors.border),
                  const SizedBox(height: 13),

                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    alignment: WrapAlignment.start,
                    children: [
                      FilledButton.icon(
                        onPressed: _deleting
                            ? null
                            : () async {
                                await Navigator.push(
                                  context,
                                  MaterialPageRoute(
                                    builder: (_) => widget.adminMode
                                        ? EventDetail(
                                            id: course['id'],
                                            type: 'Curso',
                                            adminMode: true,
                                          )
                                        : CourseDetail(id: course['id']),
                                  ),
                                );
                                if (mounted) _load();
                              },
                        icon: Icon(
                          widget.adminMode
                              ? Icons.visibility_outlined
                              : Icons.play_arrow_rounded,
                          size: 17,
                        ),
                        label: Text(
                          widget.adminMode ? 'Ver curso' : 'Continuar',
                        ),
                        style: FilledButton.styleFrom(
                          backgroundColor: const Color(0xFF2563EB),
                          foregroundColor: Colors.white,
                          padding: const EdgeInsets.symmetric(
                            horizontal: 13,
                            vertical: 12,
                          ),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(11),
                          ),
                          textStyle: const TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                      if (widget.adminMode) ...[
                        OutlinedButton.icon(
                          onPressed:
                              _deleting || course['estado'] == 'Finalizado'
                              ? null
                              : () => _edit(course),
                          icon: const Icon(Icons.edit_outlined, size: 16),
                          label: const Text('Editar'),
                          style: OutlinedButton.styleFrom(
                            foregroundColor: const Color(0xFF2563EB),
                            side: const BorderSide(color: Color(0xFFBFDBFE)),
                            padding: const EdgeInsets.symmetric(
                              horizontal: 12,
                              vertical: 12,
                            ),
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(11),
                            ),
                            textStyle: const TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                        OutlinedButton.icon(
                          onPressed:
                              _deleting || course['estado'] == 'Finalizado'
                              ? null
                              : () => _deleteCourse(course),
                          icon: const Icon(Icons.delete_outline, size: 16),
                          label: const Text('Eliminar'),
                          style: OutlinedButton.styleFrom(
                            foregroundColor: Colors.red,
                            side: const BorderSide(color: Colors.redAccent),
                            padding: const EdgeInsets.symmetric(
                              horizontal: 12,
                              vertical: 12,
                            ),
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(11),
                            ),
                            textStyle: const TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                      ],
                    ],
                  ), // Wrap
                ],
              ), // Column del Padding
            ), // Padding
          ],
        ), // Column exterior
      ), // Container
    ); // SizedBox
  }

  IconData _iconForCourse(String title) {
    final value = title.toLowerCase();
    if (value.contains('linux') || value.contains('terminal')) {
      return Icons.terminal_rounded;
    }
    if (value.contains('red') || value.contains('network')) {
      return Icons.hub_outlined;
    }
    if (value.contains('seguridad')) {
      return Icons.shield_outlined;
    }
    if (value.contains('python') ||
        value.contains('programación') ||
        value.contains('codigo')) {
      return Icons.code_rounded;
    }
    if (value.contains('docker') || value.contains('contenedor')) {
      return Icons.view_in_ar_outlined;
    }
    if (value.contains('git') || value.contains('versiones')) {
      return Icons.account_tree_outlined;
    }
    return Icons.menu_book_rounded;
  }
}

// FORMULARIO DE CURSO

Future<Map<String, dynamic>?> courseForm(
  BuildContext context,
  Map<String, dynamic>? course,
) {
  return showDialog<Map<String, dynamic>>(
    context: context,

    builder: (_) => _CourseForm(course: course),
  );
}

class _CourseForm extends StatefulWidget {
  final Map<String, dynamic>? course;

  const _CourseForm({this.course});

  @override
  State<_CourseForm> createState() => _CourseFormState();
}

class _CourseFormState extends State<_CourseForm> {
  final _key = GlobalKey<FormState>();

  late final TextEditingController _title;
  late final TextEditingController _description;
  late final TextEditingController _xp;
  late final TextEditingController _requiredXp;

  late String _state;
  late String _level;

  static const _states = ['Borrador', 'Reclutando', 'Publicado', 'Finalizado'];

  static const Map<String, int> _levelRequirements = {
    'principiante': 0,
    'intermedio': 300,
    'avanzado': 900,
  };

  @override
  void initState() {
    super.initState();

    final course = widget.course;

    _title = TextEditingController(text: course?['titulo'] ?? '');

    _description = TextEditingController(text: course?['descripcion'] ?? '');

    _xp = TextEditingController(text: '${course?['puntos_xp'] ?? 10}');

    final savedLevel = course?['nivel']?.toString().toLowerCase();

    _level = _levelRequirements.containsKey(savedLevel)
        ? savedLevel!
        : 'principiante';

    _requiredXp = TextEditingController(
      text: '${course?['xp_requerido'] ?? _levelRequirements[_level]}',
    );

    final currentState = course?['estado'];

    _state = _states.contains(currentState)
        ? currentState
        : course?['publicado'] == true
        ? 'Publicado'
        : 'Borrador';
  }

  @override
  void dispose() {
    _title.dispose();
    _description.dispose();
    _xp.dispose();
    _requiredXp.dispose();

    super.dispose();
  }

  Future<void> _confirmDelete() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Eliminar curso'),
        content: Text(
          '¿Seguro que deseas eliminar '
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

    if (confirmed == true && mounted) {
      Navigator.pop(context, {'__delete__': true});
    }
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return AlertDialog(
      title: Text(widget.course == null ? 'Crear curso' : 'Editar curso'),
      content: SizedBox(
        width: 540,
        child: SingleChildScrollView(
          child: Form(
            key: _key,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextFormField(
                  controller: _title,
                  maxLength: 160,
                  decoration: const InputDecoration(labelText: 'Título'),
                  validator: requiredText,
                ),

                const SizedBox(height: 14),

                TextFormField(
                  controller: _description,
                  maxLines: 4,
                  decoration: const InputDecoration(labelText: 'Descripción'),
                ),

                const SizedBox(height: 14),

                DropdownButtonFormField<String>(
                  initialValue: _level,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'Nivel del curso',
                    prefixIcon: Icon(Icons.school_outlined),
                  ),
                  items: const [
                    DropdownMenuItem(
                      value: 'principiante',
                      child: Text('Principiante'),
                    ),
                    DropdownMenuItem(
                      value: 'intermedio',
                      child: Text('Intermedio'),
                    ),
                    DropdownMenuItem(
                      value: 'avanzado',
                      child: Text('Avanzado'),
                    ),
                  ],
                  onChanged: (value) {
                    if (value == null) return;

                    setState(() {
                      _level = value;

                      if (widget.course == null) {
                        _requiredXp.text = '${_levelRequirements[value]}';
                      }
                    });
                  },
                ),

                const SizedBox(height: 14),

                TextFormField(
                  controller: _requiredXp,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(
                    labelText: 'XP necesarios para desbloquear',
                    prefixIcon: Icon(Icons.lock_open_outlined),
                    suffixText: 'XP',
                    helperText:
                        'Principiante: 0 · Intermedio: 300 · Avanzado: 900',
                    helperMaxLines: 2,
                  ),
                  validator: (value) {
                    final requiredXp = int.tryParse(value?.trim() ?? '');

                    if (requiredXp == null || requiredXp < 0) {
                      return 'Ingresa una cantidad válida de XP.';
                    }

                    return null;
                  },
                ),

                const SizedBox(height: 14),

                DropdownButtonFormField<String>(
                  initialValue: _state,
                  isExpanded: true,
                  decoration: const InputDecoration(labelText: 'Estado'),
                  items: _states
                      .map(
                        (state) => DropdownMenuItem<String>(
                          value: state,
                          child: Text(state),
                        ),
                      )
                      .toList(),
                  onChanged: (value) {
                    if (value != null) {
                      setState(() => _state = value);
                    }
                  },
                ),

                const SizedBox(height: 18),

                panel(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Row(
                        children: [
                          Icon(Icons.bolt_rounded, color: portalOrange),
                          SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              'Puntos de experiencia (XP)',
                              style: TextStyle(fontWeight: FontWeight.w700),
                            ),
                          ),
                        ],
                      ),

                      const SizedBox(height: 8),

                      muted(
                        'Define los puntos de experiencia '
                        'que otorga el curso.',
                      ),

                      const SizedBox(height: 14),

                      TextFormField(
                        controller: _xp,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Valor del curso',
                          prefixIcon: Icon(Icons.star_outline),
                          suffixText: 'XP',
                        ),
                        validator: (value) {
                          final xp = int.tryParse(value?.trim() ?? '');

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
            ),
          ),
        ),
      ),
      actions: [
        if (widget.course != null)
          TextButton.icon(
            onPressed: _confirmDelete,
            icon: const Icon(Icons.delete_outline, color: Colors.red),
            label: const Text(
              'Eliminar curso',
              style: TextStyle(color: Colors.red),
            ),
          ),

        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancelar'),
        ),

        FilledButton(
          onPressed: () {
            if (_key.currentState!.validate()) {
              Navigator.pop(context, {
                'titulo': _title.text.trim(),
                'descripcion': _description.text.trim(),
                'nivel': _level,
                'xp_requerido': int.parse(_requiredXp.text.trim()),
                'estado': _state,
                'publicado': _state == 'Publicado',
                'puntos_xp': int.parse(_xp.text.trim()),
              });
            }
          },
          child: const Text('Guardar'),
        ),
      ],
    );
  }
}

// VALIDACIÓN DE CAMPOS OBLIGATORIOS

String? requiredText(String? value) {
  return value == null || value.trim().isEmpty
      ? 'Este campo es obligatorio.'
      : null;
}

// DETALLES DEL CURSO

class CourseDetail extends StatefulWidget {
  final int id;
  final bool adminMode;

  const CourseDetail({super.key, required this.id, this.adminMode = false});

  @override
  State<CourseDetail> createState() => _CourseDetailState();
}

class _CourseDetailState extends State<CourseDetail> {
  Map<String, dynamic>? _course;

  String? _error;

  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  // CARGAR INFORMACIÓN DEL CURSO

  Future<void> _load() async {
    try {
      final c = Map<String, dynamic>.from(
        await PortalApi.request('cursos/${widget.id}/'),
      );

      if (mounted) {
        setState(() {
          _course = c;
          _error = null;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() => _error = errorText(e));
      }
    }
  }

  Future<void> _action(Future<void> Function() fn) async {
    if (_busy) return;

    setState(() => _busy = true);

    try {
      await fn();

      if (mounted) await _load();
    } catch (e) {
      if (mounted) {
        notice(context, errorText(e));
      }
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  // ELIMINAR CURSO

  Future<void> _deleteCourse() async {
    if (_busy || _course == null || !widget.adminMode) {
      return;
    }

    final course = _course!;

    final confirmed = await showDialog<bool>(
      context: context,

      builder: (dialogContext) => AlertDialog(
        title: const Text('Eliminar curso'),

        content: Text(
          '¿Seguro que deseas eliminar el curso '
          '"${course['titulo']}"? '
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
      await PortalApi.request('cursos/${widget.id}/', method: 'DELETE');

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

  // CREAR O EDITAR MÓDULOS

  Future<void> _module([Map<String, dynamic>? m]) async {
    final data = await moduleForm(
      context,
      m,
      records(_course!['modulos']).length + 1,
    );

    if (data == null || !mounted) return;

    await _action(() async {
      await PortalApi.request(
        m == null ? 'cursos/${widget.id}/modulos/' : 'modulos/${m['id']}/',

        method: m == null ? 'POST' : 'PATCH',

        data: data,
      );
    });
  }

  // ADMINISTRAR LECCIONES (PROTOTIPO LOCAL)

  Future<void> _manageLessons(Map<String, dynamic> module) async {
    final moduleKey = '${module['id']}';
    final currentLessons = List<Map<String, dynamic>>.from(
      _demoLessonsStore[moduleKey] ?? const [],
    );

    final result = await Navigator.push<List<Map<String, dynamic>>>(
      context,
      MaterialPageRoute(
        builder: (_) => ModuleLessonsAdminPage(
          moduleTitle: '${module['titulo'] ?? 'Módulo'}',
          initialLessons: currentLessons,
          onChanged: (lessons) {
            if (mounted) {
              setState(() => _demoLessonsStore[moduleKey] = lessons);
            }
          },
        ),
      ),
    );

    if (result != null && mounted) {
      setState(() => _demoLessonsStore[moduleKey] = result);
    }
  }

  // CARGAR DOCUMENTOS

  Future<void> _upload(int module) async {
    const group = XTypeGroup(
      label: 'Documentos',

      extensions: ['pdf', 'doc', 'docx', 'txt'],

      uniformTypeIdentifiers: [
        'com.adobe.pdf',
        'com.microsoft.word.doc',
        'org.openxmlformats.wordprocessingml.document',
        'public.plain-text',
      ],
    );

    final file = await openFile(acceptedTypeGroups: [group]);

    if (file == null || !mounted) return;

    if (await file.length() > 20 * 1024 * 1024) {
      if (mounted) {
        notice(context, 'Máximo 20 MB por documento.');
      }

      return;
    }

    await _action(
      () async => PortalApi.upload(module, file.name, await file.readAsBytes()),
    );
  }

  // DISEÑO DE LA VENTANA

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    if (_error != null) {
      return PortalScaffold(title: 'Curso', child: errorPanel(_error!, _load));
    }

    if (_course == null) {
      return PortalScaffold(
        title: 'Curso',
        child: const Center(child: CircularProgressIndicator()),
      );
    }

    final course = _course!;
    final modules = records(course['modulos'] ?? []);
    final completed = modules.where((m) => m['completado'] == true).length;
    final progress = modules.isEmpty ? 0.0 : completed / modules.length;
    final progressPercent = (progress * 100).round();
    final videoCount = modules
        .where((m) => '${m['video_url'] ?? ''}'.trim().isNotEmpty)
        .length;
    final materialCount = modules.fold<int>(
      0,
      (total, m) => total + records(m['materiales'] ?? []).length,
    );
    final level = '${course['nivel'] ?? 'principiante'}'.toLowerCase();

    final levelName = switch (level) {
      'intermedio' => 'Intermedio',
      'avanzado' => 'Avanzado',
      _ => 'Principiante',
    };

    return PortalScaffold(
      title: '${course['titulo'] ?? 'Curso'}',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // VISTA DEL ADMINISTRADOR
          if (widget.adminMode) ...[
            heading('${course['titulo']}'),
            muted('${course['descripcion'] ?? ''}'),
            const SizedBox(height: 12),

            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                if (course['puntos_xp'] != null)
                  badge('${course['puntos_xp']} XP'),
                badge(levelName),
              ],
            ),

            const SizedBox(height: 18),

            // RESUMEN DEL CONTENIDO DEL CURSO
            LayoutBuilder(
              builder: (context, constraints) {
                final compact = constraints.maxWidth < 520;
                final itemWidth = compact
                    ? (constraints.maxWidth - 10) / 2
                    : (constraints.maxWidth - 20) / 3;

                return Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  children: [
                    SizedBox(
                      width: itemWidth,
                      child: _adminMetricCard(
                        Icons.menu_book_rounded,
                        '${modules.length}',
                        'Módulos',
                      ),
                    ),
                    SizedBox(
                      width: itemWidth,
                      child: _adminMetricCard(
                        Icons.play_circle_outline_rounded,
                        '$videoCount',
                        'Videos',
                      ),
                    ),
                    SizedBox(
                      width: itemWidth,
                      child: _adminMetricCard(
                        Icons.folder_open_outlined,
                        '$materialCount',
                        'Materiales',
                      ),
                    ),
                  ],
                );
              },
            ),

            const SizedBox(height: 22),
            heading('Contenido del curso'),
            muted(
              'Administra los módulos, videos y documentos de aprendizaje.',
            ),
            const SizedBox(height: 14),

            if (_busy) const LinearProgressIndicator(),

            Wrap(
              alignment: WrapAlignment.end,
              spacing: 10,
              runSpacing: 10,
              children: [
                FilledButton.icon(
                  onPressed: _busy ? null : () => _module(),
                  icon: const Icon(Icons.add),
                  label: const Text('Agregar módulo'),
                ),
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: Colors.red,
                    side: const BorderSide(color: Colors.red),
                  ),
                  onPressed: _busy ? null : _deleteCourse,
                  icon: const Icon(Icons.delete_outline),
                  label: const Text('Eliminar'),
                ),
              ],
            ),

            const SizedBox(height: 12),

            if (modules.isEmpty)
              emptyPanel('Este curso todavía no tiene módulos.'),

            for (final m in modules)
              Padding(
                padding: const EdgeInsets.only(top: 16),
                child: panel(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              '${m['orden']}. ${m['titulo']}',
                              style: const TextStyle(
                                fontSize: 20,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                          badge('${m['xp']} XP'),
                          IconButton(
                            tooltip: 'Editar módulo',
                            onPressed: _busy ? null : () => _module(m),
                            icon: const Icon(Icons.edit_outlined),
                          ),
                        ],
                      ),
                      const SizedBox(height: 10),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: FilledButton.icon(
                          onPressed: _busy ? null : () => _manageLessons(m),
                          icon: const Icon(Icons.menu_book_outlined, size: 18),
                          label: Text(
                            'Administrar lecciones (${(_demoLessonsStore['${m['id']}'] ?? const []).length})',
                          ),
                          style: FilledButton.styleFrom(
                            backgroundColor: const Color(0xFF2563EB),
                            foregroundColor: Colors.white,
                          ),
                        ),
                      ),
                      const SizedBox(height: 12),
                      Text('${m['descripcion'] ?? ''}'),
                      const SizedBox(height: 16),

                      if ('${m['video_url'] ?? ''}'.isNotEmpty)
                        PortalVideo(
                          url: '${m['video_url']}',
                          embed: '${m['video_embed'] ?? ''}',
                        ),

                      for (final a in records(m['materiales'] ?? []))
                        ListTile(
                          contentPadding: EdgeInsets.zero,
                          leading: const Icon(Icons.description_outlined),
                          title: Text('${a['nombre']}'),
                          onTap: () {
                            if (a['ejemplo'] == true) {
                              notice(
                                context,
                                'Documento de ejemplo. La carga y visualización reales quedan pendientes.',
                              );
                            } else {
                              openPortalLink(context, '${a['url']}');
                            }
                          },
                          trailing: IconButton(
                            tooltip: 'Eliminar documento',
                            onPressed: _busy
                                ? null
                                : () => _action(() async {
                                    await PortalApi.request(
                                      'materiales/${a['id']}/',
                                      method: 'DELETE',
                                    );
                                  }),
                            icon: const Icon(Icons.delete_outline),
                          ),
                        ),

                      OutlinedButton.icon(
                        onPressed: _busy ? null : () => _upload(m['id']),
                        icon: const Icon(Icons.upload_file),
                        label: const Text('Agregar PDF o documento'),
                      ),
                      const SizedBox(height: 10),
                      if ((_demoLessonsStore['${m['id']}'] ?? const [])
                          .isNotEmpty) ...[
                        const SizedBox(height: 8),
                        Text(
                          'Lecciones de demostración: ${(_demoLessonsStore['${m['id']}'] ?? const []).map((lesson) => lesson['titulo']).join(', ')}',
                          style: TextStyle(
                            color: UnixColors.muted,
                            fontSize: 12,
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
          ]
          // VISTA DEL ALUMNO
          else ...[
            // ENCABEZADO
            Container(
              padding: const EdgeInsets.all(22),
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  colors: [
                    Color(0xFF164E9A),
                    Color(0xFF2563EB),
                    Color(0xFF0E7490),
                  ],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ),
                borderRadius: BorderRadius.circular(20),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 11,
                      vertical: 6,
                    ),
                    decoration: BoxDecoration(
                      color: Colors.white.withValues(alpha: 0.17),
                      borderRadius: BorderRadius.circular(30),
                    ),
                    child: Text(
                      levelName.toUpperCase(),
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 11,
                        fontWeight: FontWeight.w800,
                        letterSpacing: 1,
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Text(
                    '${course['titulo'] ?? 'Curso'}',
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 25,
                      fontWeight: FontWeight.w800,
                      height: 1.2,
                    ),
                  ),
                  const SizedBox(height: 10),
                  Text(
                    '${course['descripcion'] ?? ''}',
                    style: TextStyle(
                      color: Colors.white.withValues(alpha: 0.88),
                      fontSize: 14,
                      height: 1.5,
                    ),
                  ),
                  const SizedBox(height: 18),
                  Wrap(
                    spacing: 9,
                    runSpacing: 9,
                    children: [
                      _courseInfoChip(
                        Icons.bolt_rounded,
                        '${course['puntos_xp'] ?? 0} XP',
                      ),
                      _courseInfoChip(
                        Icons.menu_book_outlined,
                        '${modules.length} módulos',
                      ),
                    ],
                  ),
                ],
              ),
            ),

            const SizedBox(height: 20),

            // PROGRESO
            panel(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      const Icon(
                        Icons.track_changes_rounded,
                        color: Color(0xFF3B82F6),
                      ),
                      const SizedBox(width: 9),
                      const Expanded(
                        child: Text(
                          'Tu progreso',
                          style: TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                      ),
                      Text(
                        '$progressPercent%',
                        style: const TextStyle(
                          color: Color(0xFF3B82F6),
                          fontSize: 19,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 13),
                  ClipRRect(
                    borderRadius: BorderRadius.circular(20),
                    child: LinearProgressIndicator(
                      value: progress,
                      minHeight: 9,
                      backgroundColor: UnixColors.selected,
                      valueColor: const AlwaysStoppedAnimation<Color>(
                        Color(0xFF3B82F6),
                      ),
                    ),
                  ),
                  const SizedBox(height: 10),
                  Text(
                    '$completed de ${modules.length} módulos completados',
                    style: TextStyle(color: UnixColors.muted, fontSize: 12),
                  ),
                ],
              ),
            ),

            const SizedBox(height: 22),

            // CONTENIDO GENERAL
            if (records(course['contenido_bloques']).isNotEmpty) ...[
              heading('Sobre este curso'),
              const SizedBox(height: 10),
              for (final block in records(course['contenido_bloques']))
                if (block['tipo'] == 'enlace')
                  Align(
                    alignment: Alignment.centerLeft,
                    child: TextButton.icon(
                      icon: const Icon(Icons.link),
                      onPressed: () =>
                          openPortalLink(context, '${block['contenido']}'),
                      label: Text('${block['contenido']}'),
                    ),
                  )
                else
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: Text('${block['contenido']}'),
                  ),
              const SizedBox(height: 14),
            ],

            // LISTA DE MÓDULOS
            heading('Contenido del curso'),
            const SizedBox(height: 5),
            muted('Selecciona un módulo para ver sus lecciones y materiales.'),
            const SizedBox(height: 12),

            if (modules.isEmpty)
              emptyPanel('Este curso todavía no tiene módulos.'),

            for (final m in modules)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Container(
                  decoration: BoxDecoration(
                    color: UnixColors.card,
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: UnixColors.border),
                  ),
                  child: Theme(
                    data: Theme.of(
                      context,
                    ).copyWith(dividerColor: Colors.transparent),
                    child: ExpansionTile(
                      tilePadding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 7,
                      ),
                      childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                      leading: Container(
                        width: 42,
                        height: 42,
                        decoration: BoxDecoration(
                          color: m['completado'] == true
                              ? const Color(0xFFDCFCE7)
                              : UnixColors.selected,
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Icon(
                          m['completado'] == true
                              ? Icons.check_circle_rounded
                              : Icons.play_lesson_rounded,
                          color: m['completado'] == true
                              ? const Color(0xFF15803D)
                              : const Color(0xFF3B82F6),
                        ),
                      ),
                      title: Text(
                        '${m['orden']}. ${m['titulo']}',
                        style: const TextStyle(
                          fontSize: 14,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      subtitle: Padding(
                        padding: const EdgeInsets.only(top: 5),
                        child: Text(
                          m['completado'] == true
                              ? 'Módulo completado'
                              : '${m['xp'] ?? 0} XP · Pendiente',
                          style: TextStyle(
                            color: m['completado'] == true
                                ? const Color(0xFF15803D)
                                : UnixColors.muted,
                            fontSize: 11,
                          ),
                        ),
                      ),
                      trailing: Icon(
                        Icons.keyboard_arrow_down_rounded,
                        color: UnixColors.muted,
                      ),
                      children: [
                        Align(
                          alignment: Alignment.centerLeft,
                          child: Text(
                            '${m['descripcion'] ?? 'Sin descripción disponible.'}',
                            style: TextStyle(
                              color: UnixColors.muted,
                              height: 1.5,
                              fontSize: 13,
                            ),
                          ),
                        ),

                        const SizedBox(height: 15),

                        // LECCIONES CREADAS EN EL ADMINISTRADOR (DEMO LOCAL)
                        if ((_demoLessonsStore['${m['id']}'] ?? [])
                            .isNotEmpty) ...[
                          const Row(
                            children: [
                              Icon(
                                Icons.menu_book_rounded,
                                color: Color(0xFF3B82F6),
                              ),
                              SizedBox(width: 8),
                              Text(
                                'Lecciones',
                                style: TextStyle(fontWeight: FontWeight.w800),
                              ),
                            ],
                          ),
                          const SizedBox(height: 6),
                          for (
                            var lessonIndex = 0;
                            lessonIndex <
                                (_demoLessonsStore['${m['id']}'] ?? []).length;
                            lessonIndex++
                          )
                            ListTile(
                              contentPadding: EdgeInsets.zero,
                              leading: CircleAvatar(
                                radius: 16,
                                backgroundColor: UnixColors.selected,
                                child: Text(
                                  '${lessonIndex + 1}',
                                  style: const TextStyle(
                                    color: Color(0xFF2563EB),
                                    fontWeight: FontWeight.w800,
                                    fontSize: 12,
                                  ),
                                ),
                              ),
                              title: Text(
                                '${(_demoLessonsStore['${m['id']}'] ?? [])[lessonIndex]['titulo'] ?? 'Lección'}',
                                style: const TextStyle(
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                              subtitle: Text(
                                '${(_demoLessonsStore['${m['id']}'] ?? [])[lessonIndex]['tipo'] ?? 'Sencilla'}',
                                style: TextStyle(
                                  color: UnixColors.muted,
                                  fontSize: 12,
                                ),
                              ),
                              trailing: const Icon(Icons.chevron_right_rounded),
                              onTap: () {
                                Navigator.push(
                                  context,
                                  MaterialPageRoute(
                                    builder: (_) => StudentLessonViewerPage(
                                      courseTitle:
                                          '${course['titulo'] ?? 'Curso'}',
                                      modules: modules,
                                      initialModuleIndex: modules.indexOf(m),
                                      initialLessonIndex: lessonIndex,
                                    ),
                                  ),
                                );
                              },
                            ),
                          const Divider(height: 20),
                        ],

                        if ('${m['video_url'] ?? ''}'.isNotEmpty) ...[
                          Row(
                            children: const [
                              Icon(
                                Icons.play_circle_outline,
                                color: Color(0xFF3B82F6),
                              ),
                              SizedBox(width: 8),
                              Text(
                                'Video de la lección',
                                style: TextStyle(fontWeight: FontWeight.w700),
                              ),
                            ],
                          ),
                          const SizedBox(height: 10),
                          PortalVideo(
                            url: '${m['video_url']}',
                            embed: '${m['video_embed'] ?? ''}',
                          ),
                          const SizedBox(height: 12),
                        ],

                        if (records(m['materiales']).isNotEmpty) ...[
                          const Row(
                            children: [
                              Icon(
                                Icons.folder_open_outlined,
                                color: Color(0xFF3B82F6),
                              ),
                              SizedBox(width: 8),
                              Text(
                                'Material de apoyo',
                                style: TextStyle(fontWeight: FontWeight.w700),
                              ),
                            ],
                          ),
                          const SizedBox(height: 5),
                          for (final a in records(m['materiales']))
                            ListTile(
                              contentPadding: EdgeInsets.zero,
                              leading: const Icon(Icons.description_outlined),
                              title: Text('${a['nombre']}'),
                              trailing: const Icon(Icons.open_in_new, size: 18),
                              onTap: () {
                                if (a['ejemplo'] == true) {
                                  notice(
                                    context,
                                    'Documento de ejemplo. La carga y visualización reales quedan pendientes.',
                                  );
                                } else {
                                  openPortalLink(context, '${a['url']}');
                                }
                              },
                            ),
                        ],

                        const SizedBox(height: 12),

                        SizedBox(
                          width: double.infinity,
                          child: FilledButton.icon(
                            onPressed: _busy || m['completado'] == true
                                ? null
                                : () => _action(() async {
                                    final r = await PortalApi.request(
                                      'modulos/${m['id']}/completar/',
                                      method: 'POST',
                                    );

                                    if (context.mounted) {
                                      notice(
                                        context,
                                        'Módulo completado · +${r['xp_otorgado']} XP',
                                      );
                                    }
                                  }),
                            icon: Icon(
                              m['completado'] == true
                                  ? Icons.check_circle
                                  : Icons.task_alt_rounded,
                            ),
                            label: Text(
                              m['completado'] == true
                                  ? 'Módulo completado'
                                  : 'Marcar como completado',
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),

            if (_busy) ...[
              const SizedBox(height: 8),
              const LinearProgressIndicator(),
            ],
          ],
        ],
      ),
    );
  }

  Widget _adminMetricCard(IconData icon, String value, String label) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
      decoration: BoxDecoration(
        color: UnixColors.card,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: UnixColors.border),
      ),
      child: Row(
        children: [
          Container(
            width: 36,
            height: 36,
            decoration: BoxDecoration(
              color: UnixColors.selected,
              borderRadius: BorderRadius.circular(11),
            ),
            child: Icon(icon, color: const Color(0xFF3B82F6), size: 19),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  value,
                  style: const TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                Text(
                  label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(color: UnixColors.muted, fontSize: 11),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _courseInfoChip(IconData icon, String text) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.16),
        borderRadius: BorderRadius.circular(30),
        border: Border.all(color: Colors.white.withValues(alpha: 0.22)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, color: Colors.white, size: 16),
          const SizedBox(width: 6),
          Text(
            text,
            style: const TextStyle(
              color: Colors.white,
              fontSize: 12,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}

// FORMULARIO DE MÓDULOS

Future<Map<String, dynamic>?> moduleForm(
  BuildContext context,
  Map<String, dynamic>? module,
  int order,
) {
  return showDialog<Map<String, dynamic>>(
    context: context,

    builder: (_) => _ModuleForm(module: module, order: order),
  );
}

class _ModuleForm extends StatefulWidget {
  final Map<String, dynamic>? module;

  final int order;

  const _ModuleForm({this.module, required this.order});

  @override
  State<_ModuleForm> createState() => _ModuleFormState();
}

class _ModuleFormState extends State<_ModuleForm> {
  final _key = GlobalKey<FormState>();

  late final TextEditingController _title;
  late final TextEditingController _description;
  late final TextEditingController _video;
  late final TextEditingController _order;
  late final TextEditingController _xp;

  @override
  void initState() {
    super.initState();

    final m = widget.module;

    _title = TextEditingController(text: m?['titulo'] ?? '');

    _description = TextEditingController(text: m?['descripcion'] ?? '');

    _video = TextEditingController(text: m?['video_url'] ?? '');

    _order = TextEditingController(text: '${m?['orden'] ?? widget.order}');

    _xp = TextEditingController(text: '${m?['xp'] ?? 50}');
  }

  @override
  void dispose() {
    for (final c in [_title, _description, _video, _order, _xp]) {
      c.dispose();
    }

    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return AlertDialog(
      title: Text(widget.module == null ? 'Agregar módulo' : 'Editar módulo'),

      content: SizedBox(
        width: 600,

        child: SingleChildScrollView(
          child: Form(
            key: _key,

            child: Column(
              mainAxisSize: MainAxisSize.min,

              children: [
                TextFormField(
                  controller: _title,

                  maxLength: 160,

                  decoration: const InputDecoration(
                    labelText: 'Título del módulo',
                  ),

                  validator: requiredText,
                ),

                const SizedBox(height: 12),

                TextFormField(
                  controller: _description,

                  maxLines: 4,

                  decoration: const InputDecoration(
                    labelText: 'Información del módulo',
                  ),
                ),

                const SizedBox(height: 12),

                TextFormField(
                  controller: _video,

                  decoration: const InputDecoration(
                    labelText: 'Enlace de video externo',

                    hintText: 'https://www.youtube.com/watch?v=…',

                    helperText:
                        'YouTube o Vimeo. El video permanece en su plataforma.',

                    helperMaxLines: 2,
                  ),

                  validator: (value) {
                    final url = value?.trim() ?? '';

                    if (url.isNotEmpty && !url.startsWith('https://')) {
                      return 'Usa un enlace HTTPS.';
                    }

                    return null;
                  },
                ),

                const SizedBox(height: 12),

                Row(
                  children: [
                    Expanded(
                      child: TextFormField(
                        controller: _order,

                        keyboardType: TextInputType.number,

                        decoration: const InputDecoration(labelText: 'Orden'),

                        validator: (v) => (int.tryParse(v ?? '') ?? 0) < 1
                            ? 'Mínimo 1'
                            : null,
                      ),
                    ),

                    const SizedBox(width: 12),

                    Expanded(
                      child: TextFormField(
                        controller: _xp,

                        keyboardType: TextInputType.number,

                        decoration: const InputDecoration(
                          labelText: 'Puntos XP',
                        ),

                        validator: (v) {
                          final n = int.tryParse(v ?? '');

                          return n == null || n < 0 || n > 1000
                              ? 'De 0 a 1000'
                              : null;
                        },
                      ),
                    ),
                  ],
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
                'titulo': _title.text.trim(),

                'descripcion': _description.text.trim(),

                'video_url': _video.text.trim(),

                'orden': int.parse(_order.text),

                'xp': int.parse(_xp.text),
              });
            }
          },

          child: const Text('Guardar'),
        ),
      ],
    );
  }
}

// ADMINISTRADOR DE LECCIONES: PROTOTIPO LOCAL HASTA QUE EXISTA LA API.
class ModuleLessonsAdminPage extends StatefulWidget {
  final String moduleTitle;
  final List<Map<String, dynamic>> initialLessons;
  final ValueChanged<List<Map<String, dynamic>>> onChanged;

  const ModuleLessonsAdminPage({
    super.key,
    required this.moduleTitle,
    required this.initialLessons,
    required this.onChanged,
  });

  @override
  State<ModuleLessonsAdminPage> createState() => _ModuleLessonsAdminPageState();
}

class _ModuleLessonsAdminPageState extends State<ModuleLessonsAdminPage> {
  late List<Map<String, dynamic>> _lessons;

  @override
  void initState() {
    super.initState();
    _lessons = widget.initialLessons
        .map((lesson) => Map<String, dynamic>.from(lesson))
        .toList();
  }

  Future<void> _editLesson([int? index]) async {
    final existing = index == null ? null : _lessons[index];
    final result = await Navigator.push<Map<String, dynamic>>(
      context,
      MaterialPageRoute(
        builder: (_) => _DemoLessonEditorPage(lesson: existing),
      ),
    );

    if (result == null || !mounted) return;

    setState(() {
      if (index == null) {
        _lessons.add(result);
      } else {
        _lessons[index] = result;
      }
      for (var i = 0; i < _lessons.length; i++) {
        _lessons[i]['orden'] = i + 1;
      }
      widget.onChanged(_lessons);
    });
  }

  void _deleteLesson(int index) {
    setState(() {
      _lessons.removeAt(index);
      for (var i = 0; i < _lessons.length; i++) {
        _lessons[i]['orden'] = i + 1;
      }
      widget.onChanged(_lessons);
    });
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return PortalScaffold(
      title: 'Lecciones del módulo',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: UnixColors.selected,
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: UnixColors.border),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'MÓDULO',
                  style: TextStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w800,
                    letterSpacing: 1,
                    color: Color(0xFF3B82F6),
                  ),
                ),
                const SizedBox(height: 5),
                Text(
                  widget.moduleTitle,
                  style: const TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 7),
                Text(
                  'Organiza las lecciones que verá el alumno dentro de este módulo.',
                  style: TextStyle(color: UnixColors.muted, height: 1.4),
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),
          Container(
            padding: const EdgeInsets.all(11),
            decoration: BoxDecoration(
              color: const Color(0xFFFFF7E8),
              borderRadius: BorderRadius.circular(11),
              border: Border.all(color: const Color(0xFFF4D49B)),
            ),
            child: const Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(Icons.info_outline, color: Color(0xFF9A6414), size: 19),
                SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Prototipo de interfaz. Las lecciones se conservan solo mientras esta pantalla está abierta; todavía no se guardan en el servidor.',
                    style: TextStyle(
                      color: Color(0xFF80551A),
                      fontSize: 12,
                      height: 1.4,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 20),
          Row(
            children: [
              const Expanded(
                child: Text(
                  'Lecciones',
                  style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800),
                ),
              ),
              FilledButton.icon(
                onPressed: () => _editLesson(),
                icon: const Icon(Icons.add, size: 18),
                label: const Text('Agregar lección'),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (_lessons.isEmpty)
            emptyPanel(
              'Este módulo todavía no tiene lecciones. Agrega la primera para comenzar.',
            ),
          for (var i = 0; i < _lessons.length; i++)
            Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: panel(
                child: Row(
                  children: [
                    Container(
                      width: 38,
                      height: 38,
                      alignment: Alignment.center,
                      decoration: BoxDecoration(
                        color: UnixColors.selected,
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Text(
                        '${i + 1}'.padLeft(2, '0'),
                        style: const TextStyle(
                          color: Color(0xFF2563EB),
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    ),
                    const SizedBox(width: 11),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            '${_lessons[i]['titulo']}',
                            style: const TextStyle(fontWeight: FontWeight.w700),
                          ),
                          const SizedBox(height: 3),
                          Text(
                            '${_lessons[i]['tipo']} · ${_lessons[i]['descripcion']} · ${records(_lessons[i]['contenido_bloques']).length} elementos',
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(
                              color: UnixColors.muted,
                              fontSize: 12,
                            ),
                          ),
                        ],
                      ),
                    ),
                    IconButton(
                      tooltip: 'Editar lección',
                      onPressed: () => _editLesson(i),
                      icon: const Icon(Icons.edit_outlined),
                    ),
                    IconButton(
                      tooltip: 'Eliminar lección',
                      onPressed: () => _deleteLesson(i),
                      icon: const Icon(Icons.delete_outline, color: Colors.red),
                    ),
                  ],
                ),
              ),
            ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: () => Navigator.pop(context, _lessons),
            icon: const Icon(Icons.arrow_back),
            label: const Text('Volver al módulo'),
          ),
        ],
      ),
    );
  }
}

class _DemoLessonEditorPage extends StatefulWidget {
  final Map<String, dynamic>? lesson;

  const _DemoLessonEditorPage({this.lesson});

  @override
  State<_DemoLessonEditorPage> createState() => _DemoLessonEditorPageState();
}

class _DemoLessonEditorPageState extends State<_DemoLessonEditorPage> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _title;
  late final TextEditingController _description;
  late String _type;
  late List<Map<String, dynamic>> _blocks;

  static const _blockTypes = <String, String>{
    'texto': 'Texto explicativo',
    'video': 'Video externo',
    'codigo': 'Bloque de código',
    'pdf': 'PDF o documento',
    'ejercicio': 'Ejercicio práctico',
    'cuestionario': 'Cuestionario',
  };

  @override
  void initState() {
    super.initState();
    _title = TextEditingController(text: widget.lesson?['titulo'] ?? '');
    _description = TextEditingController(
      text: widget.lesson?['descripcion'] ?? '',
    );
    _type = widget.lesson?['tipo'] ?? 'Sencilla';
    _blocks = records(
      widget.lesson?['contenido_bloques'],
    ).map((block) => Map<String, dynamic>.from(block)).toList();
  }

  @override
  void dispose() {
    _title.dispose();
    _description.dispose();
    super.dispose();
  }

  IconData _iconFor(String type) => switch (type) {
    'texto' => Icons.subject_rounded,
    'video' => Icons.play_circle_outline_rounded,
    'codigo' => Icons.code_rounded,
    'pdf' => Icons.picture_as_pdf_outlined,
    'ejercicio' => Icons.assignment_outlined,
    'cuestionario' => Icons.quiz_outlined,
    _ => Icons.widgets_outlined,
  };

  Future<void> _addOrEditBlock([int? index]) async {
    final current = index == null ? null : _blocks[index];
    final result = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (_) => _DemoContentBlockForm(block: current),
    );
    if (result == null || !mounted) return;
    setState(() {
      if (index == null) {
        _blocks.add(result);
      } else {
        _blocks[index] = result;
      }
      for (var i = 0; i < _blocks.length; i++) {
        _blocks[i]['orden'] = i + 1;
      }
    });
  }

  void _save() {
    if (!_formKey.currentState!.validate()) return;
    Navigator.pop(context, {
      'titulo': _title.text.trim(),
      'descripcion': _description.text.trim(),
      'tipo': _type,
      'contenido_bloques': _blocks,
    });
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return PortalScaffold(
      title: widget.lesson == null ? 'Nueva lección' : 'Editar lección',
      child: Form(
        key: _formKey,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: UnixColors.selected,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: UnixColors.border),
              ),
              child: const Row(
                children: [
                  Icon(Icons.edit_note_rounded, color: Color(0xFF2563EB)),
                  SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      'Construye el contenido que verá el alumno. Puedes combinar distintos elementos y ordenarlos.',
                      style: TextStyle(fontSize: 13, height: 1.4),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),
            TextFormField(
              controller: _title,
              maxLength: 160,
              decoration: const InputDecoration(
                labelText: 'Título de la lección',
                prefixIcon: Icon(Icons.title_rounded),
              ),
              validator: requiredText,
            ),
            const SizedBox(height: 10),
            TextFormField(
              controller: _description,
              maxLines: 3,
              decoration: const InputDecoration(
                labelText: 'Descripción breve',
                alignLabelWithHint: true,
              ),
            ),
            const SizedBox(height: 10),
            DropdownButtonFormField<String>(
              initialValue: _type,
              decoration: const InputDecoration(
                labelText: 'Modalidad de la lección',
              ),
              items: const [
                DropdownMenuItem(value: 'Sencilla', child: Text('Sencilla')),
                DropdownMenuItem(value: 'Completa', child: Text('Completa')),
              ],
              onChanged: (value) {
                if (value != null) setState(() => _type = value);
              },
            ),
            const SizedBox(height: 22),
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Contenido de la lección',
                    style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800),
                  ),
                ),
                Text(
                  '${_blocks.length} elementos',
                  style: TextStyle(color: UnixColors.muted, fontSize: 12),
                ),
              ],
            ),
            const SizedBox(height: 5),
            Text(
              'Agrega texto, enlaces, código, documentos o actividades. No se permite subir imágenes.',
              style: TextStyle(
                color: UnixColors.muted,
                fontSize: 12,
                height: 1.4,
              ),
            ),
            const SizedBox(height: 12),
            if (_blocks.isEmpty)
              emptyPanel(
                'Todavía no hay contenido. Agrega el primer elemento.',
              ),
            if (_blocks.isNotEmpty)
              ReorderableListView.builder(
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                itemCount: _blocks.length,
                onReorder: (oldIndex, newIndex) {
                  setState(() {
                    if (newIndex > oldIndex) newIndex--;
                    final item = _blocks.removeAt(oldIndex);
                    _blocks.insert(newIndex, item);
                    for (var i = 0; i < _blocks.length; i++) {
                      _blocks[i]['orden'] = i + 1;
                    }
                  });
                },
                itemBuilder: (context, index) {
                  final block = _blocks[index];
                  final type = '${block['tipo'] ?? ''}';
                  return Padding(
                    key: ValueKey('block-$index-${block['titulo']}'),
                    padding: const EdgeInsets.only(bottom: 9),
                    child: panel(
                      child: Row(
                        children: [
                          Icon(_iconFor(type), color: const Color(0xFF2563EB)),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  '${block['titulo']}',
                                  style: const TextStyle(
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                                const SizedBox(height: 3),
                                Text(
                                  '${_blockTypes[type] ?? type} · ${block['contenido']}',
                                  maxLines: 2,
                                  overflow: TextOverflow.ellipsis,
                                  style: TextStyle(
                                    color: UnixColors.muted,
                                    fontSize: 12,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          IconButton(
                            tooltip: 'Editar elemento',
                            onPressed: () => _addOrEditBlock(index),
                            icon: const Icon(Icons.edit_outlined),
                          ),
                          IconButton(
                            tooltip: 'Eliminar elemento',
                            onPressed: () =>
                                setState(() => _blocks.removeAt(index)),
                            icon: const Icon(
                              Icons.delete_outline,
                              color: Colors.red,
                            ),
                          ),
                          const Icon(
                            Icons.drag_handle_rounded,
                            color: Colors.grey,
                          ),
                        ],
                      ),
                    ),
                  );
                },
              ),
            OutlinedButton.icon(
              onPressed: () => _addOrEditBlock(),
              icon: const Icon(Icons.add),
              label: const Text('Agregar elemento'),
            ),
            const SizedBox(height: 18),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton(
                    onPressed: () => Navigator.pop(context),
                    child: const Text('Cancelar'),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: FilledButton.icon(
                    onPressed: _save,
                    icon: const Icon(Icons.save_outlined),
                    label: const Text('Guardar lección'),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _DemoContentBlockForm extends StatefulWidget {
  final Map<String, dynamic>? block;

  const _DemoContentBlockForm({this.block});

  @override
  State<_DemoContentBlockForm> createState() => _DemoContentBlockFormState();
}

class _DemoContentBlockFormState extends State<_DemoContentBlockForm> {
  final _key = GlobalKey<FormState>();
  late final TextEditingController _title;
  late final TextEditingController _content;
  late String _type;

  static const _labels = <String, String>{
    'texto': 'Texto explicativo',
    'video': 'Video externo (YouTube o Vimeo)',
    'codigo': 'Bloque de código',
    'pdf': 'PDF o documento (enlace)',
    'ejercicio': 'Ejercicio práctico',
    'cuestionario': 'Cuestionario',
  };

  @override
  void initState() {
    super.initState();
    _title = TextEditingController(text: widget.block?['titulo'] ?? '');
    _content = TextEditingController(text: widget.block?['contenido'] ?? '');
    _type = widget.block?['tipo'] ?? 'texto';
  }

  @override
  void dispose() {
    _title.dispose();
    _content.dispose();
    super.dispose();
  }

  String _hint() => switch (_type) {
    'video' => 'Pega el enlace de YouTube o Vimeo',
    'pdf' => 'Pega el enlace del PDF o documento',
    'codigo' => 'Escribe o pega aquí el código o comando',
    'ejercicio' => 'Describe las instrucciones del ejercicio',
    'cuestionario' =>
      'Escribe la pregunta y sus opciones/respuesta en esta versión de demostración',
    _ => 'Escribe aquí el contenido que verá el alumno',
  };

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return AlertDialog(
      title: Text(
        widget.block == null ? 'Agregar elemento' : 'Editar elemento',
      ),
      content: SizedBox(
        width: 520,
        child: Form(
          key: _key,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: _type,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'Tipo de elemento',
                  ),
                  items: _labels.entries
                      .map(
                        (entry) => DropdownMenuItem(
                          value: entry.key,
                          child: Text(entry.value),
                        ),
                      )
                      .toList(),
                  onChanged: (value) {
                    if (value != null) setState(() => _type = value);
                  },
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _title,
                  decoration: const InputDecoration(labelText: 'Título'),
                  validator: requiredText,
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _content,
                  minLines: 4,
                  maxLines: 10,
                  decoration: InputDecoration(
                    labelText: 'Contenido',
                    hintText: _hint(),
                    alignLabelWithHint: true,
                  ),
                  validator: requiredText,
                ),
                const SizedBox(height: 8),
                Text(
                  _type == 'pdf'
                      ? 'En esta etapa se guarda el enlace como dato de demostración. La carga y el visor integrado se conectarán después.'
                      : _type == 'video'
                      ? 'El video se insertará en el visor del alumno cuando conectemos el contenido.'
                      : 'Puedes editar, eliminar y reordenar este elemento después.',
                  style: TextStyle(
                    color: UnixColors.muted,
                    fontSize: 12,
                    height: 1.4,
                  ),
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
            if (!_key.currentState!.validate()) return;
            Navigator.pop(context, {
              'tipo': _type,
              'titulo': _title.text.trim(),
              'contenido': _content.text.trim(),
            });
          },
          child: const Text('Guardar elemento'),
        ),
      ],
    );
  }
}

String _lessonVideoEmbed(String rawUrl) {
  final uri = Uri.tryParse(rawUrl.trim());
  if (uri == null) return rawUrl;
  final host = uri.host.toLowerCase();
  if (host == 'youtu.be' || host.endsWith('.youtu.be')) {
    final id = uri.pathSegments.isNotEmpty ? uri.pathSegments.first : '';
    return id.isEmpty ? rawUrl : 'https://www.youtube.com/embed/$id';
  }
  if (host.contains('youtube.com') || host.contains('youtube-nocookie.com')) {
    if (uri.path == '/watch') {
      final id = uri.queryParameters['v'] ?? '';
      return id.isEmpty ? rawUrl : 'https://www.youtube.com/embed/$id';
    }
    if (uri.pathSegments.isNotEmpty &&
        ['embed', 'shorts', 'live'].contains(uri.pathSegments.first)) {
      final id = uri.pathSegments.length > 1 ? uri.pathSegments[1] : '';
      return id.isEmpty ? rawUrl : 'https://www.youtube.com/embed/$id';
    }
  }
  if (host.contains('vimeo.com')) {
    final id = uri.pathSegments.isNotEmpty ? uri.pathSegments.last : '';
    return id.isEmpty ? rawUrl : 'https://player.vimeo.com/video/$id';
  }
  return rawUrl;
}

// VISOR DEL ALUMNO: muestra las lecciones de demostración creadas por el administrador.
// Los PDF se abren mediante su enlace; el visor PDF embebido se conectará al definir
// el paquete/servicio de documentos del proyecto.
class StudentLessonViewerPage extends StatefulWidget {
  final String courseTitle;
  final List<Map<String, dynamic>> modules;
  final int initialModuleIndex;
  final int initialLessonIndex;

  const StudentLessonViewerPage({
    super.key,
    required this.courseTitle,
    required this.modules,
    required this.initialModuleIndex,
    required this.initialLessonIndex,
  });

  @override
  State<StudentLessonViewerPage> createState() =>
      _StudentLessonViewerPageState();
}

class _StudentLessonViewerPageState extends State<StudentLessonViewerPage> {
  late int _moduleIndex;
  late int _lessonIndex;

  List<Map<String, dynamic>> get _currentLessons {
    if (_moduleIndex < 0 || _moduleIndex >= widget.modules.length) return [];
    final id = '${widget.modules[_moduleIndex]['id']}';
    return _demoLessonsStore[id] ?? [];
  }

  Map<String, dynamic>? get _currentLesson {
    if (_lessonIndex < 0 || _lessonIndex >= _currentLessons.length) return null;
    return _currentLessons[_lessonIndex];
  }

  List<Map<String, dynamic>> get _flatLessons {
    final result = <Map<String, dynamic>>[];
    for (var mi = 0; mi < widget.modules.length; mi++) {
      final module = widget.modules[mi];
      final lessons = _demoLessonsStore['${module['id']}'] ?? [];
      for (var li = 0; li < lessons.length; li++) {
        result.add({
          'moduleIndex': mi,
          'lessonIndex': li,
          'lesson': lessons[li],
        });
      }
    }
    return result;
  }

  @override
  void initState() {
    super.initState();
    _moduleIndex = widget.initialModuleIndex;
    _lessonIndex = widget.initialLessonIndex;
  }

  void _selectLesson(int moduleIndex, int lessonIndex) {
    setState(() {
      _moduleIndex = moduleIndex;
      _lessonIndex = lessonIndex;
    });
  }

  void _moveLesson(int direction) {
    final all = _flatLessons;
    final current = all.indexWhere(
      (item) =>
          item['moduleIndex'] == _moduleIndex &&
          item['lessonIndex'] == _lessonIndex,
    );
    final next = current + direction;
    if (next < 0 || next >= all.length) return;
    _selectLesson(
      all[next]['moduleIndex'] as int,
      all[next]['lessonIndex'] as int,
    );
  }

  Widget _sidebar() {
    return Container(
      decoration: BoxDecoration(
        color: UnixColors.card,
        border: Border.all(color: UnixColors.border),
        borderRadius: BorderRadius.circular(14),
      ),
      child: ListView(
        shrinkWrap: true,
        padding: const EdgeInsets.all(8),
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(10, 8, 10, 12),
            child: Text(
              'CONTENIDO DEL CURSO',
              style: TextStyle(
                color: UnixColors.muted,
                fontSize: 10,
                fontWeight: FontWeight.w800,
                letterSpacing: 1,
              ),
            ),
          ),
          for (var mi = 0; mi < widget.modules.length; mi++)
            ExpansionTile(
              key: PageStorageKey('viewer-module-$mi'),
              initiallyExpanded: mi == _moduleIndex,
              tilePadding: const EdgeInsets.symmetric(horizontal: 10),
              childrenPadding: const EdgeInsets.only(left: 8),
              title: Text(
                '${widget.modules[mi]['orden'] ?? mi + 1}. ${widget.modules[mi]['titulo'] ?? 'Módulo'}',
                style: const TextStyle(
                  fontWeight: FontWeight.w800,
                  fontSize: 13,
                ),
              ),
              children: [
                for (
                  var li = 0;
                  li <
                      (_demoLessonsStore['${widget.modules[mi]['id']}'] ?? [])
                          .length;
                  li++
                )
                  ListTile(
                    dense: true,
                    selected: mi == _moduleIndex && li == _lessonIndex,
                    selectedTileColor: UnixColors.selected,
                    leading: Icon(
                      Icons.play_lesson_outlined,
                      size: 18,
                      color: mi == _moduleIndex && li == _lessonIndex
                          ? const Color(0xFF2563EB)
                          : UnixColors.muted,
                    ),
                    title: Text(
                      '${(_demoLessonsStore['${widget.modules[mi]['id']}'] ?? [])[li]['titulo'] ?? 'Lección'}',
                      style: const TextStyle(fontSize: 12),
                    ),
                    onTap: () => _selectLesson(mi, li),
                  ),
                if ((_demoLessonsStore['${widget.modules[mi]['id']}'] ?? [])
                    .isEmpty)
                  Padding(
                    padding: const EdgeInsets.fromLTRB(14, 4, 14, 12),
                    child: Text(
                      'Sin lecciones disponibles',
                      style: TextStyle(color: UnixColors.muted, fontSize: 11),
                    ),
                  ),
              ],
            ),
        ],
      ),
    );
  }

  Widget _contentBlock(Map<String, dynamic> block) {
    final type = '${block['tipo'] ?? 'texto'}';
    final title = '${block['titulo'] ?? ''}';
    final content = '${block['contenido'] ?? ''}';
    switch (type) {
      case 'video':
        return panel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (title.isNotEmpty)
                Text(
                  title,
                  style: const TextStyle(fontWeight: FontWeight.w800),
                ),
              const SizedBox(height: 10),
              PortalVideo(url: content, embed: _lessonVideoEmbed(content)),
            ],
          ),
        );
      case 'codigo':
        return Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: const Color(0xFF0B1728),
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: UnixColors.border),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(
                    Icons.code_rounded,
                    color: Color(0xFF60A5FA),
                    size: 18,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      title.isEmpty ? 'Código' : title,
                      style: const TextStyle(
                        color: Colors.white,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                  IconButton(
                    tooltip: 'Copiar código',
                    onPressed: () async {
                      await Clipboard.setData(ClipboardData(text: content));

                      if (!mounted) return;

                      notice(context, 'Código copiado.');
                    },
                    icon: const Icon(
                      Icons.copy_rounded,
                      color: Colors.white70,
                      size: 18,
                    ),
                  ),
                ],
              ),
              SelectableText(
                content,
                style: const TextStyle(
                  color: Color(0xFFE2E8F0),
                  fontFamily: 'monospace',
                  height: 1.6,
                ),
              ),
            ],
          ),
        );
      case 'pdf':
        return panel(
          child: Row(
            children: [
              const Icon(
                Icons.picture_as_pdf_rounded,
                color: Color(0xFFDC5555),
                size: 30,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title.isEmpty ? 'Documento PDF' : title,
                      style: const TextStyle(fontWeight: FontWeight.w800),
                    ),
                    const SizedBox(height: 3),
                    Text(
                      'Documento de apoyo · Abre el archivo',
                      style: TextStyle(color: UnixColors.muted, fontSize: 12),
                    ),
                  ],
                ),
              ),
              FilledButton.tonal(
                onPressed: content.trim().isEmpty
                    ? null
                    : () => openPortalLink(context, content),
                child: const Text('Abrir PDF'),
              ),
            ],
          ),
        );
      case 'ejercicio':
        return panel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(
                    Icons.assignment_outlined,
                    color: Color(0xFFD28B32),
                  ),
                  const SizedBox(width: 8),
                  Text(
                    title.isEmpty ? 'Ejercicio práctico' : title,
                    style: const TextStyle(fontWeight: FontWeight.w800),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Text(content),
            ],
          ),
        );
      case 'cuestionario':
        return panel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(Icons.quiz_outlined, color: Color(0xFF8B5CF6)),
                  const SizedBox(width: 8),
                  Text(
                    title.isEmpty ? 'Cuestionario' : title,
                    style: const TextStyle(fontWeight: FontWeight.w800),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Text(content),
              const SizedBox(height: 8),
              Text(
                'La evaluación interactiva se conectará en una siguiente etapa.',
                style: TextStyle(color: UnixColors.muted, fontSize: 12),
              ),
            ],
          ),
        );
      default:
        return panel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (title.isNotEmpty)
                Text(
                  title,
                  style: const TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              if (title.isNotEmpty) const SizedBox(height: 8),
              SelectableText(
                content,
                style: const TextStyle(fontSize: 15, height: 1.7),
              ),
            ],
          ),
        );
    }
  }

  Widget _lessonBody() {
    final lesson = _currentLesson;
    if (lesson == null) {
      return emptyPanel(
        'Selecciona una lección del panel izquierdo para comenzar.',
      );
    }
    final blocks = records(lesson['contenido_bloques']);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          '${widget.modules[_moduleIndex]['titulo']}',
          style: TextStyle(color: UnixColors.muted, fontSize: 12),
        ),
        const SizedBox(height: 8),
        Text(
          '${lesson['titulo'] ?? 'Lección'}',
          style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w800),
        ),
        if ('${lesson['descripcion'] ?? ''}'.trim().isNotEmpty) ...[
          const SizedBox(height: 8),
          Text(
            '${lesson['descripcion']}',
            style: TextStyle(color: UnixColors.muted, height: 1.5),
          ),
        ],
        const SizedBox(height: 22),
        if (blocks.isEmpty)
          emptyPanel('Esta lección todavía no tiene contenido.'),
        for (final block in blocks) ...[
          _contentBlock(block),
          const SizedBox(height: 14),
        ],
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: OutlinedButton.icon(
                onPressed:
                    _flatLessons.indexWhere(
                          (item) =>
                              item['moduleIndex'] == _moduleIndex &&
                              item['lessonIndex'] == _lessonIndex,
                        ) <=
                        0
                    ? null
                    : () => _moveLesson(-1),
                icon: const Icon(Icons.arrow_back),
                label: const Text('Anterior'),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: FilledButton.icon(
                onPressed: () {
                  notice(
                    context,
                    'Lección marcada como revisada. El progreso se conectará al backend más adelante.',
                  );
                  _moveLesson(1);
                },
                icon: const Icon(Icons.arrow_forward),
                label: const Text('Siguiente'),
              ),
            ),
          ],
        ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return PortalScaffold(
      title: widget.courseTitle,
      child: LayoutBuilder(
        builder: (context, constraints) {
          final wide = constraints.maxWidth >= 760;
          if (wide) {
            return SizedBox(
              height: 680,
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SizedBox(width: 285, child: _sidebar()),
                  const SizedBox(width: 18),
                  Expanded(child: SingleChildScrollView(child: _lessonBody())),
                ],
              ),
            );
          }
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              SizedBox(height: 230, child: _sidebar()),
              const SizedBox(height: 16),
              _lessonBody(),
            ],
          );
        },
      ),
    );
  }
}
