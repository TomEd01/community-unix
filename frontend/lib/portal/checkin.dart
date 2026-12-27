import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:geolocator/geolocator.dart';

import 'api.dart';
import 'folios.dart';
import 'ui.dart';

class CheckinPage extends StatefulWidget {
  const CheckinPage({super.key, required this.id, required this.initial});

  final Object id;
  final Map<String, dynamic> initial;

  @override
  State<CheckinPage> createState() => _CheckinPageState();
}

class _CheckinPageState extends State<CheckinPage> {
  final _pin = TextEditingController();
  bool _busy = false;
  bool _pinValidated = false;
  bool _confirmed = false;
  bool _closed = false;
  int _pinRemaining = 3;
  int _gpsRemaining = 3;
  String? _message;
  Object? _distance;

  @override
  void initState() {
    super.initState();
    _pinValidated = widget.initial['pin_validado_at'] != null;
    _pinRemaining = widget.initial['intentos_pin_restantes'] as int? ?? 3;
    _gpsRemaining = widget.initial['intentos_gps_restantes'] as int? ?? 3;
    if (_pinValidated && _gpsRemaining == 3) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _locate();
      });
    }
  }

  @override
  void dispose() {
    _pin.dispose();
    super.dispose();
  }

  void _update(Map result) {
    _pinRemaining = result['intentos_pin_restantes'] as int? ?? _pinRemaining;
    _gpsRemaining = result['intentos_gps_restantes'] as int? ?? _gpsRemaining;
    _confirmed = result['asistencia_confirmada'] == true;
    _distance = result['distancia_metros'] ?? _distance;
  }

  Future<void> _run(Future<void> Function() action) async {
    if (_busy || _closed || _confirmed) return;
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      await action();
    } on PortalRequestError catch (error) {
      if (!mounted) return;
      _update(error.payload);
      if (error.code == 'pin_no_validado') _pinValidated = false;
      _closed = error.code == 'ventana_checkin_cerrada';
      final radio = error.payload['radio_geocerca_m'];
      _message = error.status == 429
          ? 'Demasiados intentos en poco tiempo. Espera unos minutos o acércate al instructor.'
          : _gpsRemaining == 0 || _pinRemaining == 0
              ? 'Agotaste los intentos automáticos. No hay penalización automática por este fallo. '
                  'Solicita revisión manual al instructor dentro de las 24 h posteriores al cierre.'
              : _distance != null && radio != null
                  ? 'Estás a $_distance m. El radio permitido es de $radio m. Acércate a la sede y vuelve a intentarlo.'
                  : errorText(error);
    } catch (error) {
      if (mounted) _message = errorText(error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _validate() => _run(() async {
    final result = await PortalApi.adminRequest(
      '/actividades/${widget.id}/checkin/pin/',
      method: 'POST', data: {'pin': _pin.text},
    ) as Map;
    if (!mounted) return;
    _update(result);
    setState(() => _pinValidated = result['pin_validado'] == true);
    if (_pinValidated && !_confirmed && _gpsRemaining == 3) await _sendLocation();
  });

  Future<void> _locate() => _run(_sendLocation);

  Future<void> _sendLocation() async {
    final Position position;
    try {
      if (!kIsWeb && !await Geolocator.isLocationServiceEnabled()) {
        _message = 'Activa la ubicación del dispositivo y vuelve a intentarlo.';
        return;
      }
      var permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }
      if (permission == LocationPermission.denied ||
          permission == LocationPermission.deniedForever) {
        _message = 'Permite el acceso a la ubicación en los ajustes del dispositivo o navegador.';
        return;
      }
      position = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.high, timeLimit: Duration(seconds: 20),
        ),
      );
    } catch (_) {
      _message = 'No se pudo obtener tu ubicación. Revisa el permiso y la señal.';
      return;
    }
    if (!mounted || !position.latitude.isFinite || !position.longitude.isFinite) return;
    final result = await PortalApi.adminRequest(
      '/actividades/${widget.id}/checkin/gps/', method: 'POST',
      data: {'latitud': position.latitude, 'longitud': position.longitude},
    ) as Map;
    if (mounted) _update(result);
  }

  @override
  Widget build(BuildContext context) {
    return PortalScaffold(
      title: 'Registrar asistencia',
      showDataNotice: false,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          heading(_confirmed ? '¡Asistencia confirmada!' : '1. PIN  →  2. Ubicación GPS'),
          const SizedBox(height: 16),
          if (_confirmed) ...[
            if (_distance != null) Text('Distancia registrada: $_distance m'),
            TextButton(
              onPressed: () => Navigator.push(context, MaterialPageRoute(
                builder: (_) => const MyFoliosPage(),
              )),
              child: const Text('Ver mis folios'),
            ),
          ] else if (!_pinValidated) ...[
            Text('Paso 1 de 2 · $_pinRemaining de 3 intentos disponibles'),
            TextField(
              controller: _pin, enabled: !_busy && !_closed && _pinRemaining > 0,
              keyboardType: TextInputType.number, maxLength: 6,
              inputFormatters: [FilteringTextInputFormatter.digitsOnly],
              onChanged: (_) => setState(() {}),
              decoration: const InputDecoration(labelText: 'PIN de seis dígitos'),
            ),
            FilledButton(
              onPressed: _busy || _closed || _pinRemaining == 0 || _pin.text.length != 6
                  ? null : _validate,
              child: const Text('Validar PIN'),
            ),
          ] else ...[
            Text('Paso 2 de 2 · $_gpsRemaining de 3 intentos GPS disponibles'),
            FilledButton(
              onPressed: _busy || _closed || _gpsRemaining == 0 ? null : _locate,
              child: Text(_gpsRemaining == 3
                  ? 'Activar ubicación / Reintentar permiso'
                  : 'Volver a validar ubicación'),
            ),
          ],
          if (_busy) const LinearProgressIndicator(),
          if (_message != null)
            Padding(padding: const EdgeInsets.only(top: 12), child: Text(_message!)),
        ],
      ),
    );
  }
}
