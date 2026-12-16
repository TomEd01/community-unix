// ignore_for_file: unused_element_parameter

import 'package:flutter/foundation.dart';
import '../theme/unix_theme.dart';
import 'dart:ui' as ui;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

const String _itcAsset = 'assets/assetsimagesitc_cancun.png';

const Color _deep = Color(0xFF061C31);
const Color _mid = Color(0xFF0B2E4F);
const Color _sky = Color(0xFF5AA9E6);
const Color _softText = Color(0xFFC9D4DE);

// Tipografía "código" sin cargar fuentes externas.
const TextStyle _mono = TextStyle(
  fontFamily: 'monospace',
  fontFamilyFallback: ['Consolas', 'Menlo', 'Courier New'],
);

Duration _dur(BuildContext context, int ms) {
  return MediaQuery.disableAnimationsOf(context)
      ? Duration.zero
      : Duration(milliseconds: ms);
}

/// Clasifica el ancho disponible y centraliza medidas responsive.
class _Screen {
  const _Screen(this.width);

  final double width;

  bool get small => width < 376;
  bool get phone => width < 600;
  bool get tablet => width >= 600 && width < 900;
  bool get desktop => width >= 900;
  bool get wide => width >= 1440;

  double get maxWidth => wide ? 1360 : 1248;

  double get pad {
    if (small) return 16;
    if (phone) return 20;
    if (tablet) return 32;
    if (width < 1200) return 40;
    return 56;
  }

  double get sectionV {
    if (phone) return 56;
    if (tablet) return 72;
    return 96;
  }

  double get h2 {
    if (small) return 26;
    if (phone) return 28;
    if (tablet) return 34;
    if (wide) return 46;
    return 40;
  }
}

Widget _constrain(
  _Screen s, {
  required Widget child,
  double top = 0,
  double bottom = 0,
}) {
  return Center(
    child: ConstrainedBox(
      constraints: BoxConstraints(maxWidth: s.maxWidth),
      child: Padding(
        padding: EdgeInsets.fromLTRB(s.pad, top, s.pad, bottom),
        child: child,
      ),
    ),
  );
}

// ═════════════════════════════════ Página ═════════════════════════════════

class BienvenidaPage extends StatefulWidget {
  const BienvenidaPage({super.key, required this.onRegister});

  final VoidCallback onRegister;

  static Color get cream => UnixColors.background;
  static Color get paper => UnixColors.card;
  static Color get navy => UnixColors.text;
  static Color get muted => UnixColors.muted;
  static Color get line => UnixColors.border;

  @override
  State<BienvenidaPage> createState() => _BienvenidaPageState();
}

class _BienvenidaPageState extends State<BienvenidaPage> {
  static const Map<String, String> _navLabels = {
    'inicio': 'Inicio',
    'eventos': 'Eventos',
    'comunidad': 'Comunidad',
    'acerca': 'Acerca de',
  };

  // Orden en que aparecen las secciones en la página.
  static const List<String> _pageOrder = [
    'inicio',
    'eventos',
    'acerca',
    'comunidad',
  ];

  final Map<String, GlobalKey> _sectionKeys = {
    'inicio': GlobalKey(),
    'eventos': GlobalKey(),
    'comunidad': GlobalKey(),
    'acerca': GlobalKey(),
  };

  final GlobalKey _viewKey = GlobalKey();
  final ScrollController _scroll = ScrollController();
  final ValueNotifier<String> _active = ValueNotifier<String>('inicio');
  final ValueNotifier<double> _progress = ValueNotifier<double>(0);

  @override
  void initState() {
    super.initState();
    _scroll.addListener(_onScroll);
    WidgetsBinding.instance.addPostFrameCallback((_) => _onScroll());
  }

  @override
  void dispose() {
    _scroll.removeListener(_onScroll);
    _scroll.dispose();
    _active.dispose();
    _progress.dispose();
    super.dispose();
  }

  void _onScroll() {
    if (!mounted || !_scroll.hasClients) return;

    final position = _scroll.position;
    final extent = position.maxScrollExtent;
    _progress.value = extent <= 0
        ? 0
        : (position.pixels / extent).clamp(0.0, 1.0).toDouble();

    final view = _viewKey.currentContext?.findRenderObject();
    if (view is! RenderBox || !view.attached) return;

    final threshold =
        view.localToGlobal(Offset.zero).dy + view.size.height * 0.35;
    var current = _pageOrder.first;
    for (final id in _pageOrder) {
      final box = _sectionKeys[id]?.currentContext?.findRenderObject();
      if (box is RenderBox &&
          box.attached &&
          box.localToGlobal(Offset.zero).dy <= threshold) {
        current = id;
      }
    }
    if (_active.value != current) _active.value = current;
  }

  void _scrollToSection(String section) {
    final targetContext = _sectionKeys[section]?.currentContext;
    if (targetContext == null) return;

    Scrollable.ensureVisible(
      targetContext,
      duration: _dur(targetContext, 500),
      curve: Curves.easeInOutCubic,
    );
  }

