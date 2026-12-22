import 'dart:async';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../firebase_options.dart';

@pragma('vm:entry-point')
Future<void> _firebaseMessagingBackgroundHandler(RemoteMessage message) async {
  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
}

/// Notificaciones push (alertas). Se inician DESPUÉS de abrir la app y en segundo plano:
/// si el celular no tiene internet (p. ej. Wi‑Fi del local sin salida a internet)
/// o los servicios de Google no responden, la app funciona igual, solo sin alertas push.
class PushNotificationService {
  bool _listo = false;
  String? deviceToken;

  static const _limite = Duration(seconds: 10);

  Future<void> initialize() async {
    try {
      if (Firebase.apps.isEmpty) {
        await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform).timeout(_limite);
      }
      final fm = FirebaseMessaging.instance;
      FirebaseMessaging.onBackgroundMessage(_firebaseMessagingBackgroundHandler);
      FirebaseMessaging.onMessage.listen((RemoteMessage message) {});
      _listo = true;

      await fm.requestPermission().timeout(const Duration(seconds: 60));
      deviceToken = await fm.getToken().timeout(_limite);

      final prefs = await SharedPreferences.getInstance();
      final recibeAlertas = prefs.getBool('recibe_alertas') ?? true;
      if (recibeAlertas) {
        await subscribeToAlerts();
      } else {
        await unsubscribeFromAlerts();
      }
    } catch (e) {
      debugPrint('Notificaciones no disponibles por ahora: $e');
    }
  }

  Future<void> subscribeToAlerts() async {
    if (!_listo) return;
    try {
      await FirebaseMessaging.instance.subscribeToTopic('alertas_puestito').timeout(_limite);
    } catch (e) {
      debugPrint('No se pudo activar alertas: $e');
    }
  }

  Future<void> unsubscribeFromAlerts() async {
    if (!_listo) return;
    try {
      await FirebaseMessaging.instance.unsubscribeFromTopic('alertas_puestito').timeout(_limite);
    } catch (e) {
      debugPrint('No se pudo desactivar alertas: $e');
    }
  }
}
