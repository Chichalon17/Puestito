import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'package:flutter/material.dart';
import 'package:flutter_ringtone_player/flutter_ringtone_player.dart';
import 'package:socket_io_client/socket_io_client.dart' as io;
import 'package:vibration/vibration.dart';
import 'package:wakelock_plus/wakelock_plus.dart';

import '../services/api_service.dart';
import '../services/session_service.dart';

const colorFondo = Color(0xFF15161A);
const colorTarjeta = Color(0xFF22242B);
const colorMarca = Color(0xFFE67E22);

/// Llamadas al servidor para cocina/barra (API key + PIN de cocina o barra).
class _KdsApi {
  String servidor = '';
  String apiKey = '';
  String pin = '';
  String destino = 'barra';

  Future<bool> cargar() async {
    final api = ApiService();
    final s = await SessionService.getKds();
    final url = await api.getServerUrl();
    if (s == null || url == null) return false;
    servidor = url.endsWith('/') ? url.substring(0, url.length - 1) : url;
    apiKey = await api.getApiKey();
    pin = s.pin;
    destino = s.destino;
    return true;
  }

  Map<String, String> get _headers =>
      {'Content-Type': 'application/json', 'X-API-KEY': apiKey, 'X-KDS-PIN': pin};

  Future<List<Map<String, dynamic>>> ordenes() async {
    final r = await http
        .get(Uri.parse('$servidor/api/app-kds/orders'), headers: _headers)
        .timeout(const Duration(seconds: 8));
    if (r.statusCode == 401) throw _SesionInvalida();
    if (r.statusCode != 200) throw Exception('Error ${r.statusCode}');
    final d = jsonDecode(r.body);
    final lista = (d is Map ? d['ordenes'] as List? : null) ?? [];
    return lista.map((e) => Map<String, dynamic>.from(e as Map)).toList();
  }

  Future<void> marcarListo(String mesa) async {
    final r = await http
        .post(Uri.parse('$servidor/api/app-kds/complete'),
            headers: _headers, body: jsonEncode({'mesa_key': mesa}))
        .timeout(const Duration(seconds: 8));
    if (r.statusCode == 401) throw _SesionInvalida();
    if (r.statusCode != 200) throw Exception('No se pudo marcar');
  }
}

class _SesionInvalida implements Exception {}

/// Pedidos de barra en vivo. Cada tarjeta es una mesa con sus bebidas pendientes.
class KdsScreen extends StatelessWidget {
  const KdsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Theme(
      data: ThemeData(
        brightness: Brightness.dark,
        scaffoldBackgroundColor: colorFondo,
        colorScheme: ColorScheme.fromSeed(seedColor: colorMarca, brightness: Brightness.dark),
        appBarTheme: const AppBarTheme(backgroundColor: colorFondo, elevation: 0),
        useMaterial3: true,
      ),
      child: const _PantallaPedidos(),
    );
  }
}

class _PantallaPedidos extends StatefulWidget {
  const _PantallaPedidos();

  @override
  State<_PantallaPedidos> createState() => _PantallaPedidosState();
}

class _PantallaPedidosState extends State<_PantallaPedidos> {
  List<Map<String, dynamic>> _ordenes = [];
  final Set<dynamic> _vistos = {};
  bool _primeraCarga = true;
  bool _conectado = false;
  String? _error;
  io.Socket? _socket;
  Timer? _respaldo;
  Timer? _reloj;
  bool _cargando = false;
  final Set<String> _enviando = {};

  final api = _KdsApi();

  @override
  void initState() {
    super.initState();
    _iniciar();
  }

  Future<void> _iniciar() async {
    if (!await api.cargar()) {
      _irALogin();
      return;
    }
    if (mounted) setState(() {});
    WakelockPlus.enable().catchError((_) {});
    _conectarSocket();
    _cargar();
    // Respaldo por si se pierde un aviso del socket
    _respaldo = Timer.periodic(const Duration(seconds: 15), (_) => _cargar());
    // Refresca los minutos de espera
    _reloj = Timer.periodic(const Duration(seconds: 30), (_) {
      if (mounted) setState(() {});
    });
  }

  @override
  void dispose() {
    _respaldo?.cancel();
    _reloj?.cancel();
    _socket?.dispose();
    WakelockPlus.disable().catchError((_) {});
    super.dispose();
  }

