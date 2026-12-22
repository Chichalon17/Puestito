import 'package:flutter/material.dart';

import '../api.dart';
import '../main.dart';
import 'conectar.dart';
import 'pedidos.dart';

/// PIN de barra (el mismo de la pantalla web de barra en El Puestito).
class PantallaPin extends StatefulWidget {
  final Api api;
  const PantallaPin({super.key, required this.api});

  @override
  State<PantallaPin> createState() => _PantallaPinState();
}

class _PantallaPinState extends State<PantallaPin> {
  String _pin = '';
  String? _error;
  bool _cargando = false;

  void _tecla(String t) {
    if (_cargando) return;
    setState(() {
      _error = null;
      if (t == '<') {
        if (_pin.isNotEmpty) _pin = _pin.substring(0, _pin.length - 1);
      } else if (_pin.length < 8) {
        _pin += t;
      }
    });
  }

  Future<void> _entrar() async {
    if (_pin.isEmpty) return;
    setState(() {
      _cargando = true;
      _error = null;
    });
    try {
      final destino = await widget.api.login(_pin);
      await widget.api.guardarSesion(_pin, destino);
      if (!mounted) return;
      Navigator.of(context).pushAndRemoveUntil(
          MaterialPageRoute(builder: (_) => PantallaPedidos(api: widget.api)), (_) => false);
    } on ApiError catch (e) {
      setState(() => _error = e.mensaje);
    } catch (_) {
      setState(() => _error =
          'No se pudo conectar con la PC. Revisa que El Puestito este abierto y que el celular este en el mismo Wi-Fi.');
    } finally {
      if (mounted) {
        setState(() {
          _cargando = false;
          _pin = _error == null ? _pin : '';
        });
      }
    }
  }

  Widget _boton(String t) {
    return Padding(
      padding: const EdgeInsets.all(6),
      child: SizedBox(
        width: 78,
        height: 78,
        child: FilledButton.tonal(
          style: FilledButton.styleFrom(shape: const CircleBorder()),
          onPressed: () => t == 'OK' ? _entrar() : _tecla(t),
          child: t == '<'
              ? const Icon(Icons.backspace_outlined)
              : t == 'OK'
                  ? const Icon(Icons.check, size: 32)
                  : Text(t, style: const TextStyle(fontSize: 28)),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final filas = [
      ['1', '2', '3'],
      ['4', '5', '6'],
      ['7', '8', '9'],
      ['<', '0', 'OK'],
    ];
    return Scaffold(
      appBar: AppBar(
        actions: [
          IconButton(
            tooltip: 'Cambiar PC (QR)',
            icon: const Icon(Icons.qr_code_scanner),
            onPressed: () => Navigator.of(context).pushAndRemoveUntil(
                MaterialPageRoute(builder: (_) => PantallaConectar(api: widget.api)),
                (_) => false),
          ),
        ],
      ),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.local_bar, size: 56, color: colorMarca),
                const SizedBox(height: 8),
                const Text('PIN de barra',
                    style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold)),
                const SizedBox(height: 16),
                Text(_pin.isEmpty ? '- - - -' : '●' * _pin.length,
                    style: const TextStyle(fontSize: 32, letterSpacing: 6)),
                SizedBox(
                  height: 60,
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 8),
                    child: _cargando
                        ? const Center(child: CircularProgressIndicator())
                        : Text(_error ?? '',
                            textAlign: TextAlign.center,
                            style: const TextStyle(color: Colors.redAccent)),
                  ),
                ),
                for (final fila in filas)
                  Row(mainAxisSize: MainAxisSize.min, children: fila.map(_boton).toList()),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
