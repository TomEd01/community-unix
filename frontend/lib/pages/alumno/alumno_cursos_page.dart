import 'package:flutter/material.dart';
import '../../theme/unix_theme.dart';
import '../../portal/courses.dart';

class AlumnoCursosPage extends StatelessWidget {
  const AlumnoCursosPage({super.key});

  static const Color _orange = Color(0xFFFF8A24);
  static const Color _green = Color(0xFF20B889);
  static const Color _blue = Color(0xFF398BFF);
  static const Color _purple = Color(0xFF9B70F5);

  // Paleta adaptativa: modo oscuro y modo claro.
  static bool get _dark => UnixColors.dark;

  static Color get _background =>
      _dark ? const Color(0xFF071321) : const Color(0xFFF3F6FA);

  static Color get _surface =>
      _dark ? const Color(0xFF101F30) : const Color(0xFFFFFFFF);

  static Color get _text =>
      _dark ? const Color(0xFFF4F7FB) : const Color(0xFF172B42);

  static Color get _muted =>
      _dark ? const Color(0xFF91A4B8) : const Color(0xFF64748B);

  static Color get _border =>
      _dark ? const Color(0xFF25415B) : const Color(0xFFDCE5EF);

  static Color get _heroStart =>
      _dark ? const Color(0xFF172E47) : const Color(0xFFE5EFFB);

