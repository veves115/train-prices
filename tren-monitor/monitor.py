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

    scrapers = {
        "Renfe": RenfeScraper(),
        "OUIGO": OuigoScraper(),
        "iryo": IryoScraper(),
    }

    cuerpo = f"Monitor de precios {origen} → {destino} - {fecha}\n"
    cuerpo += f"{'='*50}\n\n"

    for nombre, scraper in scrapers.items():
        try:
            trenes = scraper.get_trains(origen, destino, fecha)
        except Exception as e:
            cuerpo += f"{nombre}: ERROR - {e}\n\n"
            continue

        cuerpo += f"--- {nombre} ---\n{formatear_trenes(trenes)}\n"
        precio_min = obtener_precio_minimo(trenes)
        historico_prev = historico.get(nombre)

        if precio_min is not None:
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

    guardar_historico(historico)

    cuerpo += f"Última actualización: {datetime.now().strftime('%d/%m/%Y %H:%M')}\n"

    if cambios:
        asunto = f"Alerta precios {origen}→{destino}: {'; '.join(cambios[:3])}"
        if len(cambios) > 3:
            asunto += f" (+{len(cambios)-3} más)"
        try:
            enviar_alerta(config, cuerpo, asunto)
            print(f"Alerta enviada: {asunto}")
        except Exception as e:
            print(f"Error al enviar email: {e}", file=sys.stderr)
    else:
        print("Sin cambios detectados, no se envía alerta.")

    print(cuerpo)

def cargar_historico() -> dict:
        if HISTORICO.exists():
            return json.loads(HISTORICO.read_text())
        return {}

def guardar_historico(data: dict) -> None:
        HISTORICO.write_text(json.dumps(data, indent=2, ensure_ascii=False))
        
def obtener_precio_minimo(trenes: list[dict]) -> float | None:
        precios = [t["price"] for t in trenes if t.get("available", True) and t.get("price") is not None]
        return min(precios) if precios else None
    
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
