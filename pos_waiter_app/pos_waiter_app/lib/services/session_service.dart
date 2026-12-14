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
}
