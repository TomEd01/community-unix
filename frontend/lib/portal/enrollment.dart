import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'api.dart';
import 'checkin.dart';
import 'folios.dart';
import 'ui.dart';

Future<Map<String, dynamic>?> enrollmentSelection(
  BuildContext context,
  Map<String, dynamic> options, {
  Map? currentList,
}) async {
  final mode = options['modo'];
  final requiresModal = options['requiere_modal'];
  if (currentList == null && mode == 'lista_general_directa' && requiresModal == false) return {};
  if (currentList == null && mode == 'automatico_mi_clase' && requiresModal == false) {
    final linked = options['mi_clase_vinculada'];
    final label = linked is Map ? linked['etiqueta'] : null;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Confirmar inscripción'),
        content: Text(
          'Te asignaremos a tu clase vinculada en «Mis clases».'
          '${label == null ? '' : '\n\n$label'}',
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialogContext),
              child: const Text('Volver')),
          FilledButton(onPressed: () => Navigator.pop(dialogContext, true),
              child: const Text('Confirmar')),
        ],
      ),
    );
    return confirmed == true ? {} : null;
  }
  if (currentList == null && (mode != 'seleccionar_horario' || requiresModal != true)) {
    throw Exception('Django devolvió opciones de inscripción inesperadas.');
  }

  final schedules = records(options['opciones_horario']);
  return showDialog<Map<String, dynamic>>(
    context: context,
    builder: (dialogContext) {
      final currentIndex = schedules.indexWhere((schedule) =>
          currentList?['horario_lista_id'] != null &&
          '${schedule['horario_lista_id']}' == '${currentList?['horario_lista_id']}');
      int? selected = currentList?['por_cuenta_propia'] == true
          ? schedules.length
          : currentIndex < 0 ? null : currentIndex;
      return StatefulBuilder(
        builder: (context, setState) => AlertDialog(
          title: const Text('Selecciona un horario o lista'),
          content: SizedBox(
            width: 480,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('${options['leyenda'] ?? 'Elige el horario de tu clase o participa por cuenta propia.'}'),
                  const SizedBox(height: 12),
                  for (final (index, schedule) in schedules.indexed)
                    if (schedule['horario_lista_id'] != null)
                      ListTile(
                        leading: Icon(selected == index
                            ? Icons.radio_button_checked
                            : Icons.radio_button_unchecked),
                        selected: selected == index,
                        title: Text('${schedule['etiqueta']}'),
                        onTap: () => setState(() => selected = index),
                      ),
                  if (options['permite_por_cuenta_propia'] == true)
                    ListTile(
                      leading: Icon(selected == schedules.length
                          ? Icons.radio_button_checked
                          : Icons.radio_button_unchecked),
                      selected: selected == schedules.length,
                      title: const Text('Participo por cuenta propia (Lista general)'),
                      onTap: () => setState(() => selected = schedules.length),
                    ),
                  const SizedBox(height: 8),
                  muted(currentList == null
                      ? 'Esta selección no modifica tu vínculo en «Mis clases».'
                      : 'Cambiar tu horario o lista no cancela tu lugar ni modifica tu folio ni tu vínculo en «Mis clases».'),

                ],
              ),
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(dialogContext),
                child: const Text('Volver')),
            FilledButton(
              onPressed: selected == null ? null : () {
                final index = selected!;
                Navigator.pop(dialogContext, index == schedules.length
                    ? <String, dynamic>{'por_cuenta_propia': true}
                    : <String, dynamic>{
                        'horario_lista_id': schedules[index]['horario_lista_id'],
                      });
              },
              child: const Text('Confirmar'),
            ),
          ],
        ),
      );
    },
  );
}

String? enrollmentFolio(Object? value) {
  if (value is! Map) return null;
  return value['codigo']?.toString();
}

String enrollmentStatus(Object? value) => switch (value) {
  'reservada' || 'reservado' => 'Reservado',
  'participando' => 'Participando',
  'por_asistir' => 'Por asistir',
  'cursando' => 'Cursando',
  'asistido' => 'Asistido',
  'terminado' => 'Terminado',
  'cancelada' => 'Cancelada',
  'ausente' => 'Ausente',
  _ => 'Inscripción registrada',
};

class MyEnrollmentsPage extends StatefulWidget {
  const MyEnrollmentsPage({super.key});

  @override
  State<MyEnrollmentsPage> createState() => _MyEnrollmentsPageState();
}

class _MyEnrollmentsPageState extends State<MyEnrollmentsPage> {
  late Future<Map<String, dynamic>> _data = PortalApi.myEnrollments();

