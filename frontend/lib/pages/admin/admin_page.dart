import '../../backend_config.dart';
import '../../theme/unix_role_brand.dart';
import '../../theme/unix_theme.dart';
import 'dart:convert';
import 'package:http/http.dart' as http;
import '../widgets/unix_account_bar.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart' show SystemNavigator;
import 'package:google_sign_in/google_sign_in.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../widgets/unix_role_selector.dart';
import '../../main.dart' show AccessScreen, pantallaParaRol;

import 'admin_store.dart';
import 'admin_style.dart';
import '../../portal/events.dart';
import '../../portal/courses.dart';
import '../../portal/admin_home.dart';
import 'admin_usuarios_page.dart';
import '../../portal/folios.dart';
import 'admin_perfil_page.dart';

class AdminPage extends StatelessWidget {
  const AdminPage({
    super.key,
    this.nombre = 'Administrador',
    this.correo = '',
    this.id = 'ADMIN-DEMO',
    this.onLogout,
    this.seccionInicial = 0,
  });

  static const _secciones = [
    'inicio',
    'eventos',
    'usuarios',
    'verificar-folios',
    'mi-perfil',
    'cursos',
    'talleres',
    'foros',
  ];

  static String rutaParaSeccion(int index) => '/superadmin/${_secciones[index]}';

  static int? seccionParaRuta(String ruta) {
    final segments = Uri.tryParse(ruta)?.pathSegments;
    if (segments == null || segments.isEmpty || segments.first != 'superadmin') {
      return null;
    }
    if (segments.length == 1) return 0;
    if (segments.length != 2) return null;
    final index = _secciones.indexOf(segments[1]);
    return index < 0 ? null : index;
  }

  final int seccionInicial;
  final String nombre;
  final String correo;
  final String id;
  final Future<void> Function()? onLogout;

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return Theme(
      data: AdminStyle.theme,
      child: _AdminShell(
        nombre: nombre,
        correo: correo,
        id: id,
        onLogout: onLogout,
        seccionInicial: seccionInicial,
      ),
    );
  }
}

class _AdminShell extends StatefulWidget {
  const _AdminShell({
    required this.nombre,
    required this.correo,
    required this.id,
    this.onLogout,
    required this.seccionInicial,
  });

  final int seccionInicial;
  final String nombre;
  final String correo;
  final String id;
  final Future<void> Function()? onLogout;

  @override
  State<_AdminShell> createState() => _AdminPageState();
}

class _AdminPageState extends State<_AdminShell> {
  late final AdminStore store;

  late int selected;
  int _creationRevision = 0;
  bool loggingOut = false;
  bool _loadingProfile = false;
  String _nombreReal = '';
  String _idReal = '';
  String? _profileError;
  String _rolOriginal = ''; 
  static const _perfilUrl = '$backendUrl/api/auth/perfil/me/';

  static const labels = [
    'Inicio',
    'Eventos',
    'Usuarios',
    'Verificar folios',
    'Mi perfil',
    'Cursos',
    'Talleres',
    'Foros',
  ];

  static const icons = [
    Icons.home_outlined,
    Icons.event_outlined,
    Icons.people_outline,
    Icons.verified_user_outlined,
    Icons.person_outline,
    Icons.menu_book_outlined,
    Icons.school_outlined,
    Icons.co_present_outlined,
  ];

