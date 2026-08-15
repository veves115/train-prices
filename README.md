# Monitor de Precios de Trenes Madrid → Valencia

Proyecto personal de monitorización de precios de billetes de tren entre **Madrid y Valencia** con los tres operadores de alta velocidad que cubren la ruta: **Renfe (AVE/Avlo)**, **iryo** y **OUIGO**.

El monitor consulta los precios automáticamente, detecta bajadas, y envía alertas por email cuando el precio cae por debajo de un umbral o cuando se detecta una bajada de precio. Construido como proyecto de aprendizaje desde cero.

## Características

- **3 scrapers independientes**: Renfe, iryo y OUIGO, cada uno con su propia API/protocolo.
- **Precio mínimo por operador** con histórico persistente (`precios.json`) para detectar bajadas/subidas.
- **Alertas por email** (Gmail SMTP) con reglas inteligentes:
  - Email **inmediato** si se detecta una bajada de precio.
  - Email **resumen semanal** si no hay bajadas (configurable).
  - Alerta cuando el precio cae por debajo del **umbral** configurado.
- **Descuentos configurables** (ej. Verano Joven 50% con tope de 30€ por billete) informados junto al precio normal.
- **Ida y vuelta en conjunto**: consulta también la vuelta y muestra el total combinado.
- **Fechas automáticas**: consulta siempre el próximo fin de semana (ida = viernes, vuelta = domingo), sin fechas obsoletas.
- **Histórico auto-reseteado** cuando cambia la fecha de viaje (evita falsas alarmas de "bajó/subió" entre fechas distintas).
- **Cron horario**: comprueba precios cada hora en segundo plano.

## Estructura del proyecto

```
train-prices/
├── .env                     # Configuración (credenciales, ruta, fechas, umbral)
├── .gitignore               # Excluye .env, .md, referencias, logs
└── tren-monitor/
    ├── monitor.py           # Orquestador principal + lógica de alertas
    ├── config.py            # Carga de configuración desde .env
    ├── alertas.py           # Envío de emails SMTP
    ├── precios.json         # Histórico de precios mínimos (auto-generado)
    ├── ultimo_email.json    # Fecha del último email enviado (auto-generado)
    ├── requirements.txt     # Dependencias
    └── scrapers/
        ├── renfe.py         # Scraper Renfe (protocolo DWR)
        ├── iryo.py          # Scraper iryo (API pública b2c)
        ├── ouigo.py         # Scraper OUIGO (API interna)
        └── __init__.py
```

## Instalación

```bash
cd train-prices/tren-monitor
pip install -r requirements.txt
```

Copiar `.env.example` a `.env` en el directorio **padre** (`train-prices/.env`) y configurarlo.

## Configuración (.env)

| Variable | Descripción | Ejemplo |
|---|---|---|
| `GMAIL_USER` | Cuenta Gmail que envía | `pabloarescol@gmail.com` |
| `GMAIL_APP_PASSWORD` | App Password de Gmail (2FA) | `xxxx xxxx xxxx xxxx` |
| `DESTINO_EMAIL` | Email receptor de alertas | `pabloarescol@gmail.com` |
| `REMITENTE_NOMBRE` | Nombre visible del remitente | `Monitor de Trenes` |
| `UMBRAL_PRECIO` | Umbral de alerta en euros | `30` |
| `ORIGEN` / `DESTINO` | Ruta | `Madrid` / `Valencia` |
| `FECHA_IDA` / `FECHA_VUELTA` | Vacías = auto (próximo viernes + domingo) | `15/09/2026` |
| `DESCUENTOS` | JSON de descuentos a informar | `[{"nombre":"Verano Joven","porcentaje":50,"tope_euros":30}]` |
| `EMAIL_INTERVALO_DIAS` | Días mínimos entre emails | `7` |
| `INTERVALO_SEGUNDOS` | Intervalo en modo bucle | `3600` |

> **Importante**: Gmail exige un *App Password* (activar 2FA en la cuenta) y el `.env` debe estar en `train-prices/.env` (directorio padre), porque `config.py` usa `load_dotenv()` que busca hacia arriba. El `.env` **nunca se sube a git**.

## Uso

```bash
# IMPORTANTE: primero entrar a la carpeta del proyecto
cd tren-monitor

# Una sola comprobación (usado por el cron)
python monitor.py --run-once

# Modo bucle continuo (según INTERVALO_SEGUNDOS)
python monitor.py

# Probar un scraper individual (¡ojo: es "python", no "pyhton"!)
python -m scrapers.renfe
python -m scrapers.ouigo
python -m scrapers.iryo
```

