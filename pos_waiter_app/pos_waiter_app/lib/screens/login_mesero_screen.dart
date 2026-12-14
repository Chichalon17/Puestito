import 'package:flutter/material.dart';
import '../services/api_service.dart';
import '../services/session_service.dart';

/// El mesero elige su nombre y pone su PIN personal.
/// Así cada orden queda registrada con quien la tomó.
class LoginMeseroScreen extends StatefulWidget {
  const LoginMeseroScreen({super.key});

  @override
  State<LoginMeseroScreen> createState() => _LoginMeseroScreenState();
}

class _LoginMeseroScreenState extends State<LoginMeseroScreen> {
  final ApiService _api = ApiService();
  List<Map<String, String>>? _meseros;
  bool _cargando = true;
  bool _sinServidor = false;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    setState(() {
      _cargando = true;
      _sinServidor = false;
    });
    final url = await _api.getServerUrl();
    if (url == null) {
      if (!mounted) return;
      setState(() {
        _cargando = false;
        _sinServidor = true;
        _meseros = null;
      });
      return;
    }
    final lista = await _api.getMeseros();
    if (!mounted) return;
    setState(() {
      _meseros = lista;
      _cargando = false;
    });
  }

  Future<void> _escanearQR() async {
    await Navigator.of(context).pushNamed('/scanner');
    if (mounted) _cargar();
  }

  Future<void> _pedirPin(Map<String, String> mesero) async {
    final resultado = await showDialog<Map<String, dynamic>>(
      context: context,
      barrierDismissible: true,
      builder: (ctx) => _PinDialog(api: _api, mesero: mesero),
    );
    if (resultado == null || resultado['ok'] != true) return;

    await SessionService.guardar(resultado['id'] as String, resultado['nombre'] as String);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text('Hola, ${resultado['nombre']}')),
    );
    // Si se llegó aquí desde el carrito (sesión vencida), se regresa a él;
    // si no, se abre el mapa de mesas.
    final nav = Navigator.of(context);
    if (nav.canPop()) {
      nav.pop();
    } else {
      nav.pushReplacementNamed('/');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('¿Quién atiende?'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: 'Actualizar',
            onPressed: _cargar,
          ),
          IconButton(
            icon: const Icon(Icons.qr_code),
            tooltip: 'Escanear QR del servidor',
            onPressed: _escanearQR,
          ),
        ],
      ),
      body: _contenido(),
    );
  }

  Widget _mensaje(IconData icono, String titulo, String detalle, {Widget? boton}) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icono, size: 64, color: Colors.orange),
            const SizedBox(height: 16),
            Text(titulo, textAlign: TextAlign.center, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            Text(detalle, textAlign: TextAlign.center, style: const TextStyle(fontSize: 15, color: Colors.black54)),
            if (boton != null) ...[const SizedBox(height: 24), boton],
          ],
        ),
      ),
    );
  }

  Widget _contenido() {
    if (_cargando) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_sinServidor) {
      return _mensaje(
        Icons.qr_code_scanner,
        'Conecta con la PC',
        'Escanea el QR de conexión que aparece en el programa de la PC.',
        boton: FilledButton.icon(
          onPressed: _escanearQR,
          icon: const Icon(Icons.qr_code),
          label: const Text('Escanear QR'),
        ),
      );
    }
    if (_meseros == null) {
      return _mensaje(
        Icons.wifi_off,
        'Sin conexión',
        'No se pudo conectar con la PC. Revisa que el programa esté abierto y que el celular esté en la misma red Wi‑Fi.',
        boton: FilledButton.icon(
          onPressed: _cargar,
          icon: const Icon(Icons.refresh),
          label: const Text('Reintentar'),
        ),
      );
    }
    if (_meseros!.isEmpty) {
      return _mensaje(
        Icons.person_off,
        'No hay meseros con PIN',
        'En la PC entra a Administración → Empleados → Editar, y asigna un "PIN Mesero" de 4 dígitos.',
        boton: FilledButton.icon(
          onPressed: _cargar,
          icon: const Icon(Icons.refresh),
          label: const Text('Actualizar'),
        ),
      );
    }
    return RefreshIndicator(
      onRefresh: _cargar,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _meseros!.length,
        separatorBuilder: (_, __) => const SizedBox(height: 10),
        itemBuilder: (ctx, i) {
          final m = _meseros![i];
          final nombre = m['nombre'] ?? '';
          return Card(
            elevation: 1,
            child: ListTile(
              contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              leading: CircleAvatar(
                backgroundColor: Colors.orange.shade100,
                child: Text(
                  nombre.isNotEmpty ? nombre[0].toUpperCase() : '?',
                  style: const TextStyle(fontWeight: FontWeight.bold, color: Colors.deepOrange),
                ),
              ),
              title: Text(nombre, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w600)),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => _pedirPin(m),
            ),
          );
        },
      ),
    );
  }
}

class _PinDialog extends StatefulWidget {
  final ApiService api;
  final Map<String, String> mesero;
  const _PinDialog({required this.api, required this.mesero});

  @override
  State<_PinDialog> createState() => _PinDialogState();
}

class _PinDialogState extends State<_PinDialog> {
  final TextEditingController _ctrl = TextEditingController();
  bool _enviando = false;
  String? _error;

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  Future<void> _entrar() async {
    final pin = _ctrl.text.trim();
    if (pin.length != 4) {
      setState(() => _error = 'El PIN tiene 4 dígitos');
      return;
    }
    setState(() {
      _enviando = true;
      _error = null;
    });
    final r = await widget.api.loginMesero(widget.mesero['id']!, pin);
    if (!mounted) return;
    if (r['ok'] == true) {
      Navigator.of(context).pop(r);
    } else {
      setState(() {
        _enviando = false;
        _error = r['error']?.toString() ?? 'PIN incorrecto';
        _ctrl.clear();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(widget.mesero['nombre'] ?? ''),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Text('Escribe tu PIN personal'),
          const SizedBox(height: 12),
          TextField(
            controller: _ctrl,
            autofocus: true,
            obscureText: true,
            keyboardType: TextInputType.number,
            maxLength: 4,
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 28, letterSpacing: 12),
            decoration: InputDecoration(
              counterText: '',
              border: const OutlineInputBorder(),
              errorText: _error,
            ),
            onChanged: (v) {
              if (v.length == 4 && !_enviando) _entrar();
            },
            onSubmitted: (_) => _entrar(),
          ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: _enviando ? null : () => Navigator.of(context).pop(),
          child: const Text('Cancelar'),
        ),
        FilledButton(
          onPressed: _enviando ? null : _entrar,
          child: _enviando
              ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
              : const Text('Entrar'),
        ),
      ],
    );
  }
}
