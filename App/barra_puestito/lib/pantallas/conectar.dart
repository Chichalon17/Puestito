import 'package:flutter/material.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../api.dart';
import '../main.dart';
import 'pin.dart';

/// Primera vez: escanear el QR de El Puestito (o escribir la direccion).
class PantallaConectar extends StatefulWidget {
  final Api api;
  const PantallaConectar({super.key, required this.api});

  @override
  State<PantallaConectar> createState() => _PantallaConectarState();
}

class _PantallaConectarState extends State<PantallaConectar> {
  final _manual = TextEditingController();

  @override
  void initState() {
    super.initState();
    _manual.text = widget.api.servidor ?? '';
  }

  Future<void> _usar(String url) async {
    await widget.api.guardarServidor(url);
    if (!mounted) return;
    Navigator.of(context).pushAndRemoveUntil(
        MaterialPageRoute(builder: (_) => PantallaPin(api: widget.api)), (_) => false);
  }

  Future<void> _escanear() async {
    final url = await Navigator.of(context)
        .push<String>(MaterialPageRoute(builder: (_) => const _Escaner()));
    if (url != null) await _usar(url);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(28),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.local_bar, size: 80, color: colorMarca),
                const SizedBox(height: 12),
                const Text('Barra Puestito',
                    style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                const Text(
                  'Abre El Puestito en la PC, genera el QR y escanealo.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Colors.white70, fontSize: 16),
                ),
                const SizedBox(height: 28),
                SizedBox(
                  width: double.infinity,
                  height: 56,
                  child: FilledButton.icon(
                    onPressed: _escanear,
                    icon: const Icon(Icons.qr_code_scanner),
                    label: const Text('Escanear QR', style: TextStyle(fontSize: 18)),
                  ),
                ),
                const SizedBox(height: 28),
                const Text('o escribe la direccion:', style: TextStyle(color: Colors.white54)),
                const SizedBox(height: 8),
                TextField(
                  controller: _manual,
                  keyboardType: TextInputType.url,
                  decoration: const InputDecoration(
                    hintText: 'http://192.168.0.31:5000',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton(
                    onPressed: () {
                      if (_manual.text.trim().isNotEmpty) _usar(_manual.text);
                    },
                    child: const Text('Conectar'),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _Escaner extends StatefulWidget {
  const _Escaner();

  @override
  State<_Escaner> createState() => _EscanerState();
}

class _EscanerState extends State<_Escaner> {
  final _control = MobileScannerController();
  bool _listo = false;

  @override
  void dispose() {
    _control.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Escanear QR de El Puestito')),
      body: MobileScanner(
        controller: _control,
        onDetect: (captura) {
          if (_listo) return;
          final valor = captura.barcodes.firstOrNull?.rawValue;
          if (valor == null) return;
          if (valor.startsWith('http')) {
            _listo = true;
            Navigator.of(context).pop(valor);
          } else {
            ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(content: Text('Ese QR no es el de El Puestito')));
          }
        },
      ),
    );
  }
}