### Cron (una vez a la hora)

```bash
crontab -e
```

```
0 * * * * cd /home/pablo/Escritorio/train-prices/tren-monitor && /usr/bin/python3 monitor.py --run-once >> monitor.log 2>&1
```

### Docker (alternativa al cron)

El proyecto incluye `Dockerfile` (basado en **Fedora**, ver nota más abajo) y `docker-compose.yml` en la raíz del repo. El contenedor lee el `.env` automáticamente y persiste `precios.json`, `ultimo_email.json` y `monitor.log` en el volumen.

```bash
cd train-prices
docker compose up -d          # arranca en segundo plano (comprueba cada hora en bucle)
docker compose logs -f        # ver el log en vivo
docker compose down           # detener
docker compose restart        # reiniciar tras cambiar el .env
```

El modo bucle del contenedor (`INTERVALO_SEGUNDOS=3600`) sustituye al cron: no hace falta crontab en el equipo que lo ejecuta.

## Formato normalizado de trenes

Los tres scrapers devuelven una lista de diccionarios con la misma estructura:

```json
{
  "operator": "RENFE",
  "train_type": "AVLO",
  "departure": "06:30",
  "arrival": "08:34",
  "duration": "2:04",
  "price": 9.0,
  "available": true
}
```

## Los tres scrapers (métodos usados)

### Renfe — protocolo DWR

La web de venta de Renfe usa **DWR** (Direct Web Remoting), un protocolo de llamadas RPC que envía payloads de texto plano con un formato propio. La implementación replica 4 pasos:

1. **PASO 0** — `POST buscarTren.do` con un formulario de búsqueda + cookie `Search` (JSON con origen/destino/pasajeros). Sin ella, el servidor rechaza la petición (error U014).
2. **PASO 1** — `POST __System.generateId.dwr` → devuelve el **token de sesión** (`scriptSessionId`), que se guarda como cookie `DWRSESSIONID`. El token se extrae con `r.text.split('"')[5]` (3er argumento de `handleCallback`).
3. **PASO 2** — `POST buyEnlacesManager.actualizaObjetosSesion` → inicializa la sesión de búsqueda.
4. **PASO 3** — `POST trainEnlacesManager.getTrainsList` → devuelve la lista de trenes envuelta en `r.handleCallback("3","0",{...})`.

La respuesta es **JS inválido para JSON estándar** (sin comillas en claves), así que se extrae el objeto con regex y se parsea con **`json5`**:

```python
m = re.search(r"r\.handleCallback\([^,]+,\s*[^,]+,\s*(\{.*\}\);", text, re.DOTALL)
return json5.loads(m.group(1))
```

Estructura real de la respuesta: `listadoTrenes` → lista de 1 "viaje" → `listviajeViewEnlaceBean` → lista de trenes con `tipoTrenUno`, `tarifaMinima` (coma decimal), `duracionViajeTotalEnMinutos`, `horaSalida`, `horaLlegada`, `completo`.

### OUIGO — API interna JSON

La app usa una API JSON con token:
1. `POST /api/Token/login` con credenciales públicas (`ouigo.web`) → devuelve `token`.
2. `POST /api/Sale/journeysearch` con el token en `Authorization: Bearer`.

La fecha se convierte a `YYYY-MM-DD`. Los precios con `price: null` se descartan.

### iryo — API pública b2c

1. `GET /b2c/config/sales-channel` → devuelve `cfgToken` (clave de sesión efímera).
2. `POST /b2c/availability/search` con el token, códigos de estación y pasajero.

Requería la cabecera `ocp-apim-subscription-key` y `request-channel: WEB`. El precio mínimo de cada tren es el `min()` de los bundles de la ruta; si una ruta no tiene bundles, el tren se descarta (evita `price: None`).

> **Aviso de fragilidad**: iryo filtra por fingerprint TLS del cliente (JA3). Funciona con Python sobre Fedora, pero falla con 403 desde Debian u otros stacks (incluso `curl`). Por eso el Dockerfile usa **Fedora** como imagen base. Si un día deja de funcionar en otro sistema, la causa será este bloqueo, no el código.

## Decisiones de diseño y problemas resueltos

### Método de trabajo
Proyecto construido por pasos (módulos 1-6): cada módulo fue un reto guiado — primero explorar qué pide el endpoint, luego escribir el código propio, y verificar contra la respuesta real. Los fallos se diagnostican con la salida real de las APIs.

### Problemas encontrados y sus soluciones

