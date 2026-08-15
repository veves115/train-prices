import json
import sys
import time
from datetime import datetime
from pathlib import Path

from config import get_config
from alertas import enviar_alerta

from scrapers.renfe import RenfeScraper
from scrapers.ouigo import OuigoScraper
from scrapers.iryo import IryoScraper

HISTORICO = Path(__file__).parent / "precios.json"

def main() -> None:
    config = get_config()
    historico = cargar_historico()
    cambios = []

    fecha = config["fecha_ida"]
    origen = config["origen"]
    destino = config["destino"]
    umbral = config["umbral_precio"]

    if historico.get("_fecha") != fecha:
        historico = {"_fecha": fecha}
        print(f"Fecha de viaje cambiada a {fecha}: histórico reiniciado.")

    scrapers = {
        "Renfe": RenfeScraper(),
        "OUIGO": OuigoScraper(),
        "iryo": IryoScraper(),
    }

    cuerpo = f"Monitor de precios {origen} → {destino} - {fecha}\n"
    cuerpo += f"{'='*50}\n\n"

    minimos = {}

    for nombre, scraper in scrapers.items():
        try:
            trenes = scraper.get_trains(origen, destino, fecha)
        except Exception as e:
            cuerpo += f"{nombre}: ERROR - {e}\n\n"
            continue

        cuerpo += f"--- {nombre} ---\n{formatear_trenes(trenes)}\n"
        precio_min = obtener_precio_minimo(trenes)
        minimos[nombre] = precio_min
        historico_prev = historico.get(nombre)

        if precio_min is not None:
            if config["descuentos"]:
                ofertas = " · ".join(
                    f"{d['nombre']}: {precio_con_descuento(precio_min, d):.2f}€"
                    for d in config["descuentos"]
                )
                cuerpo += f"  >> Con descuento: {ofertas}\n"
                for d in config["descuentos"]:
                    precio_dto = precio_con_descuento(precio_min, d)
                    if precio_dto < umbral:
                        cambios.append(
                            f"{nombre}: PRECIO BAJO UMBRAL con {d['nombre']} "
                            f"({precio_dto:.2f}€ < {umbral}€)"
                        )
            if historico_prev is None:
                cuerpo += f"  >> Primer precio mínimo: {precio_min:.2f}€\n"
                cambios.append(f"{nombre}: {precio_min:.2f}€ (nuevo)")
            elif precio_min < historico_prev:
                cuerpo += (
                    f"  >> BAJÓ {historico_prev - precio_min:.2f}€ "
                    f"(antes {historico_prev:.2f}€, ahora {precio_min:.2f}€)\n"
                )
                cambios.append(
                    f"{nombre}: bajó a {precio_min:.2f}€ "
                    f"(antes {historico_prev:.2f}€)"
                )
            elif precio_min > historico_prev:
                cuerpo += (
                    f"  >> SUBIÓ {precio_min - historico_prev:.2f}€ "
                    f"(antes {historico_prev:.2f}€, ahora {precio_min:.2f}€)\n"
                )
                cambios.append(
                    f"{nombre}: subió a {precio_min:.2f}€ "
                    f"(antes {historico_prev:.2f}€)"
                )
            else:
                cuerpo += f"  Sin cambios ({precio_min:.2f}€)\n"

            if precio_min < umbral:
                cambios.append(
                    f"{nombre}: PRECIO BAJO UMBRAL ({precio_min:.2f}€ < {umbral}€)"
                )

            historico[nombre] = precio_min
        else:
            cuerpo += "  Sin precios disponibles\n"

        cuerpo += "\n"

    fecha_vuelta = config["fecha_vuelta"]
    if fecha_vuelta:
        cuerpo += f"\n{'='*50}\nIDA Y VUELTA EN CONJUNTO (vuelta: {fecha_vuelta})\n\n"
        for nombre, scraper in scrapers.items():
            try:
                trenes_vuelta = scraper.get_trains(destino, origen, fecha_vuelta)
                min_ida = minimos.get(nombre)
                min_vuelta = obtener_precio_minimo(trenes_vuelta)
                if min_ida is not None and min_vuelta is not None:
                    total = min_ida + min_vuelta
                    cuerpo += f"  {nombre}: ida {min_ida:.2f}€ + vuelta {min_vuelta:.2f}€ = {total:.2f}€\n"
                    if config["descuentos"]:
                        ofertas = " · ".join(
                            f"{d['nombre']}: {precio_con_descuento(min_ida, d) + precio_con_descuento(min_vuelta, d):.2f}€"
                            for d in config["descuentos"]
                        )
                        cuerpo += f"    Con descuento: {ofertas}\n"
                else:
                    cuerpo += f"  {nombre}: sin precios en ida o vuelta\n"
            except Exception as e:
                cuerpo += f"  {nombre}: ERROR en vuelta - {e}\n"
        cuerpo += "\n"

    guardar_historico(historico, fecha)

    cuerpo += f"Última actualización: {datetime.now().strftime('%d/%m/%Y %H:%M')}\n"

    if cambios:
        asunto = f"Alerta precios {origen}→{destino}: {'; '.join(cambios[:3])}"
        if len(cambios) > 3:
            asunto += f" (+{len(cambios)-3} más)"
        try:
            bajada_detectada = any("bajó" in c for c in cambios)
            if bajada_detectada or puedo_enviar_email(config):
                enviar_alerta(config, cuerpo, asunto)
                marcar_email_enviado()
                print(f"Alerta enviada: {asunto}")
            else:
                print(f"Alerta suprimida: sin bajadas y ya se envió email hace menos de {config['email_intervalo_dias']} días.")
        except Exception as e:
            print(f"Error al enviar email: {e}", file=sys.stderr)
    else:
        print("Sin cambios detectados, no se envía alerta.")

    print(cuerpo)

