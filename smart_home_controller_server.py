# ======================================
#   SMART HOME CONTROLLER MCP SERVER
# ======================================

"""
TOOL MCP DISPONIBILI:
----------------------
REPORT E STATO:
1. get_smart_home_report(city)           -> Genera report completo: azioni automatiche, stato dispositivi, 
                                            dati meteo (DuckDB) e qualità aria (CSV)
2. get_device_state()                    -> Restituisce stato attuale di tutti i dispositivi simulati

CONTROLLO MANUALE DISPOSITIVI:
3. set_manual_thermostat(temp_c)         -> Imposta manualmente temperatura termostato
4. set_windows(state)                    -> Apre o chiude finestre ('open' / 'closed')
5. control_purifier(level)               -> Controlla purificatore ('low' / 'high' / 'off')
6. control_dehumidifier(state)           -> Controlla deumidificatore ('on' / 'off')
"""

# ============================
# IMPORT LIBRERIE
# ============================
from fastmcp import FastMCP
import os
import pandas as pd
import duckdb 
from datetime import datetime, date
from typing import List, Dict, Optional

# ============================
# CONFIGURAZIONE PATH
# ============================
BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')

# CSV per qualità dell'aria
REALTIME_CSV = os.path.join(BASE_DIR, "air_quality.csv")

# Database meteo (DuckDB)
DB_NAME = os.path.join(BASE_DIR, "weather_data.duckdb") 

# ============================
# INIZIALIZZAZIONE SERVER MCP
# ============================
mcp = FastMCP("smart_home_controller_server")

# ============================
# STATO SIMULATO DISPOSITIVI
# ============================
_state = {
    "thermostat": {"set_point": None, "mode": "off"},  
    "windows": "closed",                                
    "purifier": "off",                                  
    "dehumidifier": "off"                               
}

# ============================
# FUNZIONI CONTROLLO DISPOSITIVI
# ============================
def set_thermostat(temp_c: float):
    """Imposta il termostato su una temperatura specifica."""
    _state['thermostat']['set_point'] = float(temp_c)
    _state['thermostat']['mode'] = 'heating' if temp_c < 20 else 'cooling'

def close_windows():
    """Chiude le finestre."""
    _state['windows'] = 'closed'

def open_windows():
    """Apre le finestre."""
    _state['windows'] = 'open'

def activate_purifier(level: str = 'low'):
    """Attiva il purificatore al livello specificato."""
    _state['purifier'] = level

def activate_dehumidifier():
    """Attiva il deumidificatore."""
    _state['dehumidifier'] = 'on'

# ============================
# UTILITY FUNCTIONS
# ============================
def _safe_float(v, default=None):
    """Converte valori in float in sicurezza."""
    try:
        return float(v)
    except Exception:
        return default

# ============================
# LETTURA QUALITÀ ARIA DA CSV
# ============================
def read_latest_air_quality(city: str) -> Dict:
    """
    Legge dal CSV l'ultimo rilevamento disponibile per la città indicata.
    
    Parametri:
    - city: nome città
    
    Ritorna: dizionario con dati qualità aria (AQI, inquinanti, meteo)
    """
    if not os.path.exists(REALTIME_CSV):
        return {}

    try:
        df = pd.read_csv(REALTIME_CSV)

        # Filtra per città
        df_city = df[df["city"].str.lower() == city.lower()]
        if df_city.empty:
            return {}

        # Converte timestamp e prende la riga più recente
        df_city["timestamp"] = pd.to_datetime(df_city["timestamp"], errors='coerce')
        last = df_city.sort_values("timestamp", ascending=False).iloc[0]

        return {
            "aqi": last.get("aqi"),
            "pm25": last.get("pm25"),
            "pm10": last.get("pm10"),
            "o3": last.get("o3"),
            "temperature": last.get("temperature"),
            "humidity": last.get("humidity"),
            "wind": last.get("wind"),
            "no2": last.get("no2"),
            "so2": last.get("so2"),
            "co": last.get("co"),
        }

    except Exception:
        return {}

