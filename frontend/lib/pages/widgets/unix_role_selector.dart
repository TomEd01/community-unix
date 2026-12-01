import 'package:flutter/material.dart';
import '../../theme/unix_theme.dart';

class UnixRoleSelector extends StatelessWidget {
  final String currentRole;
  final String originalRole;

  const UnixRoleSelector({
    super.key,
    required this.currentRole,
    required this.originalRole,
  });

  static String roleLabel(String role) {
    switch (role) {
      case 'alumno':
        return 'Alumno';
      case 'instructor':
        return 'Instructor';
      case 'superadmin':
        return 'Super Admin';
      default:
        return role;
    }
  }

  IconData _roleIcon(String role) {
    switch (role) {
      case 'alumno':
        return Icons.school_outlined;

      case 'instructor':
        return Icons.co_present_outlined;

      default:
        return Icons.admin_panel_settings_outlined;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        for (final role in [originalRole, 'superadmin'])
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: Material(
              color: role == currentRole
                  ? UnixColors.selected
                  : Colors.transparent,

              borderRadius: BorderRadius.circular(12),

              child: ListTile(
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                  side: BorderSide(
                    color: role == currentRole
                        ? Colors.orange
                        : UnixColors.border,
                  ),
                ),

                leading: Icon(
                  _roleIcon(role),
                  color: role == currentRole
                      ? Colors.orange
                      : UnixColors.muted,
                ),

                title: Text(
                  roleLabel(role),
                  style: TextStyle(
                    fontWeight: FontWeight.w600,
                    color: UnixColors.text,
                  ),
                ),

                subtitle: Text(
                  role == currentRole
                      ? 'Rol activo'
                      : 'Cambiar a este rol',
                ),

                trailing: Icon(
                  role == currentRole
                      ? Icons.check_circle
                      : Icons.arrow_forward_ios_rounded,

                  color: role == currentRole
                      ? Colors.orange
                      : UnixColors.muted,

                  size: 20,
                ),

                onTap: () => Navigator.pop(context, role),
              ),
            ),
          ),
      ],
    );
  }
}

Future<String?> showUnixRoleSelector(
  BuildContext context, {
  required String currentRole,
  required String originalRole,
}) {
  return showDialog<String>(
    context: context,

    builder: (dialogContext) => AlertDialog(
      backgroundColor: UnixColors.card,

      title: const Row(
        children: [
          Icon(
            Icons.swap_horiz_rounded,
            color: Colors.orange,
          ),
          SizedBox(width: 10),
          Text('Cambiar de rol'),
        ],
      ),

      content: SizedBox(
        width: 340,

        child: UnixRoleSelector(
          currentRole: currentRole,
          originalRole: originalRole,
        ),
      ),

      actions: [
        TextButton(
          onPressed: () => Navigator.pop(dialogContext),
          child: const Text('Cancelar'),
        ),
      ],
    ),
  );
}

Widget unixRoleMenuLabel() {
  return const Row(
    children: [
      Icon(
        Icons.swap_horiz_rounded,
        color: Colors.orange,
      ),

      SizedBox(width: 10),

      Expanded(
        child: Text('Cambiar de rol'),
      ),

      Icon(
        Icons.keyboard_arrow_down_rounded,
        size: 20,
        color: Colors.orange,
      ),
    ],
  );
}