  @override
  void initState() {
    super.initState();

    store = AdminStore(
      adminName: widget.nombre,
      adminEmail: widget.correo,
      adminId: widget.id,
    );
    selected = widget.seccionInicial;
    _nombreReal = widget.nombre;
    _loadHeaderProfile();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted && ModalRoute.isCurrentOf(context) == true) {
        _actualizarRuta(AdminPage.rutaParaSeccion(selected));
      }
    });
  }

  @override
  void dispose() {
    store.dispose();
    super.dispose();
  }

  Future<void> _createActivity(String initialType) async {
    final type = await Navigator.of(context).push<String>(
      MaterialPageRoute(builder: (_) => EventEditor(defaultType: initialType)),
    );
    if (!mounted || type == null) return;
    final destination = switch (type) {
      'Curso' => 5,
      'Taller' => 6,
      'Exposición' => 7,
      _ => 1,
    };
    setState(() {
      selected = destination;
      _creationRevision++;
    });
    _actualizarRuta(AdminPage.rutaParaSeccion(selected));
  }

  void navigate(int index) {
    // Compatibilidad con accesos antiguos al perfil, antes en índice 5.
    final destination = index;

    if (!mounted || destination < 0 || destination >= labels.length) {
      return;
    }

    final previous = selected;
    setState(() => selected = destination);
    _actualizarRuta(AdminPage.rutaParaSeccion(selected));
    if (previous == 4 || destination == 4) _loadHeaderProfile();
  }

  void _actualizarRuta(String ruta) {
    if (kIsWeb) {
      SystemNavigator.routeInformationUpdated(
        uri: Uri.parse(ruta),
        replace: true,
      );
    }
  }

  Future<void> logout() async {
    if (loggingOut) return;

    setState(() => loggingOut = true);

    try {
      final prefs = await SharedPreferences.getInstance();

      await prefs.remove('jwt_token');
      await prefs.remove('user_rol');

      if (prefs.containsKey('jwt_token') || prefs.containsKey('user_rol')) {
        throw Exception('No se pudo eliminar la sesión guardada.');
      }

      try {
        await GoogleSignIn.instance.signOut().timeout(Duration(seconds: 10));
      } catch (error) {
        debugPrint('No se pudo cerrar la sesión de Google: $error');
      }

      // Conserva cualquier limpieza adicional configurada por el proyecto.
      final callback = widget.onLogout;

      if (callback != null) {
        try {
          await callback().timeout(Duration(seconds: 10));
        } catch (error) {
          debugPrint('Error en la limpieza adicional de sesión: $error');
        }
      }

      if (!mounted) return;

      _actualizarRuta('/');
      Navigator.of(context, rootNavigator: true).pushAndRemoveUntil(
        MaterialPageRoute(builder: (_) => AccessScreen()),
        (route) => false,
      );
    } catch (error) {
      debugPrint('Error al cerrar sesión: $error');

      if (!mounted) return;

      adminMessage(
        context,
        'No se pudo cerrar la sesión. Inténtalo nuevamente.',
      );
    } finally {
      if (mounted) {
        setState(() => loggingOut = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return Theme(
      data: AdminStyle.theme,
      child: AnimatedBuilder(
        animation: store,
        builder: (context, _) {
          UnixTheme.watch(context);
          return LayoutBuilder(
            builder: (context, constraints) {
              UnixTheme.watch(context);
              final mobile = constraints.maxWidth < 700;
              final compact = constraints.maxWidth < 700;

              return Scaffold(
                appBar: mobile
                    ? PreferredSize(
                        preferredSize: Size.fromHeight(70),
                        child: SafeArea(
                          bottom: false,
                          child: _buildAccountBar(mobile: true),
                        ),
                      )
                    : null,
                drawer: mobile
                    ? Drawer(
                        backgroundColor: AdminStyle.surface,
                        child: sidebar(false, closeDrawer: true),
                      )
                    : null,
                body: SafeArea(
                  child: Row(
                    children: [
                      if (!mobile)
                        SizedBox(
                          width: compact
                              ? 82
                              : (constraints.maxWidth < 1100 ? 185 : 220),
                          child: sidebar(compact),
                        ),
                      Expanded(
                        child: Column(
                          children: [
                            if (!mobile) _buildAccountBar(mobile: false),
                            Expanded(
                              child: SingleChildScrollView(
                                padding: EdgeInsets.all(mobile ? 16 : 26),
                                child: Center(
                                  child: ConstrainedBox(
                                    constraints: BoxConstraints(maxWidth: 1400),
                                    child: Column(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        if (selected == 0) ...[
                                          Text(
                                            selected == 0
                                                ? 'Panel de administración'
                                                : labels[selected],
                                            style: TextStyle(
                                              fontSize: mobile ? 25 : 30,
                                              fontWeight: FontWeight.bold,
                                            ),
                                          ),
                                          SizedBox(height: 6),
                                          Text(
                                            'Gestiona el contenido y la participación de la comunidad.',
                                            style: TextStyle(
                                              color: AdminStyle.muted,
                                              fontSize: 12,
                                            ),
                                          ),
                                          SizedBox(height: 18),
                                          _buildSectionSearch(),
                                          SizedBox(height: 20),
                                        ],
                                        Column(
                                          children: [
                                            for (final entry in <Widget>[
                                              AdminPortalHome(
                                                key: ValueKey(
                                                  'home-$_creationRevision',
                                                ),
                                                onNavigate: navigate,
                                              ),
                                              PortalEvents(
                                                key: ValueKey(
                                                  'Evento-$_creationRevision',
                                                ),
                                                onCreate: () =>
                                                    _createActivity('Evento'),
                                                adminMode: true,
                                                type: 'Evento',
                                              ),
                                              AdminUsuariosPage(store: store),
                                              const VerifyFolioPage(embedded: true),
                                              AdminPerfilPage(
                                                store: store,
                                                onLogout: logout,
                                                loggingOut: loggingOut,
                                              ),
                                              PortalCourses(
                                                key: ValueKey(
                                                  'courses-$_creationRevision',
                                                ),
                                                onCreate: () =>
                                                    _createActivity('Curso'),
                                                adminMode: true,
                                              ),
                                              PortalEvents(
                                                key: ValueKey(
                                                  'Taller-$_creationRevision',
                                                ),
                                                onCreate: () =>
                                                    _createActivity('Taller'),
                                                adminMode: true,
                                                type: 'Taller',
                                              ),
                                              PortalEvents(
                                                key: ValueKey(
                                                  'Exposición-$_creationRevision',
                                                ),
                                                onCreate: () => _createActivity(
                                                  'Exposición',
                                                ),
                                                adminMode: true,
                                                type: 'Exposición',
                                              ),
                                            ].asMap().entries)
                                              Visibility(
                                                visible: entry.key == selected,
                                                maintainState: true,
                                                child: entry.value,
                                              ),
                                          ],
                                        ),
                                      ],
                                    ),
                                  ),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                bottomNavigationBar: mobile
                    ? NavigationBar(
                        backgroundColor: AdminStyle.surface,
                        selectedIndex: selected <= 2 ? selected : 3,
                        onDestinationSelected: (index) {
                          if (index < 3) {
                            navigate(index);
                          } else {
                            showMore();
                          }
                        },
                        destinations: [
                          NavigationDestination(
                            icon: Icon(Icons.home_outlined),
                            label: 'Inicio',
                          ),
                          NavigationDestination(
                            icon: Icon(Icons.event_outlined),
                            label: 'Eventos',
                          ),
                          NavigationDestination(
                            icon: Icon(Icons.people_outline),
                            label: 'Usuarios',
                          ),
                          NavigationDestination(
                            icon: Icon(Icons.more_horiz),
                            label: 'Más',
                          ),
                        ],
                      )
                    : null,
              );
            },
          );
        },
      ),
    );
  }

  Future<void> _loadHeaderProfile() async {
    if (_loadingProfile || loggingOut) return;
    _loadingProfile = true;
    try {
      final prefs = await SharedPreferences.getInstance();
      final token = prefs.getString('jwt_token');
      if (token == null || token.trim().isEmpty) {
        throw Exception('No hay una sesión guardada.');
      }
      final response = await http
          .get(
            Uri.parse(_perfilUrl),
            headers: {
              'Authorization': 'Bearer $token',
              'Accept': 'application/json',
            },
          )
          .timeout(Duration(seconds: 20));
      if (response.statusCode != 200) {
        throw Exception(
          'No se pudo cargar el perfil (${response.statusCode}).',
        );
      }
      final data = jsonDecode(utf8.decode(response.bodyBytes));
      if (data is! Map) throw Exception('Respuesta de perfil inesperada.');
      if (!mounted || loggingOut) return;
      setState(() {
        final nombre =
            data['nombre_completo']?.toString().trim() ?? '';

        if (nombre.isNotEmpty) _nombreReal = nombre;

        _idReal =
            data['numero_control']?.toString().trim() ?? '';

        // OBTENER EL ROL ORIGINAL
        _rolOriginal = (data['rol'] ?? '')
            .toString()
            .trim()
            .toLowerCase();

        _profileError = null;
      });
    } catch (error) {
      if (mounted && !loggingOut) {
        setState(
          () =>
              _profileError = error.toString().replaceFirst('Exception: ', ''),
        );
      }
    } finally {
      if (mounted) setState(() => _loadingProfile = false);
    }
  }

  Future<void> _buscarSecciones(String query) async {
    final texto = query.trim().toLowerCase();
    if (texto.isEmpty) return;
    final resultados = labels
        .asMap()
        .entries
        .where((entry) => entry.value.toLowerCase().contains(texto))
        .toList();
    final destino = await showDialog<int>(
      context: context,
      builder: (dialogContext) {
        UnixTheme.watch(dialogContext);
        return AlertDialog(
          backgroundColor: AdminStyle.card,
          title: Text('Buscar sección'),
          content: SizedBox(
            width: 400,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: resultados.isEmpty
                  ? [Text('No se encontraron secciones con ese nombre.')]
                  : resultados
                        .map(
                          (entry) => ListTile(
                            leading: Icon(icons[entry.key]),
                            title: Text(entry.value),
                            onTap: () =>
                                Navigator.pop(dialogContext, entry.key),
                          ),
                        )
                        .toList(),
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext),
              child: Text('Cerrar'),
            ),
          ],
        );
      },
    );
    if (mounted && destino != null) navigate(destino);
  }

  Widget _buildAccountBar({required bool mobile}) => UnixAccountBar(
    nombre: _nombreReal,
    rol: 'Super Admin',
    identificador: _idReal,
    profileError: _profileError,
    leading: mobile
        ? Builder(
            builder: (scaffoldContext) {
              UnixTheme.watch(scaffoldContext);
              return IconButton(
                tooltip: 'Abrir menú',
                icon: Icon(Icons.menu, color: AdminStyle.muted),
                onPressed: () => Scaffold.of(scaffoldContext).openDrawer(),
              );
            },
          )
        : null,
    onProfile: () => navigate(4),
    onNotifications: () => adminMessage(
      context,
      'No hay un servicio de notificaciones conectado.',
    ),
    accountMenu: profileMenu(),
  );

  Widget _buildSectionSearch() => TextField(
    onSubmitted: _buscarSecciones,
    style: TextStyle(color: UnixColors.text, fontSize: 13),
    decoration: InputDecoration(
      hintText: 'Buscar secciones: cursos, talleres, eventos, usuarios…',
      hintStyle: TextStyle(color: AdminStyle.muted, fontSize: 12),
      prefixIcon: Icon(Icons.search_rounded, color: AdminStyle.muted, size: 20),
      isDense: true,
      filled: true,
      fillColor: AdminStyle.background,
      contentPadding: EdgeInsets.symmetric(horizontal: 12, vertical: 12),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: BorderSide(color: AdminStyle.border),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: BorderSide(color: AdminStyle.border),
      ),
    ),
  );


  Future<void> _cambiarRolAdmin() async {
    if (!['alumno', 'instructor'].contains(_rolOriginal)) {
      return;
    }

    final destino = await showUnixRoleSelector(
      context,
      currentRole: 'superadmin',
      originalRole: _rolOriginal,
    );

    if (!mounted || destino != _rolOriginal) return;

    final pantalla = pantallaParaRol(_rolOriginal);

    if (pantalla == null) return;

    _actualizarRuta('/');
    final navigator = Navigator.of(context);

    if (ModalRoute.of(context)?.settings.name ==
            'vista_superadmin_desde_rol' &&
        navigator.canPop()) {
      navigator.pop();
    } else {
      navigator.pushAndRemoveUntil(
        MaterialPageRoute(
          builder: (_) => pantalla,
        ),
        (route) => false,
      );
    }
  }

  Widget profileMenu() {
    return PopupMenuButton<int>(
      enabled: !loggingOut,

      tooltip: 'Opciones de cuenta',

      icon: Icon(
        Icons.keyboard_arrow_down_rounded,
        color: AdminStyle.muted,
      ),

      onSelected: (value) async {
        if (value == 0) {
          navigate(4);
        } else if (value == 2) {
          await _loadHeaderProfile();
        } else if (value == 1) {
          await logout();
        } else if (value == 3) {
          await _cambiarRolAdmin();
        }
      },

      itemBuilder: (_) => [
        if (['alumno', 'instructor']
            .contains(_rolOriginal))
          PopupMenuItem<int>(
            value: 3,
            child: unixRoleMenuLabel(),
          ),

        PopupMenuItem<int>(
          value: 2,
          enabled: !_loadingProfile,
          child: const Text('Actualizar datos'),
        ),

        const PopupMenuItem<int>(
          value: 0,
          child: Text('Mi perfil'),
        ),

        PopupMenuItem<int>(
          value: 1,
          enabled: !loggingOut,

          child: Row(
            children: [
              const Icon(
                Icons.logout_rounded,
                size: 19,
              ),

              const SizedBox(width: 10),

              Text(
                loggingOut
                    ? 'Cerrando sesión…'
                    : 'Cerrar sesión',
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget sidebar(bool compact, {bool closeDrawer = false}) {
    return Container(
      color: AdminStyle.surface,
      child: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: EdgeInsets.symmetric(horizontal: 14, vertical: 24),
              child: UnixRoleBrand(compact: compact),
            ),
            Expanded(
              child: ListView.builder(
                itemCount: labels.length,
                itemBuilder: (context, position) {
                  final index = [0, 5, 6, 1, 7, 2, 3, 4][position];
                  return Padding(
                    padding: EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    child: Tooltip(
                      message: labels[index],
                      child: ListTile(
                        dense: true,
                        selected: index == selected,
                        selectedColor: UnixColors.dark
                            ? AdminStyle.orange
                            : UnixColors.link,
                        selectedTileColor: UnixColors.selected,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(10),
                        ),
                        leading: Icon(
                          icons[index],
                          color: index == selected
                              ? AdminStyle.orange
                              : AdminStyle.muted,
                        ),
                        title: compact
                            ? null
                            : Text(
                                labels[index],
                                style: const TextStyle(fontSize: 13),
                              ),
                        onTap: () {
                          if (closeDrawer) {
                            Navigator.of(context).pop();
                          }
                          navigate(index);
                        },
                      ),
                    ),
                  );
                },
              ),
            ),
          ],
        ),
      ),
    );
  }

  void showMore() {
    showModalBottomSheet<void>(
      context: context,
      backgroundColor: AdminStyle.surface,
      builder: (sheetContext) {
        UnixTheme.watch(sheetContext);
        return SafeArea(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              for (final index in [5, 6, 7, 3, 4])
                ListTile(
                  leading: Icon(
                    icons[index],
                    color: index == selected
                        ? AdminStyle.orange
                        : AdminStyle.muted,
                  ),
                  title: Text(labels[index]),
                  onTap: () {
                    Navigator.pop(sheetContext);
                    navigate(index);
                  },
                ),
            ],
          ),
        );
      },
    );
  }
}
