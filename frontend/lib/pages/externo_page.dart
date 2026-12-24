import '../portal/speaker_invitations.dart';
import '../portal/api.dart';
import '../portal/ui.dart';
import '../portal/dashboard.dart';
import '../portal/courses.dart';
import '../portal/events.dart';
import '../theme/unix_role_brand.dart';
import '../theme/unix_theme.dart';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:blobatar/flutter.dart';
import 'package:google_sign_in/google_sign_in.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import 'externo/externo_comunidad_page.dart';
import 'externo/externo_perfil_page.dart';

import '../main.dart';
import 'externo/externo_config.dart';

class ExternoPage extends StatefulWidget {
  const ExternoPage({super.key});

  @override
  State<ExternoPage> createState() => _ExternoPageState();
}

class _ExternoPageState extends State<ExternoPage> {
  static const String _perfilUrl = ExternoConfig.perfilUrl;

  static Color get _background => UnixColors.adapt(Color(0xFF031426));
  static Color get _sidebar => UnixColors.adapt(Color(0xFF061C31));
  static Color get _border => UnixColors.border;
  static const Color _orange = Color(0xFFFF8A24);
  static Color get _muted => UnixColors.adapt(Color(0xFF91A9BE));

  int _selectedIndex = 0;

  String _nombre = 'Externo';
  String _usuarioId = '';
  String _avatarSeed = '';
  String? _profileError;

  bool _loadingProfile = false;
  bool _loggingOut = false;
  bool _integrating = false;
  String? _integrationState;
  String? _integrationMessage;
  bool _canBrowse = false;

  final List<_NavItem> _items = [
    _NavItem(icon: Icons.home_rounded, label: 'Inicio'),
    _NavItem(icon: Icons.menu_book_rounded, label: 'Cursos'),
    _NavItem(icon: Icons.event_rounded, label: 'Eventos'),
    _NavItem(icon: Icons.groups_rounded, label: 'Comunidad'),
    _NavItem(icon: Icons.person_rounded, label: 'Mi perfil'),
    _NavItem(icon: Icons.co_present_outlined, label: 'Foros'),
  ];

  @override
  void initState() {
    super.initState();
    _loadProfile();
  }