  void _conectarSocket() {
    try {
      _socket = io.io(api.servidor, <String, dynamic>{
        'transports': ['websocket'],
        'autoConnect': true,
        'forceNew': true,
        'query': {'api_key': api.apiKey, 'kds': api.destino},
      });
      _socket!.onConnect((_) {
        if (mounted) setState(() => _conectado = true);
        _cargar();
      });
      _socket!.onDisconnect((_) {
        if (mounted) setState(() => _conectado = false);
      });
      _socket!.on('kds_update', (data) {
        final d = data is Map ? data['destino'] : null;
        if (d == null || d == 'all' || d == api.destino) _cargar();
      });
      _socket!.on('kds_message_alert', (data) {
        if (data is! Map) return;
        final d = data['destino'];
        if (d != 'all' && d != api.destino) return;
        _avisar();
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          duration: const Duration(seconds: 8),
          backgroundColor: colorMarca,
          content: Text('Mesa ${data['mesa_key']}: ${data['mensaje']}',
              style: const TextStyle(fontSize: 18, color: Colors.white)),
        ));
      });
    } catch (_) {
      // Si el socket falla seguimos con la consulta cada 15 s
    }
  }

  Future<void> _cargar() async {
    if (_cargando) return;
    _cargando = true;
    try {
      final ordenes = await api.ordenes();
      final ids = <dynamic>{
        for (final o in ordenes)
          for (final i in (o['items'] as List? ?? [])) (i as Map)['id_detalle']
      };
      final nuevos = ids.difference(_vistos);
      if (!_primeraCarga && nuevos.isNotEmpty) _avisar();
      _vistos
        ..clear()
        ..addAll(ids);
      _primeraCarga = false;
      if (mounted) {
        setState(() {
          _ordenes = ordenes;
          _error = null;
        });
      }
    } on _SesionInvalida {
      await SessionService.cerrarKds();
      _irALogin();
    } catch (_) {
      if (mounted) {
        setState(() => _error =
            'Sin conexion con la PC. Revisa que El Puestito este abierto y el Wi-Fi.');
      }
    } finally {
      _cargando = false;
    }
  }

  Future<void> _avisar() async {
    try {
      FlutterRingtonePlayer().playNotification();
    } catch (_) {}
    try {
      if (await Vibration.hasVibrator() == true) {
        Vibration.vibrate(pattern: [0, 400, 200, 400]);
      }
    } catch (_) {}
  }

  Future<void> _listo(String mesa) async {
    setState(() => _enviando.add(mesa));
    try {
      await api.marcarListo(mesa);
      if (mounted) {
        setState(() => _ordenes.removeWhere((o) => o['numero_mesa'].toString() == mesa));
      }
      _cargar();
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('No se pudo marcar como listo. Intenta otra vez.')));
      }
    } finally {
      if (mounted) setState(() => _enviando.remove(mesa));
    }
  }

  void _irALogin() {
    if (!mounted) return;
    Navigator.of(context).pushNamedAndRemoveUntil('/login', (_) => false);
  }

  void _menu(String opcion) async {
    if (opcion == 'pin') {
      await SessionService.cerrarKds();
      _irALogin();
    } else if (opcion == 'qr') {
      await Navigator.of(context).pushNamed('/scanner');
      if (!mounted) return;
      _socket?.dispose();
      await api.cargar();
      _conectarSocket();
      _cargar();
    }
  }

  @override
  Widget build(BuildContext context) {
    final titulo = api.destino == 'cocina' ? 'Cocina' : 'Barra';
    return Scaffold(
      appBar: AppBar(
        title: Row(children: [
          const Icon(Icons.local_bar, color: colorMarca),
          const SizedBox(width: 8),
          Text('$titulo · ${_ordenes.length} pendiente${_ordenes.length == 1 ? '' : 's'}'),
        ]),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 4),
            child: Icon(Icons.circle,
                size: 14, color: _conectado && _error == null ? Colors.greenAccent : Colors.redAccent),
          ),
          IconButton(icon: const Icon(Icons.refresh), onPressed: _cargar),
          PopupMenuButton<String>(
            onSelected: _menu,
            itemBuilder: (_) => const [
              PopupMenuItem(value: 'pin', child: Text('Cerrar sesión (cambiar PIN)')),
              PopupMenuItem(value: 'qr', child: Text('Cambiar PC (escanear QR)')),
            ],
          ),
        ],
      ),
      body: Column(
        children: [
          if (_error != null)
            Container(
              width: double.infinity,
              color: Colors.red.shade800,
              padding: const EdgeInsets.all(10),
              child: Text(_error!, textAlign: TextAlign.center),
            ),
          Expanded(child: _ordenes.isEmpty ? _vacio() : _lista()),
        ],
      ),
    );
  }

  Widget _vacio() {
    return RefreshIndicator(
      onRefresh: _cargar,
      child: ListView(children: const [
        SizedBox(height: 160),
        Icon(Icons.local_drink, size: 72, color: Colors.white24),
        SizedBox(height: 12),
        Center(
            child: Text('Todo tranquilo por aqui',
                style: TextStyle(fontSize: 22, color: Colors.white54))),
        SizedBox(height: 4),
        Center(child: Text('Esperando pedidos...', style: TextStyle(color: Colors.white38))),
      ]),
    );
  }

  Widget _lista() {
    return RefreshIndicator(
      onRefresh: _cargar,
      child: LayoutBuilder(builder: (context, c) {
        final columnas = (c.maxWidth / 380).floor().clamp(1, 4);
        if (columnas == 1) {
          return ListView(
            padding: const EdgeInsets.all(10),
            children: _ordenes.map(_tarjeta).toList(),
          );
        }
        final ancho = (c.maxWidth - 20) / columnas;
        return ListView(
          padding: const EdgeInsets.all(10),
          children: [
            Wrap(
              children: _ordenes
                  .map((o) => SizedBox(width: ancho, child: _tarjeta(o)))
                  .toList(),
            ),
          ],
        );
      }),
    );
  }

  int _minutos(dynamic ts) {
    try {
      return DateTime.now().difference(DateTime.parse(ts.toString())).inMinutes;
    } catch (_) {
      return 0;
    }
  }

  Widget _tarjeta(Map<String, dynamic> o) {
    final mesa = o['numero_mesa'].toString();
    final mins = _minutos(o['timestamp']);
    final tarde = mins >= 15;
    final items = (o['items'] as List? ?? []).cast<Map>();
    final mesero = (o['mesero'] ?? '').toString();
    final enviando = _enviando.contains(mesa);

    return Card(
      color: colorTarjeta,
      margin: const EdgeInsets.all(6),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: BorderSide(color: tarde ? Colors.redAccent : Colors.white12, width: tarde ? 2 : 1),
      ),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(children: [
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                decoration: BoxDecoration(
                    color: colorMarca, borderRadius: BorderRadius.circular(8)),
                child: Text('Mesa $mesa',
                    style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
              ),
              const Spacer(),
              Icon(Icons.timer_outlined, size: 18, color: tarde ? Colors.redAccent : Colors.white60),
              const SizedBox(width: 4),
              Text(mins < 1 ? 'Ahora' : '$mins min',
                  style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                      color: tarde ? Colors.redAccent : Colors.white70)),
            ]),
            if (mesero.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text('Mesero: $mesero', style: const TextStyle(color: Colors.white60)),
            ],
            const Divider(height: 20),
            for (final i in items) _item(i),
            const SizedBox(height: 10),
            SizedBox(
              height: 54,
              child: FilledButton.icon(
                style: FilledButton.styleFrom(backgroundColor: Colors.green.shade600),
                onPressed: enviando ? null : () => _listo(mesa),
                icon: enviando
                    ? const SizedBox(
                        width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Icon(Icons.check, size: 28),
                label: const Text('LISTO',
                    style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _item(Map i) {
    final cerveza = (i['nombre_cerveza'] ?? '').toString();
    final notas = (i['notas'] ?? '').toString();
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 5),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Container(
          width: 40,
          height: 40,
          alignment: Alignment.center,
          decoration: BoxDecoration(
              color: Colors.white10, borderRadius: BorderRadius.circular(8)),
          child: Text('${i['cantidad']}',
              style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('${i['nombre']}',
                style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w600)),
            if (cerveza.isNotEmpty)
              Text('Cerveza: $cerveza',
                  style: const TextStyle(color: Colors.greenAccent, fontWeight: FontWeight.bold)),
            if (notas.isNotEmpty)
              Text('Nota: $notas', style: const TextStyle(color: Colors.amberAccent)),
          ]),
        ),
      ]),
    );
  }
}
