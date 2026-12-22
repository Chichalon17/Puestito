import 'package:shared_preferences/shared_preferences.dart';

/// Mesero que está usando este celular.
/// La sesión dura el día: al día siguiente se vuelve a pedir el PIN.
class MeseroSesion {
  final String id;
  final String nombre;
  const MeseroSesion(this.id, this.nombre);
}

class SessionService {
  static const _kId = 'mesero_id';
  static const _kNombre = 'mesero_nombre';
  static const _kFecha = 'mesero_fecha';
  static const _kKdsPin = 'kds_pin';
  static const _kKdsDestino = 'kds_destino';

  static String _hoy() {
    final ahora = DateTime.now();
    return '${ahora.year}-${ahora.month.toString().padLeft(2, '0')}-${ahora.day.toString().padLeft(2, '0')}';
  }

  /// Devuelve el mesero con sesión activa hoy, o null si hay que iniciar sesión.
  static Future<MeseroSesion?> getMesero() async {
    final prefs = await SharedPreferences.getInstance();
    final id = prefs.getString(_kId);
    final nombre = prefs.getString(_kNombre);
    final fecha = prefs.getString(_kFecha);
    if (id == null || id.isEmpty || nombre == null || fecha != _hoy()) {
      return null;
    }
    return MeseroSesion(id, nombre);
  }

  static Future<void> guardar(String id, String nombre) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_kKdsPin);
    await prefs.remove(_kKdsDestino);
    await prefs.setString(_kId, id);
    await prefs.setString(_kNombre, nombre);
    await prefs.setString(_kFecha, _hoy());
  }

  static Future<void> cerrar() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_kId);
    await prefs.remove(_kNombre);
    await prefs.remove(_kFecha);
  }

  // ---- Cocina / barra: la sesión queda guardada hasta que se cierre ----
  static Future<KdsSesion?> getKds() async {
    final prefs = await SharedPreferences.getInstance();
    final pin = prefs.getString(_kKdsPin);
    final destino = prefs.getString(_kKdsDestino);
    if (pin == null || pin.isEmpty || destino == null) return null;
    return KdsSesion(pin, destino);
  }

  static Future<void> guardarKds(String pin, String destino) async {
    final prefs = await SharedPreferences.getInstance();
    await cerrar();
    await prefs.setString(_kKdsPin, pin);
    await prefs.setString(_kKdsDestino, destino);
  }

  static Future<void> cerrarKds() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_kKdsPin);
    await prefs.remove(_kKdsDestino);
  }
}

class KdsSesion {
  final String pin;
  final String destino; // 'cocina' o 'barra'
  const KdsSesion(this.pin, this.destino);
}
