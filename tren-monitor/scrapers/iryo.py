import httpx
from datetime import datetime

ESTACIONES = {
    "Madrid": "17000",
    "Valencia": "03216",
}


class IryoScraper:
    def __init__(self):
        self.client = httpx.Client()

    def get_trains(self, origin: str, destination: str, date: str) -> list[dict]:
        token = self.get_cfg_token()
        origin_code = ESTACIONES[origin]
        dest_code = ESTACIONES[destination]
        
        if "/" in date:
                    parts = date.split("/")
                    date = f"{parts[2]}-{parts[1]}-{parts[0]}"
                    
        payload = {
            "cfgToken": token,  
            "currency": "EUR",
            "passengers": [{"id": "passenger_1", "type": "AD"}],
            "travels": [
                {
                    "origin": origin_code,
                    "destination": dest_code,
                    "direction": "outbound",
                    "departure": date,
                }
            ],
        }

        headers = {
            "ocp-apim-subscription-key": "7c9b9b1ea0fe4f0c9d1739fcbf8b5438",
            "Content-Type": "application/json;charset=UTF-8",
            "request-channel": "WEB",
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
            ),
        }

        r = self.client.post(
            "https://api.iryo.eu/b2c/availability/search",
            json=payload,
            headers=headers,
            timeout=15,
        )
        r.raise_for_status()
        data = r.json()
        travels = data["data"]["offer"]["travels"]
        result = []
        
        for route in travels[0]["routes"]:
            for leg in route["legs"]:
                operator = "IRYO"
                train_type = leg["service_name"]
                departure = leg["departure_station"]["departure_timestamp"]
                arrival = leg["arrival_station"]["arrival_timestamp"]
                available = any(bucket["logical"]>0 for bucket in leg["logical_availability"])
                price = min(bucket["price"] for bucket in route["bundles"]) if route["bundles"] else None
                if price is None:
                    continue
                dep = datetime.fromisoformat(departure)
                arr = datetime.fromisoformat(arrival)
                diff = arr - dep
                hours = diff.seconds // 3600
                minutes = (diff.seconds % 3600) // 60
                duration = f"{hours}:{minutes:02d}"
                result.append({
                    "operator": operator,
                    "train_type": train_type,
                    "departure": departure,
                    "arrival": arrival,
                    "available": available,
                    "duration": duration,
                    "price": price
                })
                
            
        return result

    def get_cfg_token(self) -> str:
        url = "https://api.iryo.eu/b2c/config/sales-channel?lang=es&kcClient=b2c&requestChannel=WEB&uuid="
        r = self.client.get(
            url,
            headers={
                "ocp-apim-subscription-key": "7c9b9b1ea0fe4f0c9d1739fcbf8b5438",
                "Content-Type": "application/json;charset=UTF-8",
                "request-channel": "WEB",
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
            },
        )
        r.raise_for_status()
        return r.json()["cfgToken"]
    


if __name__ == "__main__":
    scraper = IryoScraper()
    trains = scraper.get_trains("Madrid", "Valencia", "2026-08-15")
    for train in trains:
        print(train)