| Problema | Síntoma | Solución |
|---|---|---|
| Cookie de búsqueda faltante | Error U014 de Renfe | PASO 0: `POST buscarTren.do` y fijar cookie `Search` con JSON |
| Token DWR mal formado | "CSRF Security Error" en PASO 2 | El `scriptSessionId` debe ser `token/1234567890-1234567890`; no importar `token` de la librería stdlib |
| Claves con mayúsculas/minúsculas distintas | `KeyError` al parsear | La clave real es `listviajeViewEnlaceBean` (minúscula), no la intuida |
| Precios con coma decimal | `float()` falla | `float(tren["tarifaMinima"].replace(",", "."))` |
| Renfe no devuelve precios para alguna fecha | `price: None` rompía `sorted()` | Filtrar trenes sin precio (Renfe e iryo); además el monitor filtra `None` como defensa |
| Fecha en formato incorrecto | iryo devolvía 400 con `dd/mm/yyyy` | Normalizar a `YYYY-MM-DD` en OUIGO e iryo (Renfe usa `dd/mm/yyyy` URL-encoded con `%2F`) |
| Demasiados emails | Bandeja saturada (1/hora con precios bajo umbral) | `EMAIL_INTERVALO_DIAS` + regla: bajada real → email inmediato; si no, uno semanal |
| Fechas obsoletas | Consultaba siempre la fecha fija del `.env` | Fechas auto: próximo viernes (ida) + domingo (vuelta), vaciando `FECHA_IDA`/`FECHA_VUELTA` |
| Falsos "bajó/subió" al cambiar de fecha | Histórico comparaba precios de fechas distintas | Guardar `_fecha` en `precios.json` y resetear al cambiar la fecha |
| Email que parece spam | Gmail muestra la cuenta real | `REMITENTE_NOMBRE` para nombre visible; la cuenta emisora no puede falsearse en Gmail |
| Archivos perdidos del proyecto | Desaparecieron sin causa | **Commit git inicial** tras el incidente; `.gitignore` excluye `.env`, `*.md`, referencias y logs |
| iryo da 403 solo dentro de Docker | "Ha ocurrido un problema" (403) en el GET del token | El WAF de iryo bloquea por **fingerprint TLS (JA3)**: funciona con Fedora/OpenSSL 3.5.7 pero no con Debian/OpenSSL 3.5.6 ni con `curl`. Solución: imagen base **Fedora** en el Dockerfile (verificado: GET y POST con 200). `curl_cffi` con `impersonate` NO resuelve (el POST sigue 403) |

### Decisiones destacadas

- **Sin base de datos**: el histórico es un simple JSON (`precios.json`), suficiente para este caso y legible a mano.
- **El monitor no se rompe si falla un scraper**: cada operador se envuelve en `try/except` y se refleja "ERROR" en el email, siguiendo con el resto.
- **El descuento se aplica por billete**: el tope de 30€ de Verano Joven es por trayecto, así que en ida y vuelta se descuentan los dos tramos por separado (no el total).
- **El umbral compara el precio normal**: el precio descontado genera alertas propias pero no sustituye al precio real.
- **Contraseñas nunca en git**: el `.env` (con App Password) está en `.gitignore`.

## Salida de ejemplo (email)

```
Monitor de precios Madrid → Valencia - 21/08/2026
==================================================

--- Renfe ---
  AVLO          06:30  08:34    9.00€  Disponible
  AVE           07:30  09:30   20.35€  Disponible
  ...
  >> Con descuento: Verano Joven: 4.50€
  >> BAJÓ 3.00€ (antes 12.00€, ahora 9.00€)

--- OUIGO ---
  OUIGO         07:15  09:09    9.00€  Disponible
  ...

--- iryo ---
  06132         13:30  15:24   36.67€  Disponible
  ...

IDA Y VUELTA EN CONJUNTO (vuelta: 23/08/2026)
  Renfe: ida 9.00€ + vuelta 13.00€ = 22.00€
    Con descuento: Verano Joven: 11.00€

Última actualización: 21/08/2026 12:00
```

## Notas técnicas

- Python 3.10+ (usa `str | None` en type hints).
- Dependencias: `httpx`, `python-dotenv`, `json5`.
- El monitor registra en `ultimo_email.json` cuándo se envió el último email para respetar `EMAIL_INTERVALO_DIAS`. Si quieres forzar un email (p.ej. tras una bajada fuerte), borra ese archivo.
- Las claves de API de iryo/OUIGO son públicas (las usan las propias webs/aplicaciones); pueden cambiar sin aviso y requieren revisar el scraper.