  @override
  Widget build(BuildContext context) {
    return PortalScaffold(
      title: 'Mis inscripciones',
      showDataNotice: false,
      child: FutureBuilder<Map<String, dynamic>>(
        future: _data,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snapshot.hasError) {
            return errorPanel(errorText(snapshot.error!),
                () => setState(() => _data = PortalApi.myEnrollments()));
          }

          final data = snapshot.requireData;
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Align(
                alignment: Alignment.centerRight,
                child: OutlinedButton(
                  onPressed: () => Navigator.push(context, MaterialPageRoute(
                    builder: (_) => const MyFoliosPage(),
                  )),
                  child: const Text('Mis folios'),
                ),
              ),
              for (final (key, label) in [
                ('eventos', 'Eventos'),
                ('actividades', 'Actividades'),
              ]) ...[
                heading(label),
                const SizedBox(height: 8),
                if (records(data[key]).isEmpty)
                  muted('Aún no tienes inscripciones en esta sección.'),
                for (final entry in records(data[key]))
                  _entryTile(context, entry),
                const SizedBox(height: 20),
              ],
            ],
          );
        },
      ),
    );
  }

  bool _busy = false;

  Future<void> _manage(Map<String, dynamic> entry, {required bool change}) async {
    final id = entry['actividad_id'];
    if (_busy || id == null) return;
    setState(() => _busy = true);
    try {
      if (change) {
        final options = await PortalApi.enrollmentOptions(id);
        if (!mounted) return;
        final list = entry['lista_asignada'];
        final selection = await enrollmentSelection(context, options,
            currentList: list is Map ? list : const {});
        if (selection == null || !mounted) return;
        await PortalApi.adminRequest('/actividades/$id/mi-inscripcion/lista/',
            method: 'PATCH', data: selection);
      } else {
        final confirmed = await showDialog<bool>(
          context: context,
          builder: (ctx) => AlertDialog(
            title: const Text('¿Cancelar tu reservación?'),
            content: const Text('Liberarás tu lugar sin recibir penalización de -195 XP. '
                'Si esta actividad pertenece a un Evento Padre, tu inscripción al Evento Padre seguirá activa. '
                'Podrás volver a reservar antes del inicio si aún hay cupo.'),
            actions: [
              TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Volver')),
              FilledButton(onPressed: () => Navigator.pop(ctx, true),
                  child: const Text('Cancelar reservación')),
            ],
          ),
        );
        if (confirmed != true || !mounted) return;
        await PortalApi.adminRequest('/actividades/$id/cancelar-inscripcion/', method: 'POST');
      }
      if (!mounted) return;
      notice(context, change ? 'Horario actualizado.' : 'Reservación cancelada.');
      setState(() => _data = PortalApi.myEnrollments());
    } catch (error) {
      if (!mounted) return;
      final code = error is PortalRequestError ? error.code : null;
      final started = const {'cambio_lista_bloqueado_tras_inicio', 'cancelacion_bloqueada_tras_inicio'}.contains(code);
      notice(context, started
          ? 'La actividad ya comenzó. Consulta a tu instructor con tu folio.'
          : errorText(error));
      if (started) setState(() => _data = PortalApi.myEnrollments());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _entryTile(BuildContext context, Map<String, dynamic> entry) {
    final code = enrollmentFolio(entry['folio']);
    final date = DateTime.tryParse('${entry['fecha_inicio']}')?.toLocal();
    final list = entry['lista_asignada'];
    final id = entry['actividad_id'];
    final isCourse = PortalApi.apiType(entry['tipo']) == 'curso';
    final details = [
      if (entry['tipo'] != null) '${entry['tipo']}',
      enrollmentStatus(entry['estado_inscripcion']),
      if (date != null)
        '${MaterialLocalizations.of(context).formatShortDate(date)} · ${TimeOfDay.fromDateTime(date).format(context)}',
      if (list is Map && list['etiqueta'] != null) '${list['etiqueta']}',
      if (code != null) code,
    ];
    return Card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          ListTile(
            title: Text('${entry['titulo']}'),
            subtitle: Text(details.join('\n')),
            trailing: code == null ? null : IconButton(
              tooltip: 'Copiar folio',
              icon: const Icon(Icons.copy),
              onPressed: () async {
                await Clipboard.setData(ClipboardData(text: code));
                if (context.mounted) notice(context, 'Folio copiado.');
              },
            ),
          ),
          if (id != null && !isCourse)
            Wrap(
              children: [
                if (entry['puede_cambiar_lista'] == true)
                  TextButton(onPressed: _busy ? null : () => _manage(entry, change: true),
                      child: const Text('Cambiar horario / lista')),
                if (entry['puede_cancelar'] == true)
                  TextButton(onPressed: _busy ? null : () => _manage(entry, change: false),
                      child: const Text('Cancelar reservación')),
                if (entry['puede_hacer_checkin'] == true)
                  FilledButton(
                    onPressed: _busy ? null : () async {
                      await Navigator.push(context, MaterialPageRoute(
                        builder: (_) => CheckinPage(id: id, initial: entry),
                      ));
                      if (mounted) setState(() => _data = PortalApi.myEnrollments());
                    },
                    child: const Text('Registrar asistencia (Check-in)'),
                  ),
              ],
            ),
        ],
      ),
    );
  }
}
