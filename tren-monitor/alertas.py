import smtplib
from email.mime.text import MIMEText


def enviar_alerta(config: dict, cuerpo: str, asunto: str = "Alerta de precios Madrid-Valencia") -> None:
    msg = MIMEText(cuerpo, "plain", "utf-8")
    msg["Subject"] = asunto
    msg["From"] = f'{config.get("remitente_nombre", "Monitor de Trenes")} <{config["gmail_user"]}>'
    msg["To"] = config["destino_email"]

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(config["gmail_user"], config["gmail_app_password"])
        server.send_message(msg)