# ============================
# LETTURA METEO DA DUCKDB
# ============================
def fetch_latest_weather(city: str) -> Dict:
    """
    Estrae gli ultimi dati meteo dal database DuckDB.
    
    Include dati meteo correnti e livelli di rischio polline.
    
    Parametri:
    - city: nome città
    
    Ritorna: dizionario con dati meteo e pollini
    """
    try:
        conn = duckdb.connect(database=DB_NAME, read_only=True)

        # Estrae dati meteo correnti
        cur = conn.execute(
            """
            SELECT city, country, temperature_c, condition_text, wind_kph, humidity, last_updated 
            FROM current_weather_data 
            WHERE LOWER(city) = LOWER(?) 
            ORDER BY api_timestamp DESC 
            LIMIT 1
            """,
            (city,)
        )
        row = cur.fetchone()
        
        # Estrae dati polline
        cur_pollen = conn.execute(
            """
            SELECT (hazel + alder + birch + oak + grass + mugwort + ragweed) AS total_pollen_risk
            FROM pollen_data 
            WHERE LOWER(city) = LOWER(?)
            ORDER BY api_timestamp DESC 
            LIMIT 1
            """,
            (city,)
        )
        row_pollen = cur_pollen.fetchone()
        conn.close()

        if not row:
            return {}

        result = {
            "city": row[0],
            "country": row[1],
            "temperature_c": row[2],
            "condition_text": row[3],
            "wind_kph": row[4],
            "humidity": row[5],
            "last_updated": row[6],
            "pollen_risk_sum": row_pollen[0] if row_pollen and row_pollen[0] is not None else 0.0 
        }

        return result

    except Exception:
        return {}

def fetch_forecast(city: str, days: int = 3) -> List[Dict]:
    """
    Estrae la previsione meteo dei prossimi N giorni dal database DuckDB.
    
    Parametri:
    - city: nome città
    - days: numero giorni di previsione (default: 3)
    
    Ritorna: lista dizionari con previsioni giornaliere
    """
    out = []
    try:
        conn = duckdb.connect(database=DB_NAME, read_only=True)

        today = date.today().isoformat()

        cur = conn.execute(
            """
            SELECT forecast_date, max_temp_c, avg_humidity, max_wind_kph, chance_of_rain, condition_text 
            FROM forecast_data 
            WHERE LOWER(city) = LOWER(?) AND forecast_date >= ? 
            ORDER BY forecast_date ASC 
            LIMIT ?
            """,
            (city, today, days)
        )
        rows = cur.fetchall()
        conn.close()

        for r in rows:
            out.append({
                'forecast_date': r[0],
                'max_temp_c': r[1],
                'avg_humidity': r[2],
                'max_wind_kph': r[3],
                'chance_of_rain': r[4],
                'condition_text': r[5]
            })

    except Exception:
        pass

    return out

# ============================
# RULES ENGINE - AUTOMAZIONE
# ============================
def evaluate_rules(city: str) -> List[str]:
    """
    Applica le regole della Smart Home usando dati da DuckDB e CSV.
    
    Regole implementate:
    - Chiude finestre se: PM2.5 alto, pioggia prevista, troppo freddo, rischio polline alto
    - Regola termostato: riscaldamento se <15°C, raffreddamento se >28°C, off altrimenti
    - Attiva deumidificatore se umidità >75%
    - Attiva purificatore se PM2.5 elevato (high >35, low >20)
    
    Parametri:
    - city: nome città
    
    Ritorna: lista azioni automatiche eseguite
    """
    actions = []

    air = read_latest_air_quality(city)
    weather = fetch_latest_weather(city)
    forecast = fetch_forecast(city, days=1)

    pm25 = _safe_float(air.get('pm25'))
    temp = _safe_float(weather.get('temperature_c'))
    hum = _safe_float(weather.get('humidity'))
    pollen_risk = _safe_float(weather.get('pollen_risk_sum'))

    # --- GESTIONE FINESTRE ---
    rain = 0
    if forecast:
        rain = _safe_float(forecast[0].get('chance_of_rain'), 0)

    reasons = []
    if (pm25 and pm25 > 35):
        reasons.append('high_pm25')
    if (rain >= 50):
        reasons.append('rain_forecast')
    if (temp is not None and temp < 15):
        reasons.append('too_cold_outside')
    if pollen_risk is not None and pollen_risk > 3.0: 
        reasons.append(f'high_pollen_risk (sum: {pollen_risk})') 

    if reasons:
        close_windows()
        actions.append(f'close_windows (reasons: {", ".join(reasons)})')
    else:
        if _state['windows'] != 'open':
            open_windows()
            actions.append('open_windows (safe_conditions)')

    # --- GESTIONE TERMOSTATO ---
    if temp is not None:
        if temp < 15:
            set_thermostat(21)
            actions.append('set_thermostat:21 (heating)')
        elif temp > 28:
            set_thermostat(20)
            actions.append('set_thermostat:20 (cooling)')
        else:
            _state['thermostat']['mode'] = 'off'
            actions.append('thermostat_off')

    # --- GESTIONE DEUMIDIFICATORE ---
    if hum and hum > 75:
        activate_dehumidifier()
        actions.append('activate_dehumidifier')
    else:
        _state['dehumidifier'] = 'off'

    # --- GESTIONE PURIFICATORE ---
    if pm25:
        if pm25 > 35:
            activate_purifier('high')
            actions.append('activate_purifier:high')
        elif pm25 > 20:
            activate_purifier('low')
            actions.append('activate_purifier:low')
        else:
            _state['purifier'] = 'off'
            actions.append('purifier_off')

    if not actions:
        actions.append('none')

    return actions

