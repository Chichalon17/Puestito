import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

/// Datos guardados en el telefono y llamadas al servidor de El Puestito.
class Api {
  static const _apiKeyDefecto = 'puestito_seguro_2025';

  String? servidor; // ej. http://192.168.0.31:5000
  String apiKey = _apiKeyDefecto;
  String? pin;
  String destino = 'barra';

  Future<void> cargar() async {
    final p = await SharedPreferences.getInstance();
    servidor = p.getString('server_url');
    apiKey = p.getString('api_key') ?? _apiKeyDefecto;
    pin = p.getString('kds_pin');
    destino = p.getString('kds_destino') ?? 'barra';
  }

  Future<void> guardarServidor(String url) async {
    var limpio = url.trim();
    if (!limpio.startsWith('http')) limpio = 'http://$limpio';
    while (limpio.endsWith('/')) {
      limpio = limpio.substring(0, limpio.length - 1);
    }
    servidor = limpio;
    final p = await SharedPreferences.getInstance();
    await p.setString('server_url', limpio);
  }

  Future<void> guardarSesion(String nuevoPin, String nuevoDestino) async {
    pin = nuevoPin;
    destino = nuevoDestino;
    final p = await SharedPreferences.getInstance();
    await p.setString('kds_pin', nuevoPin);
    await p.setString('kds_destino', nuevoDestino);
  }

  Future<void> cerrarSesion() async {
    pin = null;
    final p = await SharedPreferences.getInstance();
    await p.remove('kds_pin');
  }

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        'X-API-KEY': apiKey,
        if (pin != null) 'X-KDS-PIN': pin!,
      };

  /// Devuelve el destino ('barra' o 'cocina') si el PIN es correcto.
  Future<String> login(String pinIngresado) async {
    final r = await http
        .post(Uri.parse('$servidor/api/app-kds/login'),
            headers: _headers, body: jsonEncode({'pin': pinIngresado}))
        .timeout(const Duration(seconds: 8));
    final datos = _json(r.body);
    if (r.statusCode == 200 && datos['destino'] != null) {
      return datos['destino'] as String;
    }
    if (r.statusCode == 404) {
      throw ApiError('El programa de la PC esta desactualizado. Instala la version nueva.');
    }
    throw ApiError((datos['message'] ?? 'PIN incorrecto').toString());
  }

  Future<List<Map<String, dynamic>>> ordenes() async {
    final r = await http
        .get(Uri.parse('$servidor/api/app-kds/orders'), headers: _headers)
        .timeout(const Duration(seconds: 8));
    if (r.statusCode == 401) throw SesionInvalida();
    if (r.statusCode != 200) throw ApiError('Error ${r.statusCode} del servidor');
    final datos = _json(r.body);
    final lista = (datos['ordenes'] as List?) ?? [];
    return lista.map((e) => Map<String, dynamic>.from(e as Map)).toList();
  }

  Future<void> marcarListo(String mesaKey) async {
    final r = await http
        .post(Uri.parse('$servidor/api/app-kds/complete'),
            headers: _headers, body: jsonEncode({'mesa_key': mesaKey}))
        .timeout(const Duration(seconds: 8));
    if (r.statusCode == 401) throw SesionInvalida();
    if (r.statusCode != 200) throw ApiError('No se pudo marcar como listo');
  }

  Map<String, dynamic> _json(String body) {
    try {
      final d = jsonDecode(body);
      return d is Map ? Map<String, dynamic>.from(d) : {};
    } catch (_) {
      return {};
    }
  }
}

class ApiError implements Exception {
  final String mensaje;
  ApiError(this.mensaje);
  @override
  String toString() => mensaje;
}

class SesionInvalida implements Exception {}