def puedo_enviar_email(config: dict) -> bool:
        archivo = Path(__file__).parent / "ultimo_email.json"
        if not archivo.exists():
            return True
        ultima_fecha = json.loads(archivo.read_text()).get("ultimo_email")
        if ultima_fecha is None:
            return True
        dias = (datetime.now() - datetime.fromisoformat(ultima_fecha)).days
        return dias >= config["email_intervalo_dias"]

def marcar_email_enviado() -> None:
        archivo = Path(__file__).parent / "ultimo_email.json"
        archivo.write_text(json.dumps({"ultimo_email": datetime.now().isoformat()}))

def cargar_historico() -> dict:
        if HISTORICO.exists():
            return json.loads(HISTORICO.read_text())
        return {}

def guardar_historico(data: dict, fecha: str | None = None) -> None:
        if fecha:
            data["_fecha"] = fecha
        HISTORICO.write_text(json.dumps(data, indent=2, ensure_ascii=False))
def obtener_precio_minimo(trenes: list[dict]) -> float | None:
        precios = [t["price"] for t in trenes if t.get("available", True) and t.get("price") is not None]
        return min(precios) if precios else None

def precio_con_descuento(precio: float, descuento: dict) -> float:
        porcentaje = descuento.get("porcentaje", 0)
        tope = descuento.get("tope_euros")
        rebaja = precio * porcentaje / 100
        if tope is not None:
            rebaja = min(rebaja, tope)
        return precio - rebaja
    
def _hora(ts: str) -> str:
    if "T" in ts:
        return ts.split("T")[1][:5]
    return ts[:5] if len(ts) >= 5 else ts


def formatear_trenes(trenes: list[dict]) -> str:
    if not trenes:
        return "  No se encontraron trenes disponibles.\n"
    lines = []
    for t in sorted([x for x in trenes if x.get("price") is not None], key=lambda x: x["price"]):
        lines.append(
            f"  {t['train_type']:12s}  {_hora(t.get('departure', '')):5s}  "
            f"{_hora(t.get('arrival', '')):5s}  {t['price']:>6.2f}€  "
            f"{'Disponible' if t.get('available', True) else 'Completo'}"
        )
    return "\n".join(lines)

if __name__ == "__main__":
    if "--run-once" in sys.argv:
        main()
    else:
        config = get_config()
        intervalo = config["intervalo_segundos"]
        print(f"Monitor iniciado. Comprobando cada {intervalo}s...")
        while True:
            main()
            print(f"\nPróxima comprobación en {intervalo}s...\n")
            time.sleep(intervalo)
