import 'package:flutter/material.dart';

import 'api.dart';
import 'pantallas/conectar.dart';
import 'pantallas/pin.dart';
import 'pantallas/pedidos.dart';

const colorFondo = Color(0xFF15161A);
const colorTarjeta = Color(0xFF22242B);
const colorMarca = Color(0xFFE67E22);

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const BarraApp());
}

class BarraApp extends StatelessWidget {
  const BarraApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Barra Puestito',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        brightness: Brightness.dark,
        scaffoldBackgroundColor: colorFondo,
        colorScheme: ColorScheme.fromSeed(
            seedColor: colorMarca, brightness: Brightness.dark),
        appBarTheme: const AppBarTheme(backgroundColor: colorFondo, elevation: 0),
        useMaterial3: true,
      ),
      home: const Inicio(),
    );
  }
}

/// Decide a que pantalla ir segun lo que ya este guardado.
class Inicio extends StatefulWidget {
  const Inicio({super.key});

  @override
  State<Inicio> createState() => _InicioState();
}

class _InicioState extends State<Inicio> {
  final api = Api();

  @override
  void initState() {
    super.initState();
    _decidir();
  }

  Future<void> _decidir() async {
    await api.cargar();
    if (!mounted) return;
    final Widget destino;
    if (api.servidor == null) {
      destino = PantallaConectar(api: api);
    } else if (api.pin == null) {
      destino = PantallaPin(api: api);
    } else {
      destino = PantallaPedidos(api: api);
    }
    Navigator.of(context).pushReplacement(MaterialPageRoute(builder: (_) => destino));
  }

  @override
  Widget build(BuildContext context) {
    return const Scaffold(body: Center(child: CircularProgressIndicator()));
  }
}
