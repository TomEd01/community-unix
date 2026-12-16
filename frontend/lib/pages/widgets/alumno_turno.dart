import 'package:flutter/material.dart';

const alumnoTurnos = {
  'am': 'AM (05:00 – 14:00)',
  'pm': 'PM (14:00 – 22:00)',
  'mixto': 'Mixto (05:00 – 22:00)',
  'no_definido': 'No definido',
};

class AlumnoTurnoField extends StatelessWidget {
  const AlumnoTurnoField({
    super.key,
    required this.turno,
    required this.onChanged,
  });

  final String turno;
  final ValueChanged<String>? onChanged;

  @override
  Widget build(BuildContext context) {
    final callback = onChanged;
    return DropdownButtonFormField<String>(
      key: ValueKey(turno),
      initialValue: alumnoTurnos.containsKey(turno) ? turno : 'no_definido',
      decoration: const InputDecoration(labelText: 'Turno'),
      items: [
        for (final entry in alumnoTurnos.entries)
          DropdownMenuItem(value: entry.key, child: Text(entry.value)),
      ],
      onChanged: callback == null ? null : (value) {
        if (value != null) callback(value);
      },
    );
  }
}
