import re
from datetime import datetime

import httpx
import json5

ESTACIONES = {
    "Madrid": {"code": "17000", "name": "MADRID-CHAMARTIN-CLARA CAMPOAMOR"},
    "Valencia": {"code": "03216", "name": "VALENCIA JOAQUIN SOROLLA"},
}

class RenfeScraper:
    def __init__(self):
        self.client = httpx.Client(follow_redirects=True)
        self.client.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"})
        self.search_id = "_aBcD"

    def _do_search(self):
        search_form = {
            "tipoBusqueda": "autocomplete",
            "currenLocation": "menuBusqueda",
            "vengoderenfecom": "SI",
            "desOrigen": self.origin["name"],
            "desDestino": self.destination["name"],
            "cdgoOrigen": self.origin["code"],
            "cdgoDestino": self.destination["code"],
            "idiomaBusqueda": "ES",
            "FechaIdaSel": self.departure_date,
            "FechaVueltaSel": "",
            "_fechaIdaVisual": self.departure_date,
            "_fechaVueltaVisual": "",
            "adultos_": "1",
            "ninos_": "0",
            "ninosMenores": "0",
            "codPromocional": "",
            "plazaH": "false",
            "sinEnlace": "false",
            "asistencia": "false",
            "franjaHoraI": "",
            "franjaHoraV": "",
            "Idioma": "es",
            "Pais": "ES",
        }
        self.client.cookies.set("Search", str({
            "origen": {"code": self.origin["code"], "name": self.origin["name"]},
            "destino": {"code": self.destination["code"], "name": self.destination["name"]},
            "pasajerosAdultos": 1,
            "pasajerosNinos": 0,
            "pasajerosSpChild": 0,
        }), domain=".renfe.com", path="/")

        r0 = self.client.post("https://venta.renfe.com/vol/buscarTren.do?Idioma=es&Pais=ES", data=search_form)

    def _get_token(self):
        payload = (
            "callCount=1\n"
            "c0-scriptName=__System\n"
            "c0-methodName=generateId\n"
            "c0-id=0\n"
            "batchId=0\n"
            "instanceId=0\n"
            "page=%2Fvol%2FbuscarTrenEnlaces.do%3Fc%3D_aBcD\n"
            "scriptSessionId=\n"
            "windowName=\n"
        )
        r = self.client.post("https://venta.renfe.com/vol/dwr/call/plaincall/__System.generateId.dwr", data=payload)
        r.raise_for_status()
        token = r.text.split('"')[5]  # el token va en el 3er argumento de handleCallback
        self.client.cookies.set("DWRSESSIONID", token, domain="venta.renfe.com", path="/vol")
        return token
    
    def _update_session(self, token):
        payload2 = (
            "callCount=1\n"
            "c0-scriptName=buyEnlacesManager\n"
            "c0-methodName=actualizaObjetosSesion\n"
            "c0-id=0\n"
            "c0-e1=string:_aBcD\n"                     
            "c0-e2=string:\n"
            "c0-param0=array:[reference:c0-e1,reference:c0-e2]\n"
            "batchId=1\n"
            "instanceId=0\n"
            "page=%2Fvol%2FbuscarTrenEnlaces.do%3Fc%3D_aBcD\n"
            f"scriptSessionId={token}/1234567890-1234567890\n"
            "windowName=\n"
        )
        r2 = self.client.post(
            "https://venta.renfe.com/vol/dwr/call/plaincall/buyEnlacesManager.actualizaObjetosSesion.dwr",
            data=payload2,
        )

    def _get_train_list(self, token):
        train_payload = (
            "callCount=1\n"
            "windowName=\n"
            "c0-scriptName=trainEnlacesManager\n"
            "c0-methodName=getTrainsList\n"
            "c0-id=0\n"
            "c0-e1=string:false\n"
            "c0-e2=string:false\n"
            "c0-e3=string:false\n"
            "c0-e4=string:\n"
            "c0-e5=string:\n"
            "c0-e6=string:\n"
            "c0-e7=string:\n"
            f"c0-e8=string:{self.departure_date.replace('/', '%2F')}\n"      # fecha ida (URL-encoded, día/mes/año)
            "c0-e9=string:\n"
            "c0-e10=string:1\n"                   # adultos
            "c0-e11=string:0\n"                   # niños
            "c0-e12=string:0\n"                   # niños menores
            "c0-e13=string:I\n"
            "c0-e14=string:\n"
            "c0-param0=Object_Object:{atendo:reference:c0-e1, sinEnlace:reference:c0-e2, "
            "plazaH:reference:c0-e3, tipoFranjaI:reference:c0-e4, tipoFranjaV:reference:c0-e5, "
            "horaFranjaIda:reference:c0-e6, horaFranjaVuelta:reference:c0-e7, fechaSalida:"
            "reference:c0-e8, fechaVuelta:reference:c0-e9, adultos:reference:c0-e10, "
            "ninos:reference:c0-e11, ninosMenores:reference:c0-e12, trayecto:reference:c0-e13, "
            "idaVuelta:reference:c0-e14}}\n"
            "batchId=3\n"
            "instanceId=0\n"
            "page=%2Fvol%2FbuscarTrenEnlaces.do%3Fc%3D_aBcD\n"
            f"scriptSessionId={token}/1234567890-1234567890\n"
            "windowName=\n"               
        )

        r3 = self.client.post(
            "https://venta.renfe.com/vol/dwr/call/plaincall/trainEnlacesManager.getTrainsList.dwr",
            data=train_payload,
        )

        return _extract_train_list(r3.text)
    
    def get_trains(self, origin, destination, date):
        self.origin = ESTACIONES[origin]
        self.destination = ESTACIONES[destination]
        if "/" not in date:
            date = datetime.strptime(date, "%Y-%m-%d").strftime("%d/%m/%Y")
        self.departure_date = date
        self._do_search()
        token = self._get_token()
        self._update_session(token)
        train_list = self._get_train_list(token)
        result = []
        for viaje in train_list["listadoTrenes"]:
            for tren in viaje["listviajeViewEnlaceBean"]:
                if tren["tarifaMinima"] is None:
                    continue
                result.append({
                    "operator": "RENFE",
                    "train_type": tren["tipoTrenUno"],
                    "departure": tren["horaSalida"],
                    "arrival": tren["horaLlegada"],
                    "duration": f"{tren['duracionViajeTotalEnMinutos'] // 60}:{tren['duracionViajeTotalEnMinutos'] % 60:02d}",
                    "price": float(tren["tarifaMinima"].replace(",", ".")),
                    "available": not tren["completo"],
                })
        return result
    
def _extract_train_list(text: str) -> dict:
    m = re.search(r"r\.handleCallback\([^,]+,\s*[^,]+,\s*(\{.*\})\);", text, re.DOTALL)
    if not m:
        raise RuntimeError("No se pudo extraer la lista de trenes DWR")
    return json5.loads(m.group(1))

if __name__ == "__main__":
    scraper = RenfeScraper()
    trains = scraper.get_trains("Madrid", "Valencia", "2026-08-15")
    for train in trains:
        print(train)