  KeyEventResult _handleScrollKey(FocusNode node, KeyEvent event) {
    if (event is! KeyDownEvent && event is! KeyRepeatEvent) {
      return KeyEventResult.ignored;
    }

    if (!_scroll.hasClients) return KeyEventResult.ignored;

    final position = _scroll.position;
    double target = position.pixels;

    switch (event.logicalKey) {
      case LogicalKeyboardKey.arrowDown:
        target += 80;
        break;
      case LogicalKeyboardKey.arrowUp:
        target -= 80;
        break;
      case LogicalKeyboardKey.pageDown:
        target += position.viewportDimension * 0.85;
        break;
      case LogicalKeyboardKey.pageUp:
        target -= position.viewportDimension * 0.85;
        break;
      case LogicalKeyboardKey.home:
        target = 0;
        break;
      case LogicalKeyboardKey.end:
        target = position.maxScrollExtent;
        break;
      default:
        return KeyEventResult.ignored;
    }

    _scroll.animateTo(
      target.clamp(0.0, position.maxScrollExtent).toDouble(),
      duration: const Duration(milliseconds: 180),
      curve: Curves.easeOut,
    );

    return KeyEventResult.handled;
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return Scaffold(
      backgroundColor: BienvenidaPage.cream,
      body: Column(
        children: [
          _NavBar(
            labels: _navLabels,
            active: _active,
            progress: _progress,
            onNavigate: _scrollToSection,
            onRegister: widget.onRegister,
          ),
          Expanded(
            child: SafeArea(
              top: false,
              child: Focus(
                autofocus: true,
                onKeyEvent: _handleScrollKey,
                child: SingleChildScrollView(
                  key: _viewKey,
                  controller: _scroll,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      _Hero(
                        anchor: _sectionKeys['inicio']!,
                        onRegister: widget.onRegister,
                        onMore: () => _scrollToSection('acerca'),
                      ),
                      _Benefits(anchor: _sectionKeys['eventos']!),
                      _About(
                        anchor: _sectionKeys['acerca']!,
                        onRegister: widget.onRegister,
                      ),
                      _Audience(anchor: _sectionKeys['comunidad']!),
                      _Footer(
                        labels: _navLabels,
                        onNavigate: _scrollToSection,
                        onRegister: widget.onRegister,
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

// ═════════════════════════════════ Navbar ═════════════════════════════════

class _Brand extends StatelessWidget {
  const _Brand({this.onDark = false});

  final bool onDark;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    final top = onDark ? _softText : UnixColors.muted;
    final bottom = onDark ? Colors.white : UnixColors.text;

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Stack(
          clipBehavior: Clip.none,
          children: [
            Container(
              width: 36,
              height: 36,
              decoration: BoxDecoration(
                color: _deep,
                borderRadius: BorderRadius.circular(6),
                border: onDark ? Border.all(color: Colors.white24) : null,
              ),
              child: const Icon(
                Icons.groups_rounded,
                color: Colors.white,
                size: 20,
              ),
            ),
            Positioned(
              right: -3,
              bottom: -3,
              child: Container(width: 9, height: 9, color: UnixColors.orange),
            ),
          ],
        ),
        const SizedBox(width: 12),
        Flexible(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                'COMUNIDAD',
                overflow: TextOverflow.ellipsis,
                style: _mono.copyWith(
                  color: top,
                  fontSize: 9.5,
                  letterSpacing: 2.2,
                  fontWeight: FontWeight.w700,
                  height: 1.1,
                ),
              ),
              Text(
                'UNIX ITC',
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  color: bottom,
                  fontSize: 18,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 0.6,
                  height: 1.15,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _NavBar extends StatefulWidget {
  const _NavBar({
    required this.labels,
    required this.active,
    required this.progress,
    required this.onNavigate,
    required this.onRegister,
  });

  final Map<String, String> labels;
  final ValueListenable<String> active;
  final ValueListenable<double> progress;
  final void Function(String section) onNavigate;
  final VoidCallback onRegister;

  @override
  State<_NavBar> createState() => _NavBarState();
}

class _NavBarState extends State<_NavBar> {
  bool _open = false;

  void _select(String section) {
    final delay = _dur(context, 280);
    setState(() => _open = false);
    // Se espera a que el panel termine de cerrarse para que el scroll
    // calcule su destino con el layout final.
    Future<void>.delayed(delay, () {
      if (mounted) widget.onNavigate(section);
    });
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return Container(
      decoration: BoxDecoration(
        color: UnixColors.card,
        border: Border(bottom: BorderSide(color: UnixColors.border)),
      ),
      child: SafeArea(
        bottom: false,
        child: LayoutBuilder(
          builder: (context, constraints) {
            UnixTheme.watch(context);
            final w = constraints.maxWidth;
            final s = _Screen(w);
            final inline = w >= 840;
            final showPanel = _open && !inline;

            return Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Padding(
                  padding: EdgeInsets.symmetric(
                    horizontal: s.small
                        ? 12
                        : s.phone
                        ? 16
                        : 32,
                    vertical: 8,
                  ),
                  child: Row(
                    children: [
                      const Expanded(
                        child: Align(
                          alignment: Alignment.centerLeft,
                          child: _Brand(),
                        ),
                      ),
                      if (inline) ...[
                        ValueListenableBuilder<String>(
                          valueListenable: widget.active,
                          builder: (context, current, _) {
                            return Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                for (final entry in widget.labels.entries)
                                  _NavLink(
                                    label: entry.value,
                                    selected: current == entry.key,
                                    onTap: () => widget.onNavigate(entry.key),
                                  ),
                              ],
                            );
                          },
                        ),
                        const SizedBox(width: 16),
                      ],
                      if (!s.phone) ...[
                        UnixThemeToggle(compact: w < 1100),
                        const SizedBox(width: 10),
                      ],
                      _Cta(
                        label: w >= 1100
                            ? 'Registrarse a la comunidad'
                            : 'Registrarse',
                        compact: s.phone,
                        onPressed: widget.onRegister,
                      ),
                      if (!inline) ...[
                        const SizedBox(width: 4),
                        IconButton(
                          tooltip: _open ? 'Cerrar menú' : 'Abrir menú',
                          onPressed: () => setState(() => _open = !_open),
                          icon: AnimatedSwitcher(
                            duration: _dur(context, 200),
                            transitionBuilder: (child, animation) {
                              return RotationTransition(
                                turns: Tween<double>(
                                  begin: 0.75,
                                  end: 1.0,
                                ).animate(animation),
                                child: FadeTransition(
                                  opacity: animation,
                                  child: child,
                                ),
                              );
                            },
                            child: Icon(
                              _open ? Icons.close_rounded : Icons.menu_rounded,
                              key: ValueKey<bool>(_open),
                              color: UnixColors.text,
                            ),
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
                // Indicador de progreso de lectura.
                SizedBox(
                  height: 2,
                  child: ValueListenableBuilder<double>(
                    valueListenable: widget.progress,
                    builder: (context, value, _) {
                      return Align(
                        alignment: Alignment.centerLeft,
                        child: FractionallySizedBox(
                          widthFactor: value,
                          child: ColoredBox(color: UnixColors.orange),
                        ),
                      );
                    },
                  ),
                ),
                AnimatedSize(
                  duration: _dur(context, 260),
                  curve: Curves.easeOutCubic,
                  alignment: Alignment.topCenter,
                  child: showPanel
                      ? _panel(context, s)
                      : const SizedBox(width: double.infinity),
                ),
              ],
            );
          },
        ),
      ),
    );
  }

  Widget _panel(BuildContext context, _Screen s) {
    final padding = s.small
        ? 12.0
        : s.phone
        ? 16.0
        : 32.0;

    return Material(
      color: UnixColors.card,
      child: ValueListenableBuilder<String>(
        valueListenable: widget.active,
        builder: (context, current, _) {
          var index = 0;
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (final entry in widget.labels.entries)
                _panelRow(
                  number: '0${++index}',
                  label: entry.value,
                  selected: current == entry.key,
                  padding: padding,
                  onTap: () => _select(entry.key),
                ),
              if (s.phone)
                Container(
                  height: 60,
                  padding: EdgeInsets.symmetric(horizontal: padding + 4),
                  decoration: BoxDecoration(
                    border: Border(top: BorderSide(color: UnixColors.border)),
                  ),
                  child: Row(
                    children: [
                      Expanded(
                        child: Text(
                          'Apariencia',
                          style: TextStyle(
                            color: UnixColors.muted,
                            fontSize: 15,
                          ),
                        ),
                      ),
                      UnixThemeToggle(compact: true),
                    ],
                  ),
                ),
            ],
          );
        },
      ),
    );
  }

  Widget _panelRow({
    required String number,
    required String label,
    required bool selected,
    required double padding,
    required VoidCallback onTap,
  }) {
    return InkWell(
      onTap: onTap,
      child: Container(
        height: 58,
        padding: EdgeInsets.symmetric(horizontal: padding + 4),
        decoration: BoxDecoration(
          border: Border(top: BorderSide(color: UnixColors.border)),
        ),
        child: Row(
          children: [
            SizedBox(
              width: 40,
              child: Text(
                number,
                style: _mono.copyWith(
                  color: UnixColors.muted,
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
            Expanded(
              child: Text(
                label,
                style: TextStyle(
                  color: UnixColors.text,
                  fontSize: 18,
                  fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
                ),
              ),
            ),
            if (selected)
              Container(width: 8, height: 8, color: UnixColors.orange)
            else
              Icon(
                Icons.chevron_right_rounded,
                color: UnixColors.muted,
                size: 22,
              ),
          ],
        ),
      ),
    );
  }
}

// ═══════════════════════════════════ Hero ═══════════════════════════════════

class _Hero extends StatelessWidget {
  const _Hero({
    required this.anchor,
    required this.onRegister,
    required this.onMore,
  });

  final GlobalKey anchor;
  final VoidCallback onRegister;
  final VoidCallback onMore;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return Container(
      key: anchor,
      width: double.infinity,
      color: _deep,
      child: Stack(
        children: [
          const Positioned.fill(
            child: RepaintBoundary(
              child: CustomPaint(painter: _DotGridPainter()),
            ),
          ),
          LayoutBuilder(
            builder: (context, constraints) {
              UnixTheme.watch(context);
              final s = _Screen(constraints.maxWidth);
              if (s.desktop) return _desktop(s);
              if (s.tablet) return _tablet(s);
              return _phone(s);
            },
          ),
          const Positioned(left: 0, right: 0, bottom: 0, child: _Tape()),
        ],
      ),
    );
  }

  // ── Escritorio / laptop / monitor grande ────────────────────────────────
  Widget _desktop(_Screen s) {
    final w = s.width;
    final photoW = w * (s.wide ? 0.5 : 0.52);
    const cut = 64.0;
    final margin = (w - s.maxWidth) / 2;
    final leftInset = (margin > 0 ? margin : 0) + s.pad;
    final copyWidth = (w - photoW - leftInset + 48)
        .clamp(340.0, 760.0)
        .toDouble();
    final titleSize = (w * 0.05).clamp(52.0, 88.0).toDouble();
    final minHeight = s.wide ? 720.0 : 640.0;

    return Stack(
      children: [
        Positioned(
          right: 0,
          top: 0,
          bottom: 0,
          width: photoW,
          child: _slantPhoto(cut),
        ),
        if (w >= 1200)
          Positioned(
            left: leftInset - 48,
            top: 0,
            bottom: 0,
            width: 32,
            child: const _Gutter(),
          ),
        SizedBox(
          width: double.infinity,
          child: ConstrainedBox(
            constraints: BoxConstraints(minHeight: minHeight),
            child: Padding(
              padding: EdgeInsets.only(left: leftInset, top: 72, bottom: 88),
              child: Align(
                alignment: Alignment.centerLeft,
                child: SizedBox(
                  width: copyWidth,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const _Reveal(child: _Eyebrow()),
                      const SizedBox(height: 22),
                      _Reveal(
                        delay: const Duration(milliseconds: 100),
                        child: _HeroTitle(size: titleSize, twoLine: false),
                      ),
                      const SizedBox(height: 26),
                      const _Reveal(
                        delay: Duration(milliseconds: 250),
                        child: _Typewriter(
                          text: 'unix --join itc',
                          startDelay: Duration(milliseconds: 700),
                        ),
                      ),
                      const SizedBox(height: 24),
                      _Reveal(
                        delay: const Duration(milliseconds: 350),
                        child: ConstrainedBox(
                          constraints: const BoxConstraints(maxWidth: 520),
                          child: _HeroLead(size: s.wide ? 18 : 16),
                        ),
                      ),
                      const SizedBox(height: 32),
                      _Reveal(
                        delay: const Duration(milliseconds: 450),
                        child: _HeroActions(
                          expand: false,
                          onRegister: onRegister,
                          onMore: onMore,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _slantPhoto(double cut) {
    return Stack(
      clipBehavior: Clip.none,
      children: [
        Positioned.fill(
          child: ClipPath(
            clipper: _SlantClipper(cut),
            child: Stack(
              fit: StackFit.expand,
              children: [
                const _ItcPhoto(cacheWidth: 1600, alignment: Alignment(0.2, 0)),
                DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.centerLeft,
                      end: Alignment.centerRight,
                      colors: [
                        _deep.withValues(alpha: 0.92),
                        _deep.withValues(alpha: 0),
                      ],
                      stops: const [0, 0.6],
                    ),
                  ),
                ),
                DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      colors: [
                        Colors.transparent,
                        _deep.withValues(alpha: 0.85),
                      ],
                      stops: const [0.55, 1],
                    ),
                  ),
                ),
                const Positioned(top: 24, right: 24, child: _TagChip()),
                Positioned(
                  left: cut + 28,
                  right: 28,
                  bottom: 36,
                  child: const _PhotoCaption(size: 20),
                ),
              ],
            ),
          ),
        ),
        Positioned(
          left: -30,
          top: 0,
          bottom: 0,
          width: cut + 60,
          child: _SlantLines(cut: cut),
        ),
      ],
    );
  }

  // ── Tablet ──────────────────────────────────────────────────────────────
  Widget _tablet(_Screen s) {
    final titleSize = s.width * 0.072;

    return Padding(
      padding: EdgeInsets.fromLTRB(s.pad, 52, s.pad, 68),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const _Reveal(child: _Eyebrow()),
          const SizedBox(height: 18),
          _Reveal(
            delay: const Duration(milliseconds: 100),
            child: _HeroTitle(size: titleSize, twoLine: true),
          ),
          const SizedBox(height: 36),
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              Expanded(
                flex: 5,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const _Reveal(
                      delay: Duration(milliseconds: 250),
                      child: _Typewriter(
                        text: 'unix --join itc',
                        startDelay: Duration(milliseconds: 700),
                      ),
                    ),
                    const SizedBox(height: 20),
                    _Reveal(
                      delay: const Duration(milliseconds: 350),
                      child: const _HeroLead(size: 16),
                    ),
                    const SizedBox(height: 26),
                    _Reveal(
                      delay: const Duration(milliseconds: 450),
                      child: _HeroActions(
                        expand: true,
                        onRegister: onRegister,
                        onMore: onMore,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 32),
              const Expanded(
                flex: 5,
                child: _FramedPhoto(aspect: 0.82, cacheWidth: 1200),
              ),
            ],
          ),
        ],
      ),
    );
  }

  // ── Teléfono ────────────────────────────────────────────────────────────
  Widget _phone(_Screen s) {
    final titleSize = s.small
        ? 32.0
        : (s.width * 0.1).clamp(34.0, 52.0).toDouble();
    final aspect = s.width < 480 ? 0.95 : 1.2;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ClipPath(
          clipper: const ShapeBorderClipper(
            shape: BeveledRectangleBorder(
              borderRadius: BorderRadius.only(bottomRight: Radius.circular(40)),
            ),
          ),
          child: AspectRatio(
            aspectRatio: aspect,
            child: Stack(
              fit: StackFit.expand,
              children: [
                const _ItcPhoto(cacheWidth: 1080),
                DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      colors: [
                        Colors.transparent,
                        _deep.withValues(alpha: 0.96),
                      ],
                      stops: const [0.2, 0.95],
                    ),
                  ),
                ),
                Positioned(top: 14, left: s.pad, child: const _TagChip()),
                Positioned(
                  left: s.pad,
                  right: s.pad,
                  bottom: 26,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const _Reveal(child: _Eyebrow(fontSize: 10)),
                      const SizedBox(height: 14),
                      _Reveal(
                        delay: const Duration(milliseconds: 100),
                        child: _HeroTitle(size: titleSize, twoLine: false),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
        Padding(
          padding: EdgeInsets.fromLTRB(s.pad, 26, s.pad, 60),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Align(
                alignment: Alignment.centerLeft,
                child: _Reveal(
                  delay: Duration(milliseconds: 250),
                  child: _Typewriter(
                    text: 'unix --join itc',
                    startDelay: Duration(milliseconds: 700),
                  ),
                ),
              ),
              const SizedBox(height: 18),
              _Reveal(
                delay: const Duration(milliseconds: 350),
                child: const _HeroLead(size: 15.5),
              ),
              const SizedBox(height: 24),
              _Reveal(
                delay: const Duration(milliseconds: 450),
                child: _HeroActions(
                  expand: true,
                  onRegister: onRegister,
                  onMore: onMore,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _Eyebrow extends StatelessWidget {
  const _Eyebrow({this.fontSize = 11});

  final double fontSize;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(width: 28, height: 2, color: UnixColors.orange),
        const SizedBox(width: 10),
        Flexible(
          child: Text(
            'APRENDE · PARTICIPA · CONECTA',
            style: _mono.copyWith(
              color: _sky,
              fontSize: fontSize,
              letterSpacing: 1.6,
              fontWeight: FontWeight.w700,
            ),
          ),
        ),
      ],
    );
  }
}

class _HeroTitle extends StatelessWidget {
  const _HeroTitle({required this.size, required this.twoLine});

  final double size;
  final bool twoLine;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return Text.rich(
      TextSpan(
        children: [
          const TextSpan(
            text: 'Bienvenido a\n',
            style: TextStyle(
              fontWeight: FontWeight.w400,
              color: Color(0xCCFFFFFF),
            ),
          ),
          TextSpan(
            text: twoLine ? 'Comunidad ' : 'Comunidad\n',
            style: const TextStyle(color: Colors.white),
          ),
          TextSpan(
            text: 'UNIX ITC',
            style: TextStyle(color: UnixColors.orange),
          ),
        ],
      ),
      style: TextStyle(
        fontSize: size,
        fontWeight: FontWeight.w800,
        height: 1.06,
        letterSpacing: -size * 0.02,
      ),
    );
  }
}

class _HeroLead extends StatelessWidget {
  const _HeroLead({required this.size});

  final double size;

  @override
  Widget build(BuildContext context) {
    return Text(
      'Un espacio para estudiantes, instructores y '
      'entusiastas de la tecnología. Participa en eventos, '
      'desarrolla tus habilidades y forma parte de una '
      'comunidad activa.',
      style: TextStyle(color: _softText, fontSize: size, height: 1.65),
    );
  }
}

class _HeroActions extends StatelessWidget {
  const _HeroActions({
    required this.expand,
    required this.onRegister,
    required this.onMore,
  });

  final bool expand;
  final VoidCallback onRegister;
  final VoidCallback onMore;

  @override
  Widget build(BuildContext context) {
    final primary = _Cta(
      label: 'Registrarse a la comunidad',
      expand: expand,
      onPressed: onRegister,
    );
    final secondary = _Cta(
      label: 'Conoce más',
      outlined: true,
      onDark: true,
      expand: expand,
      onPressed: onMore,
    );

    if (expand) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [primary, const SizedBox(height: 10), secondary],
      );
    }
    return Wrap(spacing: 12, runSpacing: 12, children: [primary, secondary]);
  }
}

/// Foto con marco naranja desplazado y esquina biselada (tablet).
class _FramedPhoto extends StatelessWidget {
  const _FramedPhoto({required this.aspect, required this.cacheWidth});

  final double aspect;
  final int cacheWidth;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    const offset = 14.0;

    return _Reveal(
      delay: const Duration(milliseconds: 200),
      from: const Offset(0.05, 0),
      child: Padding(
        padding: const EdgeInsets.only(right: offset, bottom: offset),
        child: Stack(
          clipBehavior: Clip.none,
          children: [
            Positioned(
              left: offset,
              top: offset,
              right: -offset,
              bottom: -offset,
              child: DecoratedBox(
                decoration: BoxDecoration(
                  border: Border.all(color: UnixColors.orange, width: 1.5),
                ),
              ),
            ),
            AspectRatio(
              aspectRatio: aspect,
              child: ClipPath(
                clipper: const ShapeBorderClipper(
                  shape: BeveledRectangleBorder(
                    borderRadius: BorderRadius.only(
                      topRight: Radius.circular(36),
                    ),
                  ),
                ),
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    _ItcPhoto(cacheWidth: cacheWidth),
                    DecoratedBox(
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          begin: Alignment.topCenter,
                          end: Alignment.bottomCenter,
                          colors: [
                            Colors.transparent,
                            _deep.withValues(alpha: 0.9),
                          ],
                          stops: const [0.5, 1],
                        ),
                      ),
                    ),
                    const Positioned(top: 14, left: 14, child: _TagChip()),
                    const Positioned(
                      left: 16,
                      right: 16,
                      bottom: 16,
                      child: _PhotoCaption(size: 16),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Foto local del ITC con entrada suave (fade + zoom corto).
class _ItcPhoto extends StatelessWidget {
  const _ItcPhoto({
    required this.cacheWidth,
    this.alignment = Alignment.center,
  });

  final int cacheWidth;
  final Alignment alignment;

  @override
  Widget build(BuildContext context) {
    final reduce = MediaQuery.disableAnimationsOf(context);

    return TweenAnimationBuilder<double>(
      tween: Tween(begin: reduce ? 1.0 : 1.08, end: 1.0),
      duration: reduce ? Duration.zero : const Duration(milliseconds: 1400),
      curve: Curves.easeOutCubic,
      builder: (context, scale, child) {
        return Transform.scale(scale: scale, child: child);
      },
      child: Image.asset(
        _itcAsset,
        fit: BoxFit.cover,
        alignment: alignment,
        cacheWidth: cacheWidth,
        filterQuality: FilterQuality.medium,
        frameBuilder: (context, child, frame, sync) {
          if (sync) return child;
          return AnimatedOpacity(
            opacity: frame == null ? 0 : 1,
            duration: _dur(context, 400),
            child: child,
          );
        },
        errorBuilder: (context, error, stackTrace) {
          return const ColoredBox(
            color: _mid,
            child: Center(
              child: Icon(
                Icons.account_balance_rounded,
                size: 72,
                color: Colors.white24,
              ),
            ),
          );
        },
      ),
    );
  }
}

class _TagChip extends StatelessWidget {
  const _TagChip();

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      color: _deep.withValues(alpha: 0.85),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          _Dot(UnixColors.orange),
          const _Dot(_sky),
          const _Dot(Colors.white24),
          const SizedBox(width: 6),
          Text(
            'ITC · CANCÚN',
            style: _mono.copyWith(
              color: _softText,
              fontSize: 10,
              letterSpacing: 1.4,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}

class _Dot extends StatelessWidget {
  const _Dot(this.color);

  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 7,
      height: 7,
      margin: const EdgeInsets.only(right: 4),
      decoration: BoxDecoration(color: color, shape: BoxShape.circle),
    );
  }
}

class _PhotoCaption extends StatelessWidget {
  const _PhotoCaption({required this.size});

  final double size;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          'Construyendo',
          style: _mono.copyWith(color: _sky, fontSize: 12, letterSpacing: 1),
        ),
        const SizedBox(height: 4),
        Text(
          'Una comunidad de conocimiento',
          style: TextStyle(
            color: Colors.white,
            fontSize: size,
            fontWeight: FontWeight.w800,
            height: 1.2,
          ),
        ),
      ],
    );
  }
}

/// Franja de marca al pie del hero.
class _Tape extends StatelessWidget {
  const _Tape();

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return SizedBox(
      height: 5,
      child: Row(
        children: [
          Expanded(flex: 3, child: ColoredBox(color: UnixColors.orange)),
          const Expanded(flex: 1, child: ColoredBox(color: _sky)),
          const Expanded(flex: 8, child: ColoredBox(color: Color(0x1FFFFFFF))),
        ],
      ),
    );
  }
}

/// Numeración de líneas estilo editor de código (solo pantallas amplias).
final String _gutterText = List<String>.generate(
  80,
  (i) => (i + 1).toString().padLeft(2, '0'),
).join('\n');

class _Gutter extends StatelessWidget {
  const _Gutter();

  @override
  Widget build(BuildContext context) {
    return ExcludeSemantics(
      child: RepaintBoundary(
        child: ClipRect(
          child: OverflowBox(
            alignment: Alignment.topRight,
            minHeight: 0,
            maxHeight: double.infinity,
            child: Text(
              _gutterText,
              textAlign: TextAlign.right,
              style: _mono.copyWith(
                color: const Color(0x29FFFFFF),
                fontSize: 11,
                height: 1.9,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Recorta la foto con el borde izquierdo en diagonal.
class _SlantClipper extends CustomClipper<Path> {
  const _SlantClipper(this.cut);

  final double cut;

  @override
  Path getClip(Size size) {
    return Path()
      ..moveTo(cut, 0)
      ..lineTo(size.width, 0)
      ..lineTo(size.width, size.height)
      ..lineTo(0, size.height)
      ..close();
  }

  @override
  bool shouldReclip(covariant _SlantClipper oldClipper) {
    return oldClipper.cut != cut;
  }
}

/// Líneas naranja y azul que acompañan el corte diagonal; se "dibujan"
/// una sola vez al cargar.
class _SlantLines extends StatelessWidget {
  const _SlantLines({required this.cut});

  final double cut;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    final reduce = MediaQuery.disableAnimationsOf(context);

    return ExcludeSemantics(
      child: TweenAnimationBuilder<double>(
        tween: Tween(begin: reduce ? 1.0 : 0.0, end: 1.0),
        duration: reduce ? Duration.zero : const Duration(milliseconds: 1200),
        curve: Curves.easeOutCubic,
        builder: (context, progress, _) {
          return CustomPaint(
            painter: _SlantLinePainter(
              cut: cut,
              progress: progress,
              orange: UnixColors.orange,
            ),
          );
        },
      ),
    );
  }
}

class _SlantLinePainter extends CustomPainter {
  const _SlantLinePainter({
    required this.cut,
    required this.progress,
    required this.orange,
  });

  final double cut;
  final double progress;
  final Color orange;

  @override
  void paint(Canvas canvas, Size size) {
    // La caja arranca 30 px a la izquierda del borde de la foto.
    void line(double offset, double length, Paint paint) {
      final top = Offset(cut + 30 - offset, 0);
      final bottom = Offset(30 - offset, size.height);
      final end = Offset.lerp(top, bottom, length * progress)!;
      canvas.drawLine(top, end, paint);
    }

    line(
      14,
      1,
      Paint()
        ..color = orange
        ..strokeWidth = 2.5,
    );
    line(
      26,
      0.6,
      Paint()
        ..color = _sky
        ..strokeWidth = 1.5,
    );
  }

  @override
  bool shouldRepaint(covariant _SlantLinePainter oldDelegate) {
    return oldDelegate.progress != progress ||
        oldDelegate.cut != cut ||
        oldDelegate.orange != orange;
  }
}

// ═══════════════════ Encabezado de sección (compartido) ═══════════════════

class _SectionHead extends StatelessWidget {
  const _SectionHead({
    required this.eyebrow,
    required this.title,
    this.onDark = false,
  });

  final String eyebrow;
  final String title;
  final bool onDark;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    final s = _Screen(MediaQuery.sizeOf(context).width);

    return _Reveal.builder(
      builder: (context, visible) {
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                AnimatedContainer(
                  duration: _dur(context, 700),
                  curve: Curves.easeOutCubic,
                  width: visible ? 28 : 6,
                  height: 2,
                  color: UnixColors.orange,
                ),
                const SizedBox(width: 10),
                Text(
                  eyebrow,
                  style: _mono.copyWith(
                    color: onDark ? _sky : UnixColors.muted,
                    fontSize: 12,
                    letterSpacing: 1.6,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Text(
              title,
              style: TextStyle(
                color: onDark ? Colors.white : UnixColors.text,
                fontSize: s.h2,
                fontWeight: FontWeight.w800,
                height: 1.12,
                letterSpacing: -0.6,
              ),
            ),
          ],
        );
      },
    );
  }
}

// ═══════════════════════════════ Beneficios ═══════════════════════════════

class _BenefitData {
  const _BenefitData(this.icon, this.title, this.text);

  final IconData icon;
  final String title;
  final String text;
}

const List<_BenefitData> _benefitData = [
  _BenefitData(
    Icons.event_outlined,
    'Eventos',
    'Talleres, conferencias y más.',
  ),
  _BenefitData(
    Icons.groups_outlined,
    'Comunidad',
    'Conecta con otros miembros.',
  ),
  _BenefitData(
    Icons.trending_up_rounded,
    'Desarrollo',
    'Fortalece tus habilidades en tecnología.',
  ),
];

class _Benefits extends StatelessWidget {
  const _Benefits({required this.anchor});

  final GlobalKey anchor;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return Container(
      key: anchor,
      width: double.infinity,
      color: UnixColors.background,
      child: LayoutBuilder(
        builder: (context, constraints) {
          UnixTheme.watch(context);
          final s = _Screen(constraints.maxWidth);

          final rows = Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (var i = 0; i < _benefitData.length; i++)
                _BenefitRow(
                  index: i,
                  data: _benefitData[i],
                  s: s,
                  last: i == _benefitData.length - 1,
                ),
            ],
          );

          final head = Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const _SectionHead(
                eyebrow: 'QUÉ ENCONTRARÁS',
                title: 'Lo que pasa dentro de UNIX ITC',
              ),
              if (s.desktop) ...[
                const SizedBox(height: 20),
                _Reveal(
                  delay: const Duration(milliseconds: 100),
                  child: Text(
                    'Eventos, comunidad y desarrollo de habilidades '
                    'en un solo lugar.',
                    style: TextStyle(
                      color: UnixColors.muted,
                      fontSize: 17,
                      height: 1.6,
                    ),
                  ),
                ),
                const SizedBox(height: 40),
                ExcludeSemantics(
                  child: Text(
                    '{ }',
                    style: _mono.copyWith(
                      color: UnixColors.border,
                      fontSize: 120,
                      fontWeight: FontWeight.w300,
                      height: 1,
                    ),
                  ),
                ),
              ],
            ],
          );

          return _constrain(
            s,
            top: s.sectionV,
            bottom: s.sectionV,
            child: s.desktop
                ? Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        flex: 4,
                        child: Padding(
                          padding: const EdgeInsets.only(right: 48),
                          child: head,
                        ),
                      ),
                      Expanded(flex: 7, child: rows),
                    ],
                  )
                : Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      head,
                      SizedBox(height: s.phone ? 28 : 36),
                      rows,
                    ],
                  ),
          );
        },
      ),
    );
  }
}

class _BenefitRow extends StatelessWidget {
  const _BenefitRow({
    required this.index,
    required this.data,
    required this.s,
    required this.last,
  });

  final int index;
  final _BenefitData data;
  final _Screen s;
  final bool last;

  @override
  Widget build(BuildContext context) {
    final big = !s.phone;

    return _Reveal(
      delay: Duration(milliseconds: index * 100),
      child: _Hoverable(
        builder: (context, hover) {
          return AnimatedContainer(
            duration: _dur(context, 220),
            curve: Curves.easeOut,
            padding: EdgeInsets.fromLTRB(
              big ? 20 : 10,
              big ? 30 : 22,
              big ? 20 : 6,
              big ? 30 : 22,
            ),
            decoration: BoxDecoration(
              color: hover
                  ? UnixColors.selected.withValues(alpha: 0.6)
                  : Colors.transparent,
              border: Border(
                top: BorderSide(color: UnixColors.border),
                bottom: last
                    ? BorderSide(color: UnixColors.border)
                    : BorderSide.none,
                left: BorderSide(
                  color: hover ? UnixColors.orange : Colors.transparent,
                  width: 3,
                ),
              ),
            ),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.center,
              children: [
                SizedBox(
                  width: big ? 52 : 34,
                  child: Text(
                    '0${index + 1}',
                    style: _mono.copyWith(
                      color: hover ? UnixColors.text : UnixColors.muted,
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                AnimatedSlide(
                  offset: hover ? const Offset(0, -0.12) : Offset.zero,
                  duration: _dur(context, 220),
                  curve: Curves.easeOutCubic,
                  child: Icon(
                    data.icon,
                    size: big ? 32 : 28,
                    color: UnixColors.text,
                  ),
                ),
                SizedBox(width: big ? 24 : 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        data.title,
                        style: TextStyle(
                          color: UnixColors.text,
                          fontSize: big ? 24 : 20,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        data.text,
                        style: TextStyle(
                          color: UnixColors.muted,
                          fontSize: 15,
                          height: 1.5,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 8),
                AnimatedSlide(
                  offset: hover ? const Offset(0.3, 0) : Offset.zero,
                  duration: _dur(context, 220),
                  curve: Curves.easeOutCubic,
                  child: Icon(
                    Icons.arrow_forward_rounded,
                    size: 22,
                    color: hover ? UnixColors.orange : UnixColors.muted,
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}

// ═══════════════════════════════ Acerca de ═══════════════════════════════

class _About extends StatelessWidget {
  const _About({required this.anchor, required this.onRegister});

  final GlobalKey anchor;
  final VoidCallback onRegister;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return LayoutBuilder(
      builder: (context, constraints) {
        UnixTheme.watch(context);
        final s = _Screen(constraints.maxWidth);
        final twoCols = s.width >= 720;
        final slant = (s.width * 0.04).clamp(20.0, 56.0).toDouble();

        final text = Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const _SectionHead(
              eyebrow: 'ACERCA DE',
              title: '¿Qué es Comunidad UNIX ITC?',
              onDark: true,
            ),
            const SizedBox(height: 20),
            _Reveal(
              delay: const Duration(milliseconds: 100),
              child: Text(
                'Una comunidad creada para impulsar el aprendizaje, '
                'la colaboración y la participación en actividades '
                'tecnológicas dentro del ITC.',
                style: TextStyle(
                  color: _softText,
                  fontSize: s.phone ? 16 : 17,
                  height: 1.7,
                ),
              ),
            ),
            const SizedBox(height: 24),
            const _Reveal(
              delay: Duration(milliseconds: 180),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  _Pillar(Icons.menu_book_rounded, 'Aprendizaje'),
                  SizedBox(height: 12),
                  _Pillar(Icons.hub_rounded, 'Colaboración'),
                  SizedBox(height: 12),
                  _Pillar(Icons.code_rounded, 'Actividades tecnológicas'),
                ],
              ),
            ),
            const SizedBox(height: 32),
            _Reveal(
              delay: const Duration(milliseconds: 260),
              child: _Cta(
                label: 'Únete a la comunidad',
                outlined: true,
                onDark: true,
                expand: s.phone,
                onPressed: onRegister,
              ),
            ),
          ],
        );

        final panel = _CodePanel(small: s.phone);

        return ClipPath(
          clipper: _TopSlantClipper(slant),
          child: Container(
            key: anchor,
            width: double.infinity,
            color: _mid,
            child: _constrain(
              s,
              top: slant + s.sectionV * 0.75,
              bottom: s.sectionV,
              child: twoCols
                  ? Row(
                      crossAxisAlignment: CrossAxisAlignment.center,
                      children: [
                        Expanded(flex: 5, child: panel),
                        SizedBox(width: s.desktop ? 72 : 40),
                        Expanded(flex: 5, child: text),
                      ],
                    )
                  : Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [text, const SizedBox(height: 44), panel],
                    ),
            ),
          ),
        );
      },
    );
  }
}

/// Borde superior en diagonal (sube hacia la derecha).
class _TopSlantClipper extends CustomClipper<Path> {
  const _TopSlantClipper(this.slant);

  final double slant;

  @override
  Path getClip(Size size) {
    return Path()
      ..moveTo(0, slant)
      ..lineTo(size.width, 0)
      ..lineTo(size.width, size.height)
      ..lineTo(0, size.height)
      ..close();
  }

  @override
  bool shouldReclip(covariant _TopSlantClipper oldClipper) {
    return oldClipper.slant != slant;
  }
}

class _Pillar extends StatelessWidget {
  const _Pillar(this.icon, this.label);

  final IconData icon;
  final String label;

  @override
  Widget build(BuildContext context) {
    return _Hoverable(
      builder: (context, hover) {
        return Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            AnimatedContainer(
              duration: _dur(context, 200),
              curve: Curves.easeOut,
              width: 40,
              height: 40,
              decoration: BoxDecoration(
                color: hover ? _sky : Colors.transparent,
                border: Border.all(color: _sky, width: 1.5),
              ),
              child: Icon(icon, size: 20, color: hover ? _deep : _sky),
            ),
            const SizedBox(width: 14),
            Flexible(
              child: Text(
                label,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 16,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
          ],
        );
      },
    );
  }
}

class _CodePanel extends StatelessWidget {
  const _CodePanel({required this.small});

  final bool small;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    final size = small ? 12.0 : 13.5;
    TextStyle s(Color color) =>
        _mono.copyWith(color: color, fontSize: size, height: 1.75);

    const base = _softText;
    const keyword = _sky;
    final string = UnixColors.orange;
    const dim = Color(0x80FFFFFF);

    return _Reveal(
      from: const Offset(-0.05, 0),
      child: ExcludeSemantics(
        child: Padding(
          padding: const EdgeInsets.only(right: 12, bottom: 12),
          child: Stack(
            clipBehavior: Clip.none,
            children: [
              Positioned(
                left: 12,
                top: 12,
                right: -12,
                bottom: -12,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    border: Border.all(color: _sky.withValues(alpha: 0.4)),
                  ),
                ),
              ),
              Container(
                decoration: const BoxDecoration(
                  color: _deep,
                  border: Border(left: BorderSide(color: _sky, width: 4)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 12,
                      ),
                      decoration: const BoxDecoration(
                        border: Border(
                          bottom: BorderSide(color: Color(0x1FFFFFFF)),
                        ),
                      ),
                      child: Row(
                        children: [
                          _Dot(UnixColors.orange),
                          const _Dot(_sky),
                          const _Dot(Colors.white24),
                          const SizedBox(width: 8),
                          Flexible(
                            child: Text(
                              'comunidad_unix_itc.dart',
                              overflow: TextOverflow.ellipsis,
                              style: _mono.copyWith(color: dim, fontSize: 11),
                            ),
                          ),
                        ],
                      ),
                    ),
                    Padding(
                      padding: EdgeInsets.all(small ? 16 : 24),
                      child: Text.rich(
                        TextSpan(
                          children: [
                            TextSpan(text: 'class ', style: s(keyword)),
                            TextSpan(text: 'Comunidad {\n', style: s(base)),
                            TextSpan(text: '  final ', style: s(keyword)),
                            TextSpan(text: 'sede = ', style: s(base)),
                            TextSpan(text: "'ITC Cancún'", style: s(string)),
                            TextSpan(text: ';\n', style: s(base)),
                            TextSpan(text: '  final ', style: s(keyword)),
                            TextSpan(text: 'perfiles = [\n', style: s(base)),
                            TextSpan(
                              text: "    'Estudiantes',\n",
                              style: s(string),
                            ),
                            TextSpan(
                              text: "    'Instructores',\n",
                              style: s(string),
                            ),
                            TextSpan(
                              text: "    'Externos',\n",
                              style: s(string),
                            ),
                            TextSpan(text: '  ];\n\n', style: s(base)),
                            TextSpan(
                              text: '  // aprende · conecta\n',
                              style: s(dim),
                            ),
                            TextSpan(text: '  void ', style: s(keyword)),
                            TextSpan(
                              text: 'unirse() => registro();\n',
                              style: s(base),
                            ),
                            TextSpan(text: '}', style: s(base)),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// ═══════════════════════════ Público objetivo ═══════════════════════════

class _Profile {
  const _Profile(this.icon, this.title, this.text, this.accent, this.onAccent);

  final IconData icon;
  final String title;
  final String text;
  final Color accent;
  final Color onAccent;
}

class _Audience extends StatelessWidget {
  const _Audience({required this.anchor});

  final GlobalKey anchor;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return Container(
      key: anchor,
      width: double.infinity,
      color: UnixColors.background,
      child: LayoutBuilder(
        builder: (context, constraints) {
          UnixTheme.watch(context);
          final s = _Screen(constraints.maxWidth);
          final columns = s.width >= 720;
          final stagger = s.desktop ? 40.0 : 24.0;

          final profiles = [
            _Profile(
              Icons.school_rounded,
              'Estudiantes',
              'Participa en eventos, aprende y desarrolla nuevas habilidades.',
              UnixColors.orange,
              UnixColors.onOrange,
            ),
            const _Profile(
              Icons.person_rounded,
              'Instructores',
              'Comparte conocimientos y crea actividades para la comunidad.',
              _sky,
              _deep,
            ),
            _Profile(
              Icons.groups_rounded,
              'Externos',
              'Conecta con personas interesadas en la tecnología.',
              UnixColors.text,
              UnixColors.background,
            ),
          ];

          return _constrain(
            s,
            top: s.sectionV,
            bottom: columns ? s.sectionV * 0.5 : s.sectionV,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const _SectionHead(
                  eyebrow: 'PERFILES',
                  title: '¿A quién está dirigida?',
                ),
                SizedBox(height: s.phone ? 32 : 44),
                if (columns)
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      for (var i = 0; i < profiles.length; i++)
                        Expanded(
                          child: Padding(
                            padding: EdgeInsets.only(
                              top: i * stagger,
                              right: i < profiles.length - 1 ? 32 : 0,
                            ),
                            child: _ProfileColumn(
                              index: i,
                              profile: profiles[i],
                            ),
                          ),
                        ),
                    ],
                  )
                else
                  Column(
                    children: [
                      for (var i = 0; i < profiles.length; i++)
                        Padding(
                          padding: EdgeInsets.only(
                            bottom: i < profiles.length - 1 ? 28 : 0,
                          ),
                          child: _ProfileRow(index: i, profile: profiles[i]),
                        ),
                    ],
                  ),
              ],
            ),
          );
        },
      ),
    );
  }
}

class _ProfileColumn extends StatelessWidget {
  const _ProfileColumn({required this.index, required this.profile});

  final int index;
  final _Profile profile;

  @override
  Widget build(BuildContext context) {
    return _Reveal(
      delay: Duration(milliseconds: index * 120),
      child: _Hoverable(
        builder: (context, hover) {
          return AnimatedSlide(
            offset: hover ? const Offset(0, -0.02) : Offset.zero,
            duration: _dur(context, 220),
            curve: Curves.easeOutCubic,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(height: 4, color: profile.accent),
                const SizedBox(height: 22),
                Row(
                  children: [
                    AnimatedContainer(
                      duration: _dur(context, 220),
                      curve: Curves.easeOut,
                      width: 56,
                      height: 56,
                      decoration: BoxDecoration(
                        color: hover ? profile.accent : Colors.transparent,
                        border: Border.all(color: profile.accent, width: 1.5),
                      ),
                      child: Icon(
                        profile.icon,
                        size: 28,
                        color: hover ? profile.onAccent : UnixColors.text,
                      ),
                    ),
                    const SizedBox(width: 14),
                    Flexible(
                      child: Text(
                        'PERFIL 0${index + 1}',
                        style: _mono.copyWith(
                          color: UnixColors.muted,
                          fontSize: 11,
                          letterSpacing: 1.6,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 22),
                Text(
                  profile.title,
                  style: TextStyle(
                    color: UnixColors.text,
                    fontSize: 24,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  profile.text,
                  style: TextStyle(
                    color: UnixColors.muted,
                    fontSize: 15,
                    height: 1.55,
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}

/// Variante compacta para teléfonos: icono a la izquierda y barra de acento.
class _ProfileRow extends StatelessWidget {
  const _ProfileRow({required this.index, required this.profile});

  final int index;
  final _Profile profile;

  @override
  Widget build(BuildContext context) {
    return _Reveal(
      delay: Duration(milliseconds: index * 100),
      child: Container(
        padding: const EdgeInsets.only(left: 16),
        decoration: BoxDecoration(
          border: Border(left: BorderSide(color: profile.accent, width: 4)),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              width: 48,
              height: 48,
              color: profile.accent,
              child: Icon(profile.icon, size: 26, color: profile.onAccent),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'PERFIL 0${index + 1}',
                    style: _mono.copyWith(
                      color: UnixColors.muted,
                      fontSize: 10.5,
                      letterSpacing: 1.6,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    profile.title,
                    style: TextStyle(
                      color: UnixColors.text,
                      fontSize: 20,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    profile.text,
                    style: TextStyle(
                      color: UnixColors.muted,
                      fontSize: 14.5,
                      height: 1.5,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ═══════════════════════════════════ Footer ═══════════════════════════════════

class _Footer extends StatelessWidget {
  const _Footer({
    required this.labels,
    required this.onNavigate,
    required this.onRegister,
  });

  final Map<String, String> labels;
  final void Function(String section) onNavigate;
  final VoidCallback onRegister;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);

    return Container(
      width: double.infinity,
      color: _deep,
      child: LayoutBuilder(
        builder: (context, constraints) {
          UnixTheme.watch(context);
          final s = _Screen(constraints.maxWidth);
          final wide = s.width >= 800;

          final brand = Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const _Brand(onDark: true),
              const SizedBox(height: 16),
              const Text(
                'Una comunidad para aprender y crecer en tecnología.',
                style: TextStyle(color: _softText, fontSize: 14, height: 1.6),
              ),
            ],
          );

          final links = Wrap(
            spacing: 4,
            runSpacing: 4,
            children: [
              for (final entry in labels.entries)
                _NavLink(
                  label: entry.value,
                  onDark: true,
                  onTap: () => onNavigate(entry.key),
                ),
            ],
          );

          final cta = _Cta(
            label: 'Registrarse',
            compact: !wide,
            expand: s.phone,
            onPressed: onRegister,
          );

          return Stack(
            children: [
              if (!s.phone)
                Positioned(
                  right: 16,
                  bottom: -s.width * 0.05,
                  child: ExcludeSemantics(
                    child: Text(
                      'UNIX',
                      style: TextStyle(
                        color: const Color(0x0AFFFFFF),
                        fontSize: s.width * 0.2,
                        fontWeight: FontWeight.w900,
                        height: 1,
                        letterSpacing: -4,
                      ),
                    ),
                  ),
                ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Align(
                    alignment: Alignment.centerLeft,
                    child: Container(
                      width: 96,
                      height: 3,
                      color: UnixColors.orange,
                    ),
                  ),
                  _constrain(
                    s,
                    top: s.phone ? 40 : 56,
                    bottom: 28,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        if (wide)
                          Row(
                            crossAxisAlignment: CrossAxisAlignment.center,
                            children: [
                              Expanded(flex: 4, child: brand),
                              const SizedBox(width: 32),
                              Expanded(flex: 5, child: links),
                              cta,
                            ],
                          )
                        else
                          Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              brand,
                              const SizedBox(height: 24),
                              links,
                              const SizedBox(height: 24),
                              cta,
                            ],
                          ),
                        const SizedBox(height: 36),
                        Container(height: 1, color: const Color(0x1FFFFFFF)),
                        const SizedBox(height: 20),
                        Wrap(
                          alignment: WrapAlignment.spaceBetween,
                          runSpacing: 8,
                          children: [
                            Text(
                              'Aprende · Participa · Conecta',
                              style: _mono.copyWith(
                                color: _sky,
                                fontSize: 11,
                                letterSpacing: 1.4,
                              ),
                            ),
                            Text(
                              '© ${DateTime.now().year} Comunidad UNIX ITC · '
                              'Instituto Tecnológico de Cancún',
                              style: const TextStyle(
                                color: Color(0x99FFFFFF),
                                fontSize: 12,
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ],
          );
        },
      ),
    );
  }
}

// ═════════════════════════ Componentes interactivos ═════════════════════════

/// Aparece con fade + desplazamiento corto la primera vez que entra en
/// pantalla. Escucha el scroll solo hasta revelarse y respeta "reducir
/// movimiento". Con [_Reveal.builder] además expone si ya es visible, para
/// animar detalles internos.
class _Reveal extends StatefulWidget {
  const _Reveal({
    required Widget this.child,
    this.delay = Duration.zero,
    this.from = const Offset(0, 0.08),
  }) : builder = null;

  const _Reveal.builder({
    required Widget Function(BuildContext context, bool visible) this.builder,
    this.delay = Duration.zero,
    this.from = const Offset(0, 0.08),
  }) : child = null;

  final Widget? child;
  final Widget Function(BuildContext context, bool visible)? builder;
  final Duration delay;
  final Offset from;

  @override
  State<_Reveal> createState() => _RevealState();
}

class _RevealState extends State<_Reveal> {
  bool _visible = false;
  bool _scheduled = false;
  ScrollPosition? _position;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_visible || _scheduled) return;

    if (MediaQuery.disableAnimationsOf(context)) {
      _visible = true;
      return;
    }

    final position = Scrollable.maybeOf(context)?.position;
    if (!identical(position, _position)) {
      _position?.removeListener(_check);
      _position = position;
      _position?.addListener(_check);
    }
    WidgetsBinding.instance.addPostFrameCallback((_) => _check());
  }

  void _check() {
    if (!mounted || _scheduled) return;
    final box = context.findRenderObject();
    if (box is! RenderBox || !box.attached || !box.hasSize) return;

    final top = box.localToGlobal(Offset.zero).dy;
    final viewport = MediaQuery.sizeOf(context).height;
    if (top > viewport * 0.9) return;

    _scheduled = true;
    _position?.removeListener(_check);

    if (widget.delay == Duration.zero) {
      setState(() => _visible = true);
    } else {
      Future<void>.delayed(widget.delay, () {
        if (mounted) setState(() => _visible = true);
      });
    }
  }

  @override
  void dispose() {
    _position?.removeListener(_check);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    const duration = Duration(milliseconds: 650);
    final content = widget.builder != null
        ? widget.builder!(context, _visible)
        : widget.child!;

    return AnimatedOpacity(
      opacity: _visible ? 1 : 0,
      duration: duration,
      curve: Curves.easeOut,
      child: AnimatedSlide(
        offset: _visible ? Offset.zero : widget.from,
        duration: duration,
        curve: Curves.easeOutCubic,
        child: content,
      ),
    );
  }
}

/// Expone el estado hover del puntero sin pintar nada por sí mismo.
class _Hoverable extends StatefulWidget {
  const _Hoverable({required this.builder});

  final Widget Function(BuildContext context, bool hover) builder;

  @override
  State<_Hoverable> createState() => _HoverableState();
}

class _HoverableState extends State<_Hoverable> {
  bool _hover = false;

  @override
  Widget build(BuildContext context) {
    return MouseRegion(
      onEnter: (_) => setState(() => _hover = true),
      onExit: (_) => setState(() => _hover = false),
      child: widget.builder(context, _hover),
    );
  }
}

/// Enlace de navegación con subrayado animado y estado "sección actual".
class _NavLink extends StatefulWidget {
  const _NavLink({
    required this.label,
    required this.onTap,
    this.selected = false,
    this.onDark = false,
  });

  final String label;
  final VoidCallback onTap;
  final bool selected;
  final bool onDark;

  @override
  State<_NavLink> createState() => _NavLinkState();
}

class _NavLinkState extends State<_NavLink> {
  bool _active = false;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    final base = widget.onDark ? _softText : UnixColors.muted;
    final highlight = widget.onDark ? Colors.white : UnixColors.text;
    final on = _active || widget.selected;

    return TextButton(
      onPressed: widget.onTap,
      onHover: (value) => setState(() => _active = value),
      onFocusChange: (value) => setState(() => _active = value),
      style: TextButton.styleFrom(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        minimumSize: Size.zero,
        tapTargetSize: MaterialTapTargetSize.shrinkWrap,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            widget.label,
            style: TextStyle(
              color: on ? highlight : base,
              fontSize: 13,
              fontWeight: widget.selected ? FontWeight.w800 : FontWeight.w600,
            ),
          ),
          const SizedBox(height: 4),
          AnimatedContainer(
            duration: _dur(context, 200),
            curve: Curves.easeOut,
            height: 2,
            width: on ? 22 : 0,
            color: UnixColors.orange,
          ),
        ],
      ),
    );
  }
}

/// Botón de llamada a la acción: flecha que avanza en hover (escritorio) y
/// leve reducción al presionar (táctil).
class _Cta extends StatefulWidget {
  const _Cta({
    required this.label,
    required this.onPressed,
    this.compact = false,
    this.outlined = false,
    this.onDark = false,
    this.expand = false,
  });

  final String label;
  final VoidCallback onPressed;
  final bool compact;
  final bool outlined;
  final bool onDark;
  final bool expand;

  @override
  State<_Cta> createState() => _CtaState();
}

class _CtaState extends State<_Cta> {
  bool _hover = false;
  bool _pressed = false;

  void _setHover(bool value) {
    if (_hover != value) setState(() => _hover = value);
  }

  void _setPressed(bool value) {
    if (_pressed != value) setState(() => _pressed = value);
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    final compact = widget.compact;

    final child = Row(
      mainAxisSize: widget.expand ? MainAxisSize.max : MainAxisSize.min,
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        Flexible(
          child: Text(
            widget.label,
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: compact ? 12.5 : 13.5,
              fontWeight: FontWeight.w700,
              letterSpacing: 0.2,
            ),
          ),
        ),
        if (!compact) ...[
          const SizedBox(width: 8),
          AnimatedSlide(
            offset: _hover ? const Offset(0.3, 0) : Offset.zero,
            duration: _dur(context, 180),
            curve: Curves.easeOut,
            child: const Icon(Icons.arrow_forward_rounded, size: 17),
          ),
        ],
      ],
    );

    final shape = RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(4),
    );
    final padding = EdgeInsets.symmetric(
      horizontal: compact ? 14 : 22,
      vertical: compact ? 13 : 16,
    );

    final Widget button;
    if (widget.outlined) {
      final color = widget.onDark ? Colors.white : UnixColors.text;
      button = OutlinedButton(
        onPressed: widget.onPressed,
        onHover: _setHover,
        style: OutlinedButton.styleFrom(
          foregroundColor: color,
          side: BorderSide(
            color: _hover
                ? UnixColors.orange
                : (widget.onDark ? Colors.white38 : UnixColors.text),
            width: 1.5,
          ),
          padding: padding,
          shape: shape,
        ),
        child: child,
      );
    } else {
      button = FilledButton(
        onPressed: widget.onPressed,
        onHover: _setHover,
        style: FilledButton.styleFrom(
          backgroundColor: UnixColors.orange,
          foregroundColor: UnixColors.onOrange,
          padding: padding,
          shape: shape,
        ),
        child: child,
      );
    }

    final pressable = Listener(
      onPointerDown: (_) => _setPressed(true),
      onPointerUp: (_) => _setPressed(false),
      onPointerCancel: (_) => _setPressed(false),
      child: AnimatedScale(
        scale: _pressed ? 0.97 : 1,
        duration: _dur(context, 90),
        curve: Curves.easeOut,
        child: button,
      ),
    );

    return widget.expand
        ? SizedBox(width: double.infinity, child: pressable)
        : pressable;
  }
}

/// Línea de terminal que se escribe una sola vez (no es infinita).
class _Typewriter extends StatefulWidget {
  const _Typewriter({required this.text, this.startDelay = Duration.zero});

  final String text;
  final Duration startDelay;

  @override
  State<_Typewriter> createState() => _TypewriterState();
}

class _TypewriterState extends State<_Typewriter> {
  bool _go = false;

  @override
  void initState() {
    super.initState();
    Future<void>.delayed(widget.startDelay, () {
      if (mounted) setState(() => _go = true);
    });
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    final reduce = MediaQuery.disableAnimationsOf(context);
    final length = widget.text.length;

    return ExcludeSemantics(
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: const Color(0x0FFFFFFF),
          border: Border(left: BorderSide(color: UnixColors.orange, width: 2)),
        ),
        child: TweenAnimationBuilder<int>(
          tween: IntTween(begin: 0, end: (_go || reduce) ? length : 0),
          duration: reduce
              ? Duration.zero
              : Duration(milliseconds: 60 * length),
          builder: (context, count, _) {
            return Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  r'$ ',
                  style: _mono.copyWith(
                    color: UnixColors.orange,
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                Text(
                  widget.text.substring(0, count),
                  style: _mono.copyWith(color: _softText, fontSize: 14),
                ),
                const SizedBox(width: 4),
                Container(width: 8, height: 16, color: UnixColors.orange),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _DotGridPainter extends CustomPainter {
  const _DotGridPainter();

  @override
  void paint(Canvas canvas, Size size) {
    const gap = 32.0;
    final points = <Offset>[];
    for (var y = gap / 2; y < size.height; y += gap) {
      for (var x = gap / 2; x < size.width; x += gap) {
        points.add(Offset(x, y));
      }
    }

    canvas.drawPoints(
      ui.PointMode.points,
      points,
      Paint()
        ..color = const Color(0x12FFFFFF)
        ..strokeWidth = 2
        ..strokeCap = StrokeCap.round,
    );
  }

  @override
  bool shouldRepaint(covariant _DotGridPainter oldDelegate) => false;
}