# ============================
# TOOL MCP - REPORT E STATO
# ============================

@mcp.tool()
def get_smart_home_report(city: str) -> str:
    """
    TOOL 1: Genera un report completo della Smart Home.
    
    Include:
    - Azioni automatiche eseguite (chiusura finestre, termostato, purificatore, ecc.)
    - Stato aggiornato di tutti i dispositivi
    - Dati qualità aria più recenti (da CSV)
    - Dati meteo attuali (da DuckDB)
    
    Parametri:
    - city: nome città
    
    Ritorna: stringa formattata con report completo
    """
    actions = evaluate_rules(city)
    air = read_latest_air_quality(city)
    weather = fetch_latest_weather(city)
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M')

    lines = [f"Smart Home Report — {city} — {now_str}"]
    lines.append("Azioni automatiche eseguite:")
    lines.extend([f" - {a}" for a in actions])
    lines.append("---")
    lines.append("Stato dispositivi:")
    lines.append(f" - Termostato: {_state['thermostat']['mode']} (set_point={_state['thermostat']['set_point']})")
    lines.append(f" - Finestre: {_state['windows']}")
    lines.append(f" - Purificatore: {_state['purifier']}")
    lines.append(f" - Deumidificatore: {_state['dehumidifier']}")
    lines.append("---")
    lines.append(f"Dati aria ultimi rilevati (CSV): {air}")
    lines.append(f"Dati meteo attuali (DuckDB): {weather}")

    return "\n".join(lines)

@mcp.tool()
def get_device_state() -> dict:
    """
    TOOL 2: Restituisce lo stato attuale di tutti i dispositivi simulati.
    
    Include:
    - Termostato: temperatura impostata e modalità (heating/cooling/off)
    - Finestre: stato (open/closed)
    - Purificatore: livello (off/low/high)
    - Deumidificatore: stato (on/off)
    
    Ritorna: dizionario con stato completo dispositivi
    """
    return _state.copy()

# ============================
# TOOL MCP - CONTROLLO MANUALE
# ============================

@mcp.tool()
def set_manual_thermostat(temp_c: float) -> str:
    """
    TOOL 3: Imposta manualmente la temperatura del termostato.
    
    Imposta automaticamente la modalità:
    - heating se temp < 20°C
    - cooling se temp >= 20°C
    
    Parametri:
    - temp_c: temperatura desiderata in Celsius
    
    Ritorna: messaggio conferma con temperatura e modalità
    """
    set_thermostat(temp_c)
    return f"Termostato impostato a {temp_c}°C, modalità {_state['thermostat']['mode']}"

@mcp.tool()
def set_windows(state: str) -> str:
    """
    TOOL 4: Apre o chiude le finestre manualmente.
    
    Parametri:
    - state: 'open' per aprire, 'closed' per chiudere
    
    Ritorna: messaggio conferma o errore se stato non valido
    """
    if state.lower() == 'open':
        open_windows()
        return "Finestre aperte"
    elif state.lower() == 'closed':
        close_windows()
        return "Finestre chiuse"
    else:
        return "Valore non valido: scegli 'open' o 'closed'"

@mcp.tool()
def control_purifier(level: str) -> str:
    """
    TOOL 5: Controlla il purificatore d'aria.
    
    Livelli disponibili:
    - 'low': filtrazione bassa (PM2.5 moderato 20-35)
    - 'high': filtrazione alta (PM2.5 elevato >35)
    - 'off': spegne il purificatore
    
    Parametri:
    - level: livello purificatore ('low' / 'high' / 'off')
    
    Ritorna: messaggio conferma o errore se livello non valido
    """
    if level.lower() in ['low', 'high']:
        activate_purifier(level.lower())
        return f"Purificatore attivato livello {level.lower()}"
    elif level.lower() == 'off':
        _state['purifier'] = 'off'
        return "Purificatore spento"
    else:
        return "Valore non valido: scegli 'low', 'high', 'off'"

@mcp.tool()
def control_dehumidifier(state: str) -> str:
    """
    TOOL 6: Controlla il deumidificatore.
    
    Utile quando l'umidità supera il 75% per prevenire muffe e condensa.
    
    Parametri:
    - state: 'on' per accendere, 'off' per spegnere
    
    Ritorna: messaggio conferma o errore se stato non valido
    """
    if state.lower() == 'on':
        activate_dehumidifier()
        return "Deumidificatore acceso"
    elif state.lower() == 'off':
        _state['dehumidifier'] = 'off'
        return "Deumidificatore spento"
    else:
        return "Valore non valido: scegli 'on' o 'off'"

# ============================
# AVVIO SERVER MCP
# ============================
if __name__ == "__main__":
    mcp.run(transport="stdio")