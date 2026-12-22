import 'package:flutter/material.dart';
import '../services/api_service.dart';
import '../services/session_service.dart';

/// Un solo PIN para entrar. Según el PIN, la app abre:
///  - el mapa de mesas (PIN personal del mesero),
///  - los pedidos de cocina (PIN de cocina) o
///  - los pedidos de barra (PIN de barra).
class LoginMeseroScreen extends StatefulWidget {
  const LoginMeseroScreen({super.key});

  @override
  State<LoginMeseroScreen> createState() => _LoginMeseroScreenState();
}

class _LoginMeseroScreenState extends State<LoginMeseroScreen> {
  static const _largo = 4;
  final ApiService _api = ApiService();
  String _pin = '';
  String? _error;
  bool _enviando = false;
  bool _sinServidor = false;

  @override
  void initState() {
    super.initState();
    _revisarServidor();
  }

  Future<void> _revisarServidor() async {
    final url = await _api.getServerUrl();
    if (mounted) setState(() => _sinServidor = url == null);
  }

  Future<void> _escanearQR() async {
    await Navigator.of(context).pushNamed('/scanner');
    if (mounted) _revisarServidor();
  }

  void _tecla(String t) {
    if (_enviando) return;
    setState(() {
      _error = null;
      if (t == '<') {
        if (_pin.isNotEmpty) _pin = _pin.substring(0, _pin.length - 1);
      } else if (_pin.length < _largo) {
        _pin += t;
      }
    });
    if (_pin.length == _largo) _entrar();
  }

  Future<void> _entrar() async {
    setState(() => _enviando = true);
    final r = await _api.loginApp(_pin);
    if (!mounted) return;
    if (r['ok'] != true) {
      setState(() {
        _enviando = false;
        _error = (r['error'] ?? 'PIN incorrecto').toString();
        _pin = '';
      });
      return;
    }

    final nav = Navigator.of(context);
    if (r['tipo'] == 'kds') {
      await SessionService.guardarKds(_pin, r['destino'].toString());
      if (!mounted) return;
      nav.pushNamedAndRemoveUntil('/kds', (_) => false);
      return;
    }

    final nombre = r['nombre'].toString();
    await SessionService.guardar(r['id'].toString(), nombre);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Hola, $nombre')));
    // Si se llegó aquí desde el carrito (sesión vencida), se regresa a él;
    // si no, se abre el mapa de mesas.
    if (nav.canPop()) {
      nav.pop();
    } else {
      nav.pushReplacementNamed('/');
    }
  }

  Widget _boton(String t) {
    return Padding(
      padding: const EdgeInsets.all(7),
      child: SizedBox(
        width: 78,
        height: 78,
        child: t.isEmpty
            ? const SizedBox()
            : FilledButton.tonal(
                style: FilledButton.styleFrom(shape: const CircleBorder()),
                onPressed: () => _tecla(t),
                child: t == '<'
                    ? const Icon(Icons.backspace_outlined)
                    : Text(t, style: const TextStyle(fontSize: 28)),
              ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    const filas = [
      ['1', '2', '3'],
      ['4', '5', '6'],
      ['7', '8', '9'],
      ['', '0', '<'],
    ];
    return Scaffold(
      appBar: AppBar(
        title: const Text('El Puestito'),
        actions: [
          IconButton(
            icon: const Icon(Icons.qr_code),
            tooltip: 'Escanear QR del servidor',
            onPressed: _escanearQR,
          ),
        ],
      ),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(vertical: 16),
            child: _sinServidor ? _conectar() : _teclado(filas),
          ),
        ),
      ),
    );
  }

  Widget _conectar() {
    return Padding(
      padding: const EdgeInsets.all(32),
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        const Icon(Icons.qr_code_scanner, size: 64, color: Colors.orange),
        const SizedBox(height: 16),
        const Text('Conecta con la PC',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
        const SizedBox(height: 8),
        const Text('Escanea el QR de conexión que aparece en el programa de la PC.',
            textAlign: TextAlign.center, style: TextStyle(fontSize: 15, color: Colors.black54)),
        const SizedBox(height: 24),
        FilledButton.icon(
          onPressed: _escanearQR,
          icon: const Icon(Icons.qr_code),
          label: const Text('Escanear QR'),
        ),
      ]),
    );
  }

  Widget _teclado(List<List<String>> filas) {
    return Column(mainAxisSize: MainAxisSize.min, children: [
      const Icon(Icons.lock_outline, size: 48, color: Colors.orange),
      const SizedBox(height: 8),
      const Text('Ingresa tu PIN', style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold)),
      const SizedBox(height: 4),
      const Text('Meseros: tu PIN personal · Cocina y barra: su PIN',
          textAlign: TextAlign.center, style: TextStyle(color: Colors.black54)),
      const SizedBox(height: 18),
      Row(
        mainAxisSize: MainAxisSize.min,
        children: List.generate(
          _largo,
          (i) => Container(
            margin: const EdgeInsets.symmetric(horizontal: 8),
            width: 18,
            height: 18,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: i < _pin.length ? Colors.orange : Colors.transparent,
              border: Border.all(color: Colors.orange, width: 2),
            ),
          ),
        ),
      ),
      SizedBox(
        height: 56,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 10),
          child: _enviando
              ? const Center(child: CircularProgressIndicator())
              : Text(_error ?? '',
                  textAlign: TextAlign.center, style: const TextStyle(color: Colors.red)),
        ),
      ),
      for (final fila in filas)
        Row(mainAxisSize: MainAxisSize.min, children: fila.map(_boton).toList()),
    ]);
  }
}
