import sys
import os
from logger_setup import setup_logger

logger = setup_logger()

class NotificationService:
    def __init__(self, cred_filename="firebase_credentials.json"):
        self.cred_filename = cred_filename
        self._disabled = False
        # No se inicializa al arrancar: Firebase tarda en cargar. Se hace en el primer envio,
        # que ya corre en un hilo aparte.

    def inicializar(self):
        if self._disabled:
            return False
        try:
            import firebase_admin
            from firebase_admin import credentials
            if not firebase_admin._apps:
                # Detectar si estamos en el ejecutable de PyInstaller o en desarrollo puro
                from path_manager import get_base_dir, get_appdata_dir
                candidatos = [os.path.join(get_appdata_dir(), self.cred_filename)]
                if getattr(sys, 'frozen', False):
                    # Junto al .exe (fácil de reemplazar sin recompilar) y dentro del paquete
                    candidatos.append(os.path.join(os.path.dirname(sys.executable), self.cred_filename))
                candidatos.append(os.path.join(get_base_dir(), self.cred_filename))

                cred_path = next((p for p in candidatos if os.path.exists(p)), candidatos[-1])

                logger.info(f"Buscando credenciales de Firebase en: {cred_path}")

                # Validación estricta del archivo
                if not os.path.exists(cred_path):
                    logger.warning("Credenciales de Firebase ausentes. Servicio de notificaciones deshabilitado silenciosamente.")
                    self._disabled = True
                    return False
                    
                cred = credentials.Certificate(cred_path)
                firebase_admin.initialize_app(cred)
                logger.info("Firebase Admin inicializado correctamente.")
            return True
        except Exception as e:
            logger.error(f"Error CRITICO inicializando Firebase: {e}")
            return False

    def enviar_notificacion_tema(self, tema, titulo, cuerpo):
        if self._disabled:
            return False
        if not self.inicializar():
            return False
        from firebase_admin import messaging

        try:
            mensaje = messaging.Message(
                notification=messaging.Notification(
                    title=titulo,
                    body=cuerpo,
                ),
                android=messaging.AndroidConfig(
                    priority='high',
                    notification=messaging.AndroidNotification(
                        sound='default',
                        default_vibrate_timings=True
                    )
                ),
                topic=tema, 
            )
            respuesta = messaging.send(mensaje)
            logger.info(f"Notificacion FCM enviada al tema '{tema}' con exito: {respuesta}")
            return True
        except Exception as e:
            logger.error(f"Error al enviar notificacion FCM al tema: {e}")
            return False
            
notification_service = NotificationService()
