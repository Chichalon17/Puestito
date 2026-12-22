#!/usr/bin/env bash
# Instala cada APK en el emulador, la abre y comprueba que siga viva.
# Imprime la captura de pantalla en base64 entre marcas para poder revisarla en el log.
set -u
DIR="$1"
fallo=0
sin_internet () { adb shell svc wifi disable; adb shell svc data disable; sleep 3; }
con_internet () { adb shell svc wifi enable; adb shell svc data enable; sleep 5; }

probar () {
  local apk="$1" pkg="$2" nombre="$3" ruta="${4:-$DIR}"
  echo "================ $nombre ================"
  adb uninstall "$pkg" >/dev/null 2>&1
  adb install -r -g "$ruta/$apk" || { echo "RESULTADO $nombre: NO SE PUDO INSTALAR"; fallo=1; return; }
  adb logcat -c
  adb shell monkey -p "$pkg" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
  sleep 30
  local pid
  pid=$(adb shell pidof "$pkg" | tr -d '\r')
  echo "--- errores en logcat ---"
  adb logcat -d | grep -E "FATAL EXCEPTION|AndroidRuntime|E/flutter|Unhandled Exception" | head -60
  adb exec-out screencap -p > "/tmp/$pkg.png"
  if command -v convert >/dev/null 2>&1; then
    convert "/tmp/$pkg.png" -resize 360x -quality 70 "/tmp/$pkg.jpg"
  else
    cp "/tmp/$pkg.png" "/tmp/$pkg.jpg"
  fi
  echo "CAPTURA_INICIO $nombre"
  base64 -w0 "/tmp/$pkg.jpg"; echo
  echo "CAPTURA_FIN $nombre"
  if [ -n "$pid" ]; then
    echo "RESULTADO $nombre: ABIERTA (pid $pid)"
  else
    echo "RESULTADO $nombre: SE CERRO"
    case "$nombre" in *ANTERIOR*) ;; *) fallo=1 ;; esac
  fi
}
# Comparacion temporal: version anterior publicada, sin internet
if [ -f old/Meseros_Puestito.apk ]; then
  sin_internet
  probar Meseros_Puestito.apk com.example.pos_waiter_app "Meseros-ANTERIOR-sin-internet" old
  con_internet
fi
sin_internet
probar Meseros_Puestito.apk com.example.pos_waiter_app "Meseros-sin-internet"
con_internet
probar Meseros_Puestito.apk com.example.pos_waiter_app "Meseros"
probar Asistencia_Puestito.apk com.example.control_asistencia "Asistencia"
probar Barra_Puestito.apk com.elpuestito.barra "Barra"
exit $fallo
