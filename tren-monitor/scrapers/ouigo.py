import httpx
from datetime import datetime

class OuigoScraper:
    
    TOKEN_URL = "https://mdw02.api-es.ouigo.com/api/Token/login"
    JOURNEY_URL = "https://mdw02.api-es.ouigo.com/api/Sale/journeysearch"
    ESTACIONES = {"Madrid": "MT1", "Valencia": "7103216"}

    def __init__(self):
        self.client = httpx.Client()
        self.token = self.get_token(self.client)
        
    def get_token(self,client: httpx.Client) -> str:
        payload = {"username": "ouigo.web", "password": "SquirelWeb!2020"}
        r = client.post(self.TOKEN_URL, json=payload, timeout=10)
        r.raise_for_status()
        return r.json()["token"]
    
    def get_trains(self, origin: str, destination: str, date: str) -> list[dict]:
        origin_code = self.ESTACIONES[origin]
        dest_code = self.ESTACIONES[destination]

        if "/" in date:
            parts = date.split("/")
            date = f"{parts[2]}-{parts[1]}-{parts[0]}"

        payload = {
            "destination": dest_code,
            "origin": origin_code,
            "outbound_date": date,
            "passengers": [
                {"discount_cards": [], "disability_type": "NH", "type": "A"}
            ],
        }
        headers = {
            "authorization": f"Bearer {self.token}",
            "content-type": "application/json",
        }
        r = self.client.post(self.JOURNEY_URL, json=payload, headers=headers, timeout=15)
        r.raise_for_status()
        data = r.json()

        result = []
        for trip in data.get("outbound", []):
            price = trip.get("price")
            if price is None:
                continue
            dep_station = trip.get("departure_station", {})
            dep_ts = dep_station.get("departure_timestamp", "")
            arr_station = trip.get("arrival_station", {})
            arr_ts = arr_station.get("arrival_timestamp", "")
            if dep_ts and arr_ts:
                dep = datetime.fromisoformat(dep_ts)
                arr = datetime.fromisoformat(arr_ts)
                diff = arr - dep
                hours = diff.seconds // 3600
                minutes = (diff.seconds % 3600) // 60
                duration = f"{hours}:{minutes:02d}"
            else:
                duration = "0:00"
            result.append({
                "operator": "OUIGO",
                "train_type": "OUIGO",
                "departure": dep_ts,
                "arrival": arr_ts,
                "duration": duration,
                "price": float(price),
                "available": True,
            })
        return result
    
if __name__ == "__main__":
    scraper = OuigoScraper()
    trains = scraper.get_trains("Madrid", "Valencia", "2026-08-15")
    for train in trains:
        print(train)

    