  static Color get _heroEnd =>
      _dark ? const Color(0xFF0D1B2B) : const Color(0xFFF8FAFD);

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return Container(
      color: _background,
      child: LayoutBuilder(
        builder: (context, constraints) {
          final width = constraints.maxWidth;
          final mobile = width < 600;
          final tablet = width >= 600 && width < 1000;

          return SingleChildScrollView(
            padding: EdgeInsets.fromLTRB(
              mobile ? 16 : 30,
              mobile ? 20 : 30,
              mobile ? 16 : 30,
              48,
            ),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1320),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _buildHeader(mobile),
                    const SizedBox(height: 28),
                    _buildHero(mobile),
                    const SizedBox(height: 38),
                    _buildSectionHeading(
                      'Explora por nivel',
                      'Encuentra la ruta que mejor se adapte a tus conocimientos.',
                      icon: Icons.route_rounded,
                    ),
                    const SizedBox(height: 20),
                    _buildLevels(mobile, tablet),
                    const SizedBox(height: 42),
                    _buildSectionHeading(
                      'Continúa aprendiendo',
                      'Descubre cursos y desarrolla nuevas habilidades.',
                      icon: Icons.auto_stories_rounded,
                    ),
                    const SizedBox(height: 20),
                    _buildCourses(mobile, tablet),
                    const SizedBox(height: 28),
                    _buildBottomBanner(mobile),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _buildHeader(bool mobile) {
    return Row(
      children: [
        Container(
          width: 46,
          height: 46,
          decoration: BoxDecoration(
            color: _orange.withValues(alpha: 0.13),
            borderRadius: BorderRadius.circular(14),
          ),
          child: const Icon(Icons.school_rounded, color: _orange, size: 25),
        ),
        const SizedBox(width: 13),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'AULA UNIX',
                style: TextStyle(
                  color: _text,
                  fontSize: 16,
                  fontWeight: FontWeight.w900,
                  letterSpacing: 1.2,
                ),
              ),
              Text(
                'Tu espacio de aprendizaje',
                style: TextStyle(color: _muted, fontSize: 12),
              ),
            ],
          ),
        ),
        if (!mobile)
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 9),
            decoration: BoxDecoration(
              color: _surface,
              borderRadius: BorderRadius.circular(30),
              border: Border.all(color: _border),
            ),
            child: Row(
              children: [
                const Icon(Icons.terminal_rounded, color: _orange, size: 17),
                const SizedBox(width: 7),
                Text(
                  'COMUNIDAD UNIX',
                  style: TextStyle(
                    color: _text,
                    fontSize: 10,
                    fontWeight: FontWeight.w800,
                    letterSpacing: 0.8,
                  ),
                ),
              ],
            ),
          ),
      ],
    );
  }

  Widget _buildHero(bool mobile) {
    return Container(
      width: double.infinity,
      padding: EdgeInsets.all(mobile ? 23 : 36),
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [_heroStart, _heroEnd],
        ),
        borderRadius: BorderRadius.circular(25),
        border: Border.all(color: _border),
      ),
      child: Stack(
        children: [
          Positioned(
            right: mobile ? -5 : 15,
            top: mobile ? 0 : 5,
            child: Icon(
              Icons.code_rounded,
              size: mobile ? 100 : 180,
              color: _blue.withValues(alpha: _dark ? 0.09 : 0.12),
            ),
          ),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 7,
                ),
                decoration: BoxDecoration(
                  color: _orange.withValues(alpha: 0.13),
                  borderRadius: BorderRadius.circular(30),
                ),
                child: const Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.auto_awesome_rounded, color: _orange, size: 14),
                    SizedBox(width: 7),
                    Text(
                      'APRENDE · PRACTICA · DOMINA',
                      style: TextStyle(
                        color: _orange,
                        fontSize: 10,
                        fontWeight: FontWeight.w900,
                        letterSpacing: 1,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 22),
              Text(
                'Tu conocimiento,\ntu siguiente nivel.',
                style: TextStyle(
                  color: _text,
                  fontSize: mobile ? 31 : 43,
                  height: 1.08,
                  fontWeight: FontWeight.w900,
                  letterSpacing: -1,
                ),
              ),
              const SizedBox(height: 14),
              ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 520),
                child: Text(
                  'Explora el mundo Linux a tu ritmo. '
                  'Aprende nuevas herramientas, fortalece tus habilidades '
                  'y construye tu propio camino.',
                  style: TextStyle(color: _muted, fontSize: 14, height: 1.65),
                ),
              ),
              const SizedBox(height: 23),
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(Icons.verified_rounded, color: _green, size: 18),
                  const SizedBox(width: 8),
                  Text(
                    'Aprendizaje a tu propio ritmo',
                    style: TextStyle(
                      color: _text,
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildSectionHeading(
    String title,
    String subtitle, {
    required IconData icon,
  }) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Container(
          width: 42,
          height: 42,
          decoration: BoxDecoration(
            color: _orange.withValues(alpha: 0.12),
            borderRadius: BorderRadius.circular(12),
          ),
          child: Icon(icon, color: _orange, size: 21),
        ),
        const SizedBox(width: 13),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                title,
                style: TextStyle(
                  color: _text,
                  fontSize: 22,
                  fontWeight: FontWeight.w900,
                ),
              ),
              const SizedBox(height: 5),
              Text(
                subtitle,
                style: TextStyle(color: _muted, fontSize: 13, height: 1.4),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildLevels(bool mobile, bool tablet) {
    final levels = <_LevelData>[
      _LevelData(
        name: 'Principiante',
        level: 'principiante',
        headline: 'Comienza desde cero',
        description:
            'Conoce Linux, aprende a utilizar la terminal y domina los comandos esenciales.',
        icon: Icons.rocket_launch_rounded,
        color: _green,
        tag: 'PRIMEROS PASOS',
      ),
      _LevelData(
        name: 'Intermedio',
        level: 'intermedio',
        headline: 'Amplía tus habilidades',
        description:
            'Profundiza en administración, redes, scripting y herramientas del sistema.',
        icon: Icons.terminal_rounded,
        color: _blue,
        tag: 'SIGUIENTE NIVEL',
      ),
      _LevelData(
        name: 'Avanzado',
        level: 'avanzado',
        headline: 'Domina el ecosistema',
        description:
            'Explora servidores, seguridad, automatización y tecnologías avanzadas.',
        icon: Icons.security_rounded,
        color: _purple,
        tag: 'NIVEL EXPERTO',
      ),
    ];

    if (mobile) {
      return Column(
        children: levels
            .map(
              (level) => Padding(
                padding: const EdgeInsets.only(bottom: 15),
                child: _LevelCard(data: level),
              ),
            )
            .toList(),
      );
    }

    return GridView.builder(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      itemCount: levels.length,
      gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: tablet ? 2 : 3,
        crossAxisSpacing: 16,
        mainAxisSpacing: 16,
        mainAxisExtent: 290,
      ),
      itemBuilder: (context, index) {
        return _LevelCard(data: levels[index]);
      },
    );
  }

  Widget _buildCourses(bool mobile, bool tablet) {
    return const PortalCourses();
  }

  // Banner
  Widget _buildBottomBanner(bool mobile) {
    return Container(
      padding: const EdgeInsets.all(22),
      decoration: BoxDecoration(
        color: _surface,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: _border),
      ),
      child: Row(
        children: [
          const Icon(Icons.lightbulb_outline_rounded, color: _orange, size: 28),
          const SizedBox(width: 15),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'El aprendizaje no se detiene.',
                  style: TextStyle(
                    color: _text,
                    fontWeight: FontWeight.w800,
                    fontSize: 14,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  'Cada nuevo conocimiento cuenta en tu camino.',
                  style: TextStyle(color: _muted, fontSize: 12),
                ),
              ],
            ),
          ),
          if (!mobile) const Icon(Icons.arrow_forward_rounded, color: _orange),
        ],
      ),
    );
  }
}
// Aquí comienza la clase _LevelData

class _LevelData {
  final String name;
  final String level;
  final String headline;
  final String description;
  final String tag;
  final IconData icon;
  final Color color;

  const _LevelData({
    required this.name,
    required this.level,
    required this.headline,
    required this.description,
    required this.tag,
    required this.icon,
    required this.color,
  });
}

class _LevelCard extends StatelessWidget {
  final _LevelData data;

  const _LevelCard({required this.data});

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return Container(
      padding: const EdgeInsets.all(22),
      decoration: BoxDecoration(
        color: AlumnoCursosPage._surface,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: AlumnoCursosPage._border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 49,
                height: 49,
                decoration: BoxDecoration(
                  color: data.color.withValues(alpha: 0.13),
                  borderRadius: BorderRadius.circular(15),
                ),
                child: Icon(data.icon, color: data.color, size: 25),
              ),
              const Spacer(),
              Flexible(
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 9,
                    vertical: 6,
                  ),
                  decoration: BoxDecoration(
                    color: data.color.withValues(alpha: 0.10),
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: Text(
                    data.tag,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: data.color,
                      fontSize: 9,
                      fontWeight: FontWeight.w900,
                      letterSpacing: 0.5,
                    ),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 22),
          Text(
            data.name,
            style: TextStyle(
              color: data.color,
              fontSize: 12,
              fontWeight: FontWeight.w900,
              letterSpacing: 0.7,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            data.headline,
            style: TextStyle(
              color: AlumnoCursosPage._text,
              fontSize: 19,
              fontWeight: FontWeight.w900,
            ),
          ),
          const SizedBox(height: 10),
          Expanded(
            child: Text(
              data.description,
              style: TextStyle(
                color: AlumnoCursosPage._muted,
                fontSize: 12.5,
                height: 1.55,
              ),
            ),
          ),
          const SizedBox(height: 17),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton(
              onPressed: () {
                if (data.level == 'principiante') {
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) => const BeginnerRouteDemoPage(),
                    ),
                  );
                  return;
                }

                // Intermedio y avanzado conservan su navegación original.
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => Scaffold(
                      backgroundColor: AlumnoCursosPage._background,
                      appBar: AppBar(title: Text('Nivel ${data.name}')),
                      body: SafeArea(
                        child: LayoutBuilder(
                          builder: (context, constraints) {
                            return SingleChildScrollView(
                              padding: const EdgeInsets.all(20),
                              child: Center(
                                child: ConstrainedBox(
                                  constraints: const BoxConstraints(
                                    maxWidth: 1200,
                                  ),
                                  child: SizedBox(
                                    width: double.infinity,
                                    child: PortalCourses(
                                      levelFilter: data.level,
                                    ),
                                  ),
                                ),
                              ),
                            );
                          },
                        ),
                      ),
                    ),
                  ),
                );
              },
              style: OutlinedButton.styleFrom(
                foregroundColor: data.color,
                side: BorderSide(color: data.color.withValues(alpha: 0.45)),
                padding: const EdgeInsets.symmetric(vertical: 14),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                ),
              ),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Text(
                    data.level == 'principiante'
                        ? 'Aprende desde cero'
                        : 'Explorar nivel',
                    style: TextStyle(fontWeight: FontWeight.w800),
                  ),
                  SizedBox(width: 8),
                  Icon(Icons.arrow_forward_rounded, size: 17),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _CourseData {
  final String title;
  final String category;
  final String description;
  final IconData icon;
  final Color color;

  const _CourseData({
    required this.title,
    required this.category,
    required this.description,
    required this.icon,
    required this.color,
  });
}

// ignore: unused_element
class _CourseCard extends StatelessWidget {
  final _CourseData data;

  const _CourseCard({required this.data});

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: AlumnoCursosPage._surface,
        borderRadius: BorderRadius.circular(19),
        border: Border.all(color: AlumnoCursosPage._border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 45,
                height: 45,
                decoration: BoxDecoration(
                  color: data.color.withValues(alpha: 0.13),
                  borderRadius: BorderRadius.circular(13),
                ),
                child: Icon(data.icon, color: data.color),
              ),
              const Spacer(),
              Icon(
                Icons.bookmark_border_rounded,
                color: AlumnoCursosPage._muted,
                size: 21,
              ),
            ],
          ),
          const SizedBox(height: 17),
          Text(
            data.category,
            style: TextStyle(
              color: data.color,
              fontSize: 10,
              fontWeight: FontWeight.w900,
              letterSpacing: 0.8,
            ),
          ),
          const SizedBox(height: 7),
          Text(
            data.title,
            style: TextStyle(
              color: AlumnoCursosPage._text,
              fontSize: 17,
              fontWeight: FontWeight.w900,
            ),
          ),
          const SizedBox(height: 8),
          Expanded(
            child: Text(
              data.description,
              style: TextStyle(
                color: AlumnoCursosPage._muted,
                fontSize: 12,
                height: 1.5,
              ),
            ),
          ),
          const SizedBox(height: 13),
          Divider(color: AlumnoCursosPage._border, height: 1),
          const SizedBox(height: 12),
          InkWell(
            borderRadius: BorderRadius.circular(8),
            onTap: () {
              ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(
                  content: Text(
                    'El contenido del curso estará disponible próximamente.',
                  ),
                ),
              );
            },
            child: Row(
              children: [
                Text(
                  'Ver curso',
                  style: TextStyle(
                    color: data.color,
                    fontWeight: FontWeight.w800,
                    fontSize: 12,
                  ),
                ),
                const Spacer(),
                Icon(Icons.arrow_forward_rounded, color: data.color, size: 18),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class BeginnerRouteDemoPage extends StatelessWidget {
  const BeginnerRouteDemoPage({super.key});

  static const Color _blue = Color(0xFF398BFF);

  static const List<_DemoTopic> _topics = [
    _DemoTopic(
      title: 'Introducción a Linux',
      subtitle: 'Conoce el sistema y sus distribuciones.',
      icon: Icons.computer_rounded,
      duration: '20 min',
      xp: 50,
      lessons: [
        '¿Qué es Linux?',
        'Distribuciones más conocidas',
        'Escritorio y entorno de trabajo',
      ],
    ),
    _DemoTopic(
      title: 'Primeros pasos en la terminal',
      subtitle: 'Aprende a moverte por la consola.',
      icon: Icons.terminal_rounded,
      duration: '30 min',
      xp: 70,
      lessons: [
        '¿Qué es la terminal?',
        'Abrir y utilizar una consola',
        'Estructura de comandos',
      ],
    ),
    _DemoTopic(
      title: 'Comandos esenciales',
      subtitle: 'Domina los comandos que usarás todos los días.',
      icon: Icons.code_rounded,
      duration: '35 min',
      xp: 100,
      lessons: [
        'pwd: conocer tu ubicación',
        'ls: listar archivos',
        'cd: cambiar de directorio',
        'clear: limpiar la terminal',
      ],
    ),
    _DemoTopic(
      title: 'Gestión de archivos y carpetas',
      subtitle: 'Organiza tu información desde la terminal.',
      icon: Icons.folder_copy_outlined,
      duration: '35 min',
      xp: 100,
      lessons: [
        'Crear carpetas con mkdir',
        'Crear archivos con touch',
        'Copiar, mover y renombrar',
        'Eliminar archivos y carpetas',
      ],
    ),
    _DemoTopic(
      title: 'Usuarios y permisos',
      subtitle: 'Entiende quién puede acceder a tus archivos.',
      icon: Icons.admin_panel_settings_outlined,
      duration: '30 min',
      xp: 100,
      lessons: [
        'Usuarios y grupos',
        'Permisos de lectura, escritura y ejecución',
        'Introducción a chmod',
      ],
    ),
    _DemoTopic(
      title: 'Práctica final',
      subtitle: 'Pon a prueba lo que aprendiste.',
      icon: Icons.emoji_events_outlined,
      duration: '25 min',
      xp: 150,
      lessons: [
        'Recorrido por directorios',
        'Crear y organizar archivos',
        'Reto: prepara tu espacio de trabajo',
      ],
    ),
  ];

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    final dark = UnixColors.dark;
    final background = dark ? const Color(0xFF071321) : const Color(0xFFF3F6FA);
    final surface = dark ? const Color(0xFF101F30) : Colors.white;
    final text = dark ? const Color(0xFFF4F7FB) : const Color(0xFF172B42);
    final muted = dark ? const Color(0xFF91A4B8) : const Color(0xFF64748B);
    final border = dark ? const Color(0xFF25415B) : const Color(0xFFDCE5EF);

    return Scaffold(
      backgroundColor: background,
      appBar: AppBar(
        title: const Text('Comienza desde cero'),
        backgroundColor: dark ? const Color(0xFF092037) : Colors.white,
        foregroundColor: text,
        elevation: 0,
      ),
      body: LayoutBuilder(
        builder: (context, constraints) {
          final mobile = constraints.maxWidth < 650;
          return SingleChildScrollView(
            padding: EdgeInsets.all(mobile ? 16 : 28),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1050),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _routeHero(text, muted, mobile),
                    const SizedBox(height: 20),
                    _progressCard(surface, border, text, muted),
                    const SizedBox(height: 28),
                    Text(
                      'Tu ruta de aprendizaje',
                      style: TextStyle(
                        color: text,
                        fontSize: 22,
                        fontWeight: FontWeight.w900,
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Explora los temas y sus lecciones.',
                      style: TextStyle(color: muted, fontSize: 13),
                    ),
                    const SizedBox(height: 15),
                    for (var i = 0; i < _topics.length; i++)
                      _topicCard(
                        context,
                        _topics[i],
                        i,
                        surface,
                        border,
                        text,
                        muted,
                      ),
                    const SizedBox(height: 12),
                    Text(
                      'Contenido de demostración · No se guarda en el servidor',
                      style: TextStyle(color: muted, fontSize: 11),
                    ),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _routeHero(Color text, Color muted, bool mobile) {
    return Container(
      width: double.infinity,
      padding: EdgeInsets.all(mobile ? 21 : 28),
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          colors: [Color(0xFF164E9A), Color(0xFF2563EB), Color(0xFF0E7490)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 6),
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: 0.17),
              borderRadius: BorderRadius.circular(30),
            ),
            child: const Text(
              'RUTA PRINCIPIANTE',
              style: TextStyle(
                color: Colors.white,
                fontSize: 10,
                fontWeight: FontWeight.w900,
                letterSpacing: 0.7,
              ),
            ),
          ),
          const SizedBox(height: 15),
          Text(
            'Linux desde cero',
            style: TextStyle(
              color: Colors.white,
              fontSize: mobile ? 25 : 31,
              fontWeight: FontWeight.w900,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            'Construye una base sólida en Linux con seis temas '
            'prácticos, explicados paso a paso.',
            style: TextStyle(
              color: Colors.white.withValues(alpha: 0.9),
              fontSize: 13,
              height: 1.5,
            ),
          ),
          const SizedBox(height: 18),
          const Wrap(
            spacing: 9,
            runSpacing: 9,
            children: [
              _HeroPill(icon: Icons.menu_book_rounded, label: '6 temas'),
              _HeroPill(icon: Icons.play_circle_outline, label: '20 lecciones'),
              _HeroPill(icon: Icons.bolt_rounded, label: '570 XP'),
            ],
          ),
        ],
      ),
    );
  }

  Widget _progressCard(Color surface, Color border, Color text, Color muted) {
    return Container(
      padding: const EdgeInsets.all(19),
      decoration: BoxDecoration(
        color: surface,
        borderRadius: BorderRadius.circular(17),
        border: Border.all(color: border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.track_changes_rounded, color: _blue),
              const SizedBox(width: 9),
              Expanded(
                child: Text(
                  'Tu progreso',
                  style: TextStyle(color: text, fontWeight: FontWeight.w800),
                ),
              ),
              Text(
                '0%',
                style: TextStyle(
                  color: _blue,
                  fontWeight: FontWeight.w900,
                  fontSize: 17,
                ),
              ),
            ],
          ),
          const SizedBox(height: 13),
          const ClipRRect(
            borderRadius: BorderRadius.all(Radius.circular(20)),
            child: LinearProgressIndicator(
              value: 0,
              minHeight: 9,
              backgroundColor: Color(0xFF193752),
              valueColor: AlwaysStoppedAnimation<Color>(_blue),
            ),
          ),
          const SizedBox(height: 9),
          Text(
            '0 de 6 temas completados · Vista de demostración',
            style: TextStyle(color: muted, fontSize: 11),
          ),
        ],
      ),
    );
  }

  Widget _topicCard(
    BuildContext context,
    _DemoTopic topic,
    int index,
    Color surface,
    Color border,
    Color text,
    Color muted,
  ) {
    final color = [
      const Color(0xFF20B889),
      const Color(0xFF398BFF),
      const Color(0xFF9B70F5),
      const Color(0xFFFF8A24),
      const Color(0xFF20B889),
      const Color(0xFFFFB547),
    ][index];

    return Container(
      margin: const EdgeInsets.only(bottom: 11),
      decoration: BoxDecoration(
        color: surface,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: border),
      ),
      child: Theme(
        data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
        child: ExpansionTile(
          tilePadding: const EdgeInsets.symmetric(horizontal: 15, vertical: 7),
          childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
          leading: Container(
            width: 43,
            height: 43,
            decoration: BoxDecoration(
              color: color.withValues(alpha: 0.13),
              borderRadius: BorderRadius.circular(12),
            ),
            child: Icon(topic.icon, color: color),
          ),
          title: Text(
            '${(index + 1).toString().padLeft(2, '0')}. ${topic.title}',
            style: TextStyle(
              color: text,
              fontSize: 14,
              fontWeight: FontWeight.w800,
            ),
          ),
          subtitle: Padding(
            padding: const EdgeInsets.only(top: 5),
            child: Text(
              '${topic.duration} · ${topic.xp} XP',
              style: TextStyle(color: muted, fontSize: 11),
            ),
          ),
          children: [
            Align(
              alignment: Alignment.centerLeft,
              child: Text(
                topic.subtitle,
                style: TextStyle(color: muted, fontSize: 12, height: 1.5),
              ),
            ),
            const SizedBox(height: 10),
            for (
              var lessonIndex = 0;
              lessonIndex < topic.lessons.length;
              lessonIndex++
            )
              ListTile(
                dense: true,
                contentPadding: EdgeInsets.zero,
                leading: Icon(
                  Icons.play_circle_outline_rounded,
                  color: color,
                  size: 21,
                ),
                title: Text(
                  topic.lessons[lessonIndex],
                  style: TextStyle(color: text, fontSize: 12),
                ),
                trailing: Icon(
                  Icons.lock_outline_rounded,
                  color: muted,
                  size: 16,
                ),
                onTap: () {
                  ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(
                      content: Text(
                        'Lección de ejemplo. El contenido se conectará más adelante.',
                      ),
                    ),
                  );
                },
              ),
          ],
        ),
      ),
    );
  }
}

class _HeroPill extends StatelessWidget {
  final IconData icon;
  final String label;

  const _HeroPill({required this.icon, required this.label});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.16),
        borderRadius: BorderRadius.circular(30),
        border: Border.all(color: Colors.white.withValues(alpha: 0.22)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, color: Colors.white, size: 15),
          const SizedBox(width: 6),
          Text(
            label,
            style: const TextStyle(
              color: Colors.white,
              fontSize: 11,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}

class _DemoTopic {
  final String title;
  final String subtitle;
  final IconData icon;
  final String duration;
  final int xp;
  final List<String> lessons;

  const _DemoTopic({
    required this.title,
    required this.subtitle,
    required this.icon,
    required this.duration,
    required this.xp,
    required this.lessons,
  });
}
