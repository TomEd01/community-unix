import 'package:flutter/material.dart';

class UnixLevelBadge extends StatelessWidget {
  final dynamic nivel;

  const UnixLevelBadge({super.key, required this.nivel});

  @override
  Widget build(BuildContext context) {
    final level = nivel;
    if (level is! Map || level['etiqueta'] == null) {
      return const SizedBox.shrink();
    }

    final showXp = level['mostrar_barra_xp'] == true;
    final xp = level['xp_total'];
    final next = level['xp_siguiente_nivel'];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Center(
          child: Chip(
            avatar: const Icon(Icons.workspace_premium_outlined),
            label: Text(level['etiqueta'].toString()),
          ),
        ),
        if (showXp && xp is num) ...[
          const SizedBox(height: 10),
          Text('$xp XP', textAlign: TextAlign.center),
          if (next is num && next > 0) ...[
            const SizedBox(height: 8),
            LinearProgressIndicator(
              value: (xp / next).clamp(0.0, 1.0).toDouble(),
            ),
            const SizedBox(height: 6),
            Text('Meta: $next XP', textAlign: TextAlign.center),
          ] else if (next == null)
            const Text('Nivel máximo', textAlign: TextAlign.center),
        ],
      ],
    );
  }
}
