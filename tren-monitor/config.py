import os
from dotenv import load_dotenv

load_dotenv()


def get_config() -> dict:
    return {
        "gmail_user": os.getenv("GMAIL_USER", ""),
        "gmail_app_password": os.getenv("GMAIL_APP_PASSWORD", ""),
        "destino_email": os.getenv("DESTINO_EMAIL", ""),
        "remitente_nombre": os.getenv("REMITENTE_NOMBRE", "Monitor de Trenes"),
        "umbral_precio": float(os.getenv("UMBRAL_PRECIO", "40")),
        "origen": os.getenv("ORIGEN", "Madrid"),
        "destino": os.getenv("DESTINO", "Valencia"),
        "fecha_ida": os.getenv("FECHA_IDA", "27/07/2026"),
        "intervalo_segundos": int(os.getenv("INTERVALO_SEGUNDOS", "3600")),
    }
