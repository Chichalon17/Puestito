import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

class ApiService {
  Future<String?> getServerUrl() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString('server_url');
  }

  Future<String> getApiKey() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString('api_key') ?? 'puestito_seguro_2025';
  }

  Future<void> saveServerConfig(String url, String key) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('server_url', url);
    await prefs.setString('api_key', key);
  }

  Future<Map<String, String>> _getHeaders() async {
    final apiKey = await getApiKey();
    return {
      'Content-Type': 'application/json',
      'X-API-KEY': apiKey,
    };
  }

  Future<bool> updateItemNote(int idDetalle, String nota) async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return false;

    try {
      final headers = await _getHeaders();
      final response = await http.post(
        Uri.parse('$baseUrl/api/update-item-note'),
        headers: headers,
        body: json.encode({
          'id_detalle': idDetalle,
          'nota': nota,
        }),
      );
      return response.statusCode == 200;
    } catch (e) {
      return false;
    }
  }

  Future<bool> splitOrder(String mesaKey, List<Map<String, dynamic>> items, {String? targetAccountKey, String? newAccountName}) async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return false;
    
    try {
      final headers = await _getHeaders();
      final bodyData = {
        'mesa_key': mesaKey,
        'items': items,
      };
      
      if (targetAccountKey != null) bodyData['target_account_key'] = targetAccountKey;
      if (newAccountName != null) bodyData['new_account_name'] = newAccountName;

      final response = await http.post(
        Uri.parse('$baseUrl/api/split-order'),
        headers: headers,
        body: json.encode(bodyData),
      );
      return response.statusCode == 200;
    } catch (e) {
      return false;
    }
  }

  Future<bool> cancelOrder(String mesaKey) async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return false;
    
    try {
      final headers = await _getHeaders();
      final response = await http.post(
        Uri.parse('$baseUrl/api/cancel-order'),
        headers: headers,
        body: json.encode({'mesa_key': mesaKey}),
      );
      return response.statusCode == 200;
    } catch (e) {
      return false;
    }
  }

  Future<bool> removeItems(String mesaKey, List<Map<String, dynamic>> items) async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return false;
    
    try {
      final headers = await _getHeaders();
      final response = await http.post(
        Uri.parse('$baseUrl/api/remove-items'),
        headers: headers,
        body: json.encode({
          'mesa_key': mesaKey,
          'items': items,
        }),
      );
      return response.statusCode == 200;
    } catch (e) {
      return false;
    }
  }

  Future<bool> updateFCMToken(String employeeId, String token, bool recibeAlertas) async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return false;

    try {
      final headers = await _getHeaders();
      final response = await http.post(
        Uri.parse('$baseUrl/api/update-fcm'),
        headers: headers,
        body: json.encode({
          'employee_id': employeeId,
          'fcm_token': token,
          'recibe_alertas': recibeAlertas,
        }),
      );
      return response.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  /// Empleados que tienen PIN de mesero. null = no se pudo conectar.
  Future<List<Map<String, String>>?> getMeseros() async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return null;
    try {
      final headers = await _getHeaders();
      final response = await http
          .get(Uri.parse('$baseUrl/meseros'), headers: headers)
          .timeout(const Duration(seconds: 8));
      if (response.statusCode != 200) return null;
      final List<dynamic> data = json.decode(response.body);
      return data
          .map((e) => {
                'id': (e['id'] ?? '').toString(),
                'nombre': (e['nombre'] ?? '').toString(),
              })
          .where((e) => e['id']!.isNotEmpty)
          .toList();
    } catch (_) {
      return null;
    }
  }

  /// Valida el PIN del mesero. Devuelve {'ok': bool, 'id', 'nombre', 'error'}.
  Future<Map<String, dynamic>> loginMesero(String employeeId, String pin) async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return {'ok': false, 'error': 'Servidor no configurado. Escanea el QR.'};
    try {
      final headers = await _getHeaders();
      final response = await http
          .post(
            Uri.parse('$baseUrl/mesero/login'),
            headers: headers,
            body: json.encode({'employee_id': employeeId, 'pin': pin}),
          )
          .timeout(const Duration(seconds: 8));
      Map<String, dynamic> body = {};
      try {
        body = json.decode(response.body) as Map<String, dynamic>;
      } catch (_) {}
      if (response.statusCode == 200 && body['ok'] == true) {
        return {'ok': true, 'id': body['id'].toString(), 'nombre': body['nombre'].toString()};
      }
      return {'ok': false, 'error': body['error'] ?? 'No se pudo iniciar sesión (${response.statusCode})'};
    } catch (e) {
      return {'ok': false, 'error': 'Sin conexión con el servidor'};
    }
  }

  /// Un solo PIN para todo: devuelve {'ok', 'tipo': 'mesero'|'kds', 'id', 'nombre', 'destino', 'error'}.
  Future<Map<String, dynamic>> loginApp(String pin) async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return {'ok': false, 'error': 'Servidor no configurado. Escanea el QR.'};
    try {
      final headers = await _getHeaders();
      final response = await http
          .post(Uri.parse('$baseUrl/app/login'), headers: headers, body: json.encode({'pin': pin}))
          .timeout(const Duration(seconds: 8));
      Map<String, dynamic> body = {};
      try {
        body = json.decode(response.body) as Map<String, dynamic>;
      } catch (_) {}
      if (response.statusCode == 200 && body['ok'] == true) return body;
      if (response.statusCode == 404) {
        return {'ok': false, 'error': 'El programa de la PC está desactualizado. Instala la versión nueva.'};
      }
      return {'ok': false, 'error': body['error'] ?? 'No se pudo entrar (${response.statusCode})'};
    } catch (e) {
      return {
        'ok': false,
        'error': 'Sin conexión con la PC. Revisa que El Puestito esté abierto y el Wi‑Fi.'
      };
    }
  }

  Future<Map<String, dynamic>?> getMenu() async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return null;
    try {
      final headers = await _getHeaders();
      final response = await http.get(Uri.parse('$baseUrl/menu'), headers: headers);
      return (response.statusCode == 200) ? json.decode(response.body) : null;
    } catch (e) {
      return null;
    }
  }

  Future<Map<String, dynamic>> enviarOrden(Map<String, dynamic> ordenData) async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return {'exito': false, 'msg': 'URL no configurada'};

    try {
      final headers = await _getHeaders();
      final response = await http.post(
        Uri.parse('$baseUrl/nueva-orden'),
        headers: headers,
        body: json.encode(ordenData),
      );

      if (response.statusCode == 200) {
        return {'exito': true, 'msg': 'Orden enviada'};
      } else {
        final body = json.decode(response.body);
        return {'exito': false, 'msg': body['mensaje'] ?? 'Error del servidor'};
      }
    } catch (e) {
      return {'exito': false, 'msg': e.toString()};
    }
  }

  Future<Map<String, dynamic>?> getConfiguracion() async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return null;
    try {
      final headers = await _getHeaders();
      final response = await http.get(Uri.parse('$baseUrl/configuracion'), headers: headers);
      return (response.statusCode == 200) ? json.decode(response.body) : null;
    } catch (_) { return null; }
  }

  Future<Map<String, dynamic>?> getEstadoMesas() async {
    final baseUrl = await getServerUrl();
    if (baseUrl == null) return null;
    try {
      final headers = await _getHeaders();
      final response = await http.get(Uri.parse('$baseUrl/estado-mesas'), headers: headers);
      return (response.statusCode == 200) ? json.decode(response.body) : null;
    } catch (_) { return null; }
  }
}