  Future<void> _loadProfile() async {
    if (_loadingProfile || _loggingOut) return;

    setState(() {
      _loadingProfile = true;
      _profileError = null;
    });

    try {
      final prefs = await SharedPreferences.getInstance();
      final token = prefs.getString('jwt_token');

      if (token == null || token.trim().isEmpty) {
        throw Exception('Inicia sesión para cargar tus datos.');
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

      if (response.statusCode == 401) {
        throw Exception('Tu sesión venció. Cierra sesión y vuelve a ingresar.');
      }

      if (response.statusCode != 200) {
        throw Exception(
          'No se pudo cargar el perfil (${response.statusCode}).',
        );
      }

      final decoded = jsonDecode(utf8.decode(response.bodyBytes));

      if (decoded is! Map<String, dynamic>) {
        throw Exception('El servidor devolvió una respuesta inesperada.');
      }

      if (decoded['rol']?.toString().trim().toLowerCase() != 'externo') {
        throw Exception('Esta sesión no corresponde a un externo.');
      }

      final nombre = decoded['nombre_completo']?.toString().trim() ?? '';
      final id = externoId(decoded);
      final seed = externoAvatarSeed(decoded);

      if (!mounted) return;

      setState(() {
        _nombre = nombre.isEmpty ? 'Externo' : nombre;
        _usuarioId = id;
        _avatarSeed = seed;
        _integrationState = decoded['estado_integracion']?.toString();
        _integrationMessage = decoded['mensaje_estado_externo']?.toString();
        _canBrowse = decoded['puede_ver_catalogo'] == true;
      });
    } catch (error) {
      if (!mounted) return;

      setState(() {
        _profileError = error.toString().replaceFirst('Exception: ', '');
      });
    } finally {
      if (mounted) {
        setState(() => _loadingProfile = false);
      }
    }
  }

  void _selectPage(int index) {
    final previousIndex = _selectedIndex;

    setState(() => _selectedIndex = index);

    // Actualiza el nombre del menú al salir del perfil.
    if (previousIndex == 4 || index == 4) {
      _loadProfile();
    }
  }

  Future<void> _logout() async {
    if (_loggingOut) return;
    setState(() => _loggingOut = true);

    try {
      final prefs = await SharedPreferences.getInstance();

      await prefs.remove('jwt_token');
      await prefs.remove('user_rol');

      if (prefs.getString('jwt_token') != null ||
          prefs.getString('user_rol') != null) {
        throw Exception('No se pudo limpiar la sesión guardada.');
      }

      try {
        await GoogleSignIn.instance.signOut();
      } catch (error) {
        debugPrint('Error al cerrar sesión de Google: $error');
      }

      if (!mounted) return;

      Navigator.of(context, rootNavigator: true).pushAndRemoveUntil(
        MaterialPageRoute(builder: (_) => AccessScreen()),
        (route) => false,
      );
    } catch (error) {
      if (!mounted) return;

      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(error.toString().replaceFirst('Exception: ', '')),
        ),
      );
    } finally {
      if (mounted) setState(() => _loggingOut = false);
    }
  }

  Widget _avatar(double size) {
    return SizedBox(
      width: size,
      height: size,
      child: _avatarSeed.isEmpty
          ? CircleAvatar(
              backgroundColor: UnixColors.adapt(Color(0xFF123451)),
              child: Icon(
                Icons.person_rounded,
                color: UnixColors.text,
                size: size * 0.6,
              ),
            )
          : AnimatedBlobatar(
              key: ValueKey('avatar-$_avatarSeed-$size'),
              name: _avatarSeed,
              size: size,
              animation: BlobatarAnimation.always,
            ),
    );
  }

  Widget _userInfo() {
    return Column(
      mainAxisAlignment: MainAxisAlignment.center,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          _nombre,
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: TextStyle(
            color: UnixColors.text,
            fontSize: 12,
            fontWeight: FontWeight.w700,
          ),
        ),
        SizedBox(height: 3),
        Text('Externo', style: TextStyle(color: _muted, fontSize: 10)),
        if (_usuarioId.isNotEmpty) ...[
          SizedBox(height: 3),
          Text(
            'ID: $_usuarioId',
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              color: UnixColors.adapt(Color(0xFF6ED9AB)),
              fontSize: 10,
            ),
          ),
        ],
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    UnixTheme.watch(context);
    return Scaffold(
      backgroundColor: _background,
      body: LayoutBuilder(
        builder: (context, constraints) {
          UnixTheme.watch(context);
          if (constraints.maxWidth < 760) {
            return Column(
              children: [
                _buildMobileHeader(),
                Expanded(child: _buildContent()),
                _buildBottomNavigation(),
              ],
            );
          }

          return Row(
            children: [
              _buildSidebar(),
              Expanded(
                child: Column(
                  children: [
                    _buildTopBar(),
                    Expanded(child: _buildContent()),
                  ],
                ),
              ),
            ],
          );
        },
      ),
    );
  }

  Widget _buildContent() {
    return Column(
      children: [
        if (_loadingProfile)
          LinearProgressIndicator(
            minHeight: 2,
            color: _orange,
            backgroundColor: _sidebar,
          ),
        if (_profileError != null)
          Container(
            width: double.infinity,
            color: _sidebar,
            padding: EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: Row(
              children: [
                Icon(Icons.info_outline, color: _orange, size: 18),
                SizedBox(width: 10),
                Expanded(
                  child: Text(
                    _profileError!,
                    style: TextStyle(color: _muted, fontSize: 12),
                  ),
                ),
                TextButton(
                  onPressed: _loadingProfile ? null : _loadProfile,
                  child: Text('Reintentar', style: TextStyle(color: _orange)),
                ),
              ],
            ),
          ),
        if (_integrationState != null && _selectedIndex == 0)
          Align(
            alignment: Alignment.centerRight,
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 24),
              child: TextButton.icon(
                onPressed: _loggingOut ? null : () async {
                  await Navigator.of(context).push(MaterialPageRoute<void>(
                    builder: (_) => const MySpeakerInvitationsPage(),
                  ));
                  if (mounted) await _loadProfile();
                },
                icon: const Icon(Icons.mail_outline),
                label: const Text('Mis invitaciones'),
              ),
            ),
          ),
        Expanded(child: _buildCurrentPage()),
      ],
    );
  }

  // ============================================================
  // MENÚ LATERAL
  // ============================================================

  Widget _buildSidebar() {
    return Container(
      width: MediaQuery.sizeOf(context).width < 1100 ? 185 : 220,
      decoration: BoxDecoration(
        color: _sidebar,
        border: Border(right: BorderSide(color: _border)),
      ),
      child: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: EdgeInsets.fromLTRB(22, 25, 22, 30),
              child: const UnixRoleBrand(),
            ),
            Expanded(
              child: ListView.separated(
                padding: EdgeInsets.symmetric(horizontal: 13),
                itemCount: _items.length,
                separatorBuilder: (_, _) => SizedBox(height: 5),
                itemBuilder: (context, index) {
                  final navIndex = [0, 1, 5, 2, 3, 4][index];
                  final item = _items[navIndex];
                  final selected = _selectedIndex == navIndex;

                  return Material(
                    color: Colors.transparent,
                    child: InkWell(
                      onTap: () => _selectPage(navIndex),
                      borderRadius: BorderRadius.circular(11),
                      child: AnimatedContainer(
                        duration: Duration(milliseconds: 180),
                        padding: EdgeInsets.symmetric(
                          horizontal: 14,
                          vertical: 13,
                        ),
                        decoration: BoxDecoration(
                          color: selected
                              ? UnixColors.selected
                              : Colors.transparent,
                          borderRadius: BorderRadius.circular(11),
                        ),
                        child: Row(
                          children: [
                            Icon(
                              item.icon,
                              size: 20,
                              color: selected ? _orange : _muted,
                            ),
                            SizedBox(width: 13),
                            Text(
                              item.label,
                              style: TextStyle(
                                color: selected
                                    ? (UnixColors.dark
                                          ? UnixColors.text
                                          : UnixColors.link)
                                    : _muted,
                                fontSize: 13,
                                fontWeight: selected
                                    ? FontWeight.w700
                                    : FontWeight.w500,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  );
                },
              ),
            ),
            Padding(
              padding: EdgeInsets.all(15),
              child: Material(
                color: _background,
                borderRadius: BorderRadius.circular(14),
                child: InkWell(
                  onTap: () => _selectPage(4),
                  borderRadius: BorderRadius.circular(14),
                  child: Container(
                    padding: EdgeInsets.all(13),
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: _border),
                    ),
                    child: Row(
                      children: [
                        _avatar(42),
                        SizedBox(width: 10),
                        Expanded(child: _userInfo()),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ============================================================
  // BARRA SUPERIOR
  // ============================================================

  Widget _buildTopBar() {
    return Container(
      height: 70,
      padding: EdgeInsets.symmetric(horizontal: 20),
      decoration: BoxDecoration(
        color: _sidebar,
        border: Border(bottom: BorderSide(color: _border)),
      ),
      child: Row(
        children: [
          Expanded(
            child: Text(
              'Comunidad UNIX ITC',
              style: TextStyle(
                color: UnixColors.text,
                fontSize: 15,
                fontWeight: FontWeight.w700,
              ),
            ),
          ),
          SizedBox(width: 12),
          UnixThemeToggle(compact: MediaQuery.sizeOf(context).width < 1250),
          SizedBox(width: 8),
          IconButton(
            tooltip: 'Notificaciones',
            onPressed: () {},
            icon: Icon(Icons.notifications_none_rounded, color: _muted),
          ),
          SizedBox(width: 8),
          Container(width: 1, height: 28, color: _border),
          SizedBox(width: 12),
          InkWell(
            onTap: () => _selectPage(4),
            borderRadius: BorderRadius.circular(22),
            child: _avatar(40),
          ),
          SizedBox(width: 10),
          SizedBox(width: 130, child: _userInfo()),
          _buildAccountMenu(),
        ],
      ),
    );
  }

  Widget _buildAccountMenu() {
    return PopupMenuButton<String>(
      enabled: !_loggingOut,
      tooltip: 'Opciones de cuenta',
      color: _sidebar,
      icon: Icon(Icons.keyboard_arrow_down_rounded, color: _muted),
      onSelected: (value) async {
        switch (value) {
          case 'profile':
            _selectPage(4);
            break;
          case 'refresh':
            await _loadProfile();
            break;
          case 'logout':
            await _logout();
            break;
        }
      },
      itemBuilder: (_) => [
        PopupMenuItem<String>(
          value: 'profile',
          child: Text('Mi perfil', style: TextStyle(color: UnixColors.text)),
        ),
        PopupMenuItem<String>(
          value: 'refresh',
          child: Text(
            'Actualizar datos',
            style: TextStyle(color: UnixColors.text),
          ),
        ),
        PopupMenuItem<String>(
          value: 'logout',
          child: Row(
            children: [
              Icon(Icons.logout_rounded, color: UnixColors.text, size: 19),
              SizedBox(width: 10),
              Text('Cerrar sesión', style: TextStyle(color: UnixColors.text)),
            ],
          ),
        ),
      ],
    );
  }

  // ============================================================
  // TELÉFONO
  // ============================================================

  Widget _buildMobileHeader() {
    return Container(
      decoration: BoxDecoration(
        color: _sidebar,
        border: Border(bottom: BorderSide(color: _border)),
      ),
      child: SafeArea(
        bottom: false,
        child: Padding(
          padding: EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          child: Row(
            children: [
              Icon(Icons.terminal_rounded, color: _orange, size: 27),
              SizedBox(width: 10),
              Expanded(
                child: Text(
                  'Comunidad UNIX',
                  style: TextStyle(
                    color: UnixColors.text,
                    fontSize: 15,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
              UnixThemeToggle(compact: true),
              SizedBox(width: 6),
              IconButton(
                tooltip: 'Notificaciones',
                onPressed: () {},
                icon: Icon(Icons.notifications_none_rounded, color: _muted),
              ),
              Tooltip(
                message: _nombre,
                child: InkWell(
                  onTap: () => _selectPage(4),
                  borderRadius: BorderRadius.circular(14),
                  child: _avatar(36),
                ),
              ),
              _buildAccountMenu(),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildBottomNavigation() {
    return Container(
      decoration: BoxDecoration(
        border: Border(top: BorderSide(color: _border)),
      ),
      child: BottomNavigationBar(
        currentIndex: _selectedIndex,
        type: BottomNavigationBarType.fixed,
        backgroundColor: _sidebar,
        selectedItemColor: _orange,
        unselectedItemColor: _muted,
        selectedFontSize: 10,
        unselectedFontSize: 9,
        showUnselectedLabels: true,
        onTap: _selectPage,
        items: [
          BottomNavigationBarItem(
            icon: Icon(Icons.home_rounded),
            label: 'Inicio',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.menu_book_rounded),
            label: 'Cursos',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.event_rounded),
            label: 'Eventos',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.groups_rounded),
            label: 'Comunidad',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.person_rounded),
            label: 'Perfil',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.co_present_outlined),
            label: 'Exposiciones',
          ),
        ],
      ),
    );
  }

  Future<void> _integrate() async {
    if (_integrating || _loadingProfile || _loggingOut ||
        _integrationState != 'invitado_integracion') return;
    setState(() => _integrating = true);
    try {
      await PortalApi.adminRequest('/auth/externo/integrarse/', method: 'POST');
      if (mounted) await _loadProfile();
    } catch (error) {
      if (mounted) notice(context, errorText(error));
    } finally {
      if (mounted) setState(() => _integrating = false);
    }
  }

  Widget _integrationPanel() {
    final title = switch (_integrationState) {
      'en_espera_asignacion' => 'En espera de asignación',
      'asignado' => 'Actividad asignada',
      'invitado_integracion' => 'Invitación para integrarte',
      _ => 'Tu participación',
    };
    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          panel(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                heading(title),
                if (_integrationMessage?.isNotEmpty == true) ...[
                  const SizedBox(height: 12),
                  Text(_integrationMessage!),
                ],
                if (_integrationState == 'invitado_integracion') ...[
                  const SizedBox(height: 16),
                  FilledButton(
                    onPressed: _integrating || _loadingProfile || _loggingOut
                        ? null : _integrate,
                    child: Text(_integrating ? 'Integrando…' : 'Integrarme'),
                  ),
                ],
              ],
            ),
          ),
          if (_integrationState == 'asignado') ...[
            const SizedBox(height: 20),
            const PortalEvents(type: 'Exposición', assignedOnly: true),
            const SizedBox(height: 20),
            const PortalEvents(type: 'Taller', assignedOnly: true),
          ],
        ],
      ),
    );
  }

  Widget _buildCurrentPage() {
    if (_selectedIndex != 4) {
      if (_integrationState == null && _loadingProfile) {
        return const Center(child: CircularProgressIndicator());
      }
      if (_integrationState == 'en_espera_asignacion' ||
          _integrationState == 'asignado' ||
          !_canBrowse ||
          (_selectedIndex == 0 && _integrationState == 'invitado_integracion')) {
        return _integrationPanel();
      }
    }
    switch (_selectedIndex) {
      case 0:
        return PortalDashboard(nombre: _nombre, alumno: false);
      case 1:
        return const SingleChildScrollView(
          padding: EdgeInsets.all(24),
          child: PortalCourses(),
        );
      case 2:
        return const SingleChildScrollView(
          padding: EdgeInsets.all(24),
          child: PortalEvents(),
        );
      case 3:
        return ExternoComunidadPage();
      case 5:
        return const SingleChildScrollView(
          padding: EdgeInsets.all(24),
          child: PortalEvents(type: 'Exposición'),
        );
      case 4:
        return ExternoPerfilPage();
      default:
        return PortalDashboard(nombre: _nombre, alumno: false);
    }
  }
}

class _NavItem {
  final IconData icon;
  final String label;

  const _NavItem({required this.icon, required this.label});
}
