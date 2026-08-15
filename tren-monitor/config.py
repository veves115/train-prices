import json
import os
from datetime import date, timedelta
from dotenv import load_dotenv

load_dotenv()


def _proximo_viernes() -> date:
    hoy = date.today()
    dias = (4 - hoy.weekday()) % 7
    if dias == 0:
        dias = 7
    return hoy + timedelta(days=dias)


def get_config() -> dict:
    descuentos_raw = os.getenv("DESCUENTOS", "")
    try:
        descuentos = json.loads(descuentos_raw) if descuentos_raw else []
    except json.JSONDecodeError:
        descuentos = []
    if not descuentos:
        descuentos = [{"nombre": "Verano Joven", "porcentaje": 50, "tope_euros": 30}]

    fecha_ida_raw = os.getenv("FECHA_IDA", "")
    if fecha_ida_raw:
        fecha_ida_date = date.fromisoformat(fecha_ida_raw) if "-" in fecha_ida_raw else date.strptime(fecha_ida_raw, "%d/%m/%Y")
    else:
        fecha_ida_date = _proximo_viernes()

    fecha_vuelta_raw = os.getenv("FECHA_VUELTA", "")
    if fecha_vuelta_raw:
        fecha_vuelta_date = date.fromisoformat(fecha_vuelta_raw) if "-" in fecha_vuelta_raw else date.strptime(fecha_vuelta_raw, "%d/%m/%Y")
    else:
        fecha_vuelta_date = fecha_ida_date + timedelta(days=2)

    return {
        "gmail_user": os.getenv("GMAIL_USER", ""),
        "gmail_app_password": os.getenv("GMAIL_APP_PASSWORD", ""),
        "destino_email": os.getenv("DESTINO_EMAIL", ""),
        "remitente_nombre": os.getenv("REMITENTE_NOMBRE", "Monitor de Trenes"),
        "umbral_precio": float(os.getenv("UMBRAL_PRECIO", "40")),
        "origen": os.getenv("ORIGEN", "Madrid"),
        "destino": os.getenv("DESTINO", "Valencia"),
        "fecha_ida": fecha_ida_date.strftime("%d/%m/%Y"),
        "fecha_vuelta": fecha_vuelta_date.strftime("%d/%m/%Y"),
        "descuentos": descuentos,
        "email_intervalo_dias": int(os.getenv("EMAIL_INTERVALO_DIAS", "5")),
        "intervalo_segundos": int(os.getenv("INTERVALO_SEGUNDOS", "3600")),
    }
