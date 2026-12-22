import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import './providers/cart_provider.dart';
import './services/socket_service.dart';
import './services/push_notification_service.dart';
import './screens/table_map_screen.dart';
import './screens/menu_screen.dart';
import './screens/cart_screen.dart';
import './screens/scanner_screen.dart';
import './screens/login_mesero_screen.dart';
import './screens/kds_screen.dart';

final GlobalKey<ScaffoldMessengerState> globalMessengerKey = GlobalKey<ScaffoldMessengerState>();
final GlobalKey<NavigatorState> navigatorKey = GlobalKey<NavigatorState>();

void main() {
  WidgetsFlutterBinding.ensureInitialized();

  // La app se muestra de inmediato. Antes se esperaba a Firebase (permiso, token y
  // suscripción) y, sin internet, la app se quedaba trabada en la pantalla de inicio.
  final pushService = PushNotificationService();
  runApp(MyApp(pushService: pushService));
  pushService.initialize();
}

class MyApp extends StatelessWidget {
  final PushNotificationService pushService;

  const MyApp({super.key, required this.pushService});

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (ctx) => CartProvider()),
        ChangeNotifierProvider(create: (ctx) => SocketService()),
        Provider<PushNotificationService>.value(value: pushService),
      ],
      child: MaterialApp(
        navigatorKey: navigatorKey,
        scaffoldMessengerKey: globalMessengerKey,
        debugShowCheckedModeBanner: false,
        title: 'El Puestito',
        theme: ThemeData(
          colorScheme: ColorScheme.fromSeed(seedColor: Colors.orange),
          useMaterial3: true,
        ),
        initialRoute: '/',
        routes: {
          '/': (ctx) => const TableMapScreen(),
          '/menu': (ctx) => const MenuScreen(),
          '/cart': (ctx) => const CartScreen(),
          '/scanner': (ctx) => const ScannerScreen(),
          '/login': (ctx) => const LoginMeseroScreen(),
          '/kds': (ctx) => const KdsScreen(),
        },
      ),
    );
  }
}