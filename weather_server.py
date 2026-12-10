# ======================================
#   WEATHER MCP SERVER
# ======================================

"""
TOOL MCP DISPONIBILI:
----------------------
RACCOLTA DATI METEO E AMBIENTALI:
1. get_current_weather(q, aqi, lang)                 -> Ottiene il meteo attuale di una città e salva i dati nel DB
2. get_forecast_weather(q, days, aqi, alerts, lang)  -> Ottiene le previsioni meteo fino a 14 giorni e salva i dati nel DB
3. get_pollen_weather(q, lang)                       -> Ottiene i dati dei pollini attuali e salva nel DB
4. get_weather_alerts(q, lang)                       -> Ottiene allerte meteo attuali (non salva nel DB)
5. get_astronomy(q, dt)                              -> Ottiene dati astronomici (alba, tramonto, luna) senza salvare
6. get_air_quality(q, lang)                          -> Ottiene i dati sulla qualità dell'aria e salva nel DB

ANALISI DATI SALVATI:
7. get_weather_summary(city)                         -> Restituisce statistiche aggregate del meteo salvato nel DB
8. get_air_quality_summary(city)                     -> Restituisce statistiche storiche della qualità dell'aria

VISUALIZZAZIONI GRAFICHE:
9. plot_temperature_trend(city)                      -> Crea un grafico dei trend di temperatura
10. plot_air_quality_comparison(city)                -> Crea un grafico comparativo della qualità dell'aria

UTILITY:
11. clear_weather_database()                         -> Svuota tutte le tabelle del database mantenendo le strutture
"""

# ============================
# IMPORT LIBRERIE
# ============================
import httpx
from fastmcp import FastMCP
from fastmcp.utilities.types import Image
from PIL import Image as PILImage
from dotenv import load_dotenv
import os
import json
import datetime
import duckdb
import matplotlib.pyplot as plt
import matplotlib.dates as mdates 
import pandas as pd


# ============================
# CARICAMENTO VARIABILI AMBIENTE
# ============================
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

WEATHER_API_KEY = os.getenv("WEATHER_API_KEY")
WEATHER_BASE = "https://api.weatherapi.com/v1"

# ============================
# INIZIALIZZAZIONE SERVER MCP
# ============================
mcp = FastMCP("weather_server")

# ============================
# CONFIGURAZIONE DATABASE DUCKDB
# ============================
DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
DB_NAME = os.path.join(DB_DIR, "weather_data.duckdb")

if not os.path.exists(DB_DIR):
    os.makedirs(DB_DIR, exist_ok=True)

PLOTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'plots')
if not os.path.exists(PLOTS_DIR):
    os.makedirs(PLOTS_DIR, exist_ok=True)
    
# ============================
# INIZIALIZZAZIONE DATABASE
# ============================
def init_db():
    """Connette a DuckDB e crea tutte le tabelle se non esistono."""
    con = duckdb.connect(database=DB_NAME)

    # Tabella meteo corrente
    con.execute("""
    CREATE TABLE IF NOT EXISTS current_weather_data (
        city VARCHAR,
        country VARCHAR,
        latitude DOUBLE,
        longitude DOUBLE,
        temperature_c DOUBLE,
        feelslike_c DOUBLE,
        avg_temp_c DOUBLE,
        condition_text VARCHAR,
        wind_kph DOUBLE,
        humidity INTEGER,
        last_updated VARCHAR,
        api_timestamp TIMESTAMP NOT NULL
    )
    """)

    # Tabella previsioni 
    con.execute("""
    CREATE TABLE IF NOT EXISTS forecast_data (
        city VARCHAR,
        forecast_date DATE,
        max_temp_c DOUBLE,
        min_temp_c DOUBLE,
        avg_temp_c DOUBLE,
        avg_humidity INTEGER,
        max_wind_kph DOUBLE,
        chance_of_rain DOUBLE,
        condition_text VARCHAR,
        api_timestamp TIMESTAMP NOT NULL
    )
    """)

    # Tabella pollini
    con.execute("""
    CREATE TABLE IF NOT EXISTS pollen_data (
        city VARCHAR,
        hazel DOUBLE,
        alder DOUBLE,
        birch DOUBLE,
        oak DOUBLE,
        grass DOUBLE,
        mugwort DOUBLE,
        ragweed DOUBLE,
        last_updated VARCHAR,
        api_timestamp TIMESTAMP NOT NULL
    )
    """)

    # Tabella qualità dell'aria
    con.execute("""
    CREATE TABLE IF NOT EXISTS air_quality_data (
        city VARCHAR,
        co DOUBLE,
        o3 DOUBLE,
        no2 DOUBLE,
        so2 DOUBLE,
        pm2_5 DOUBLE,
        pm10 DOUBLE,
        us_epa_index INTEGER,
        gb_defra_index INTEGER,
        api_timestamp TIMESTAMP NOT NULL
    )
    """)

    con.close()

init_db()

# ============================
# UTILITY FUNCTIONS
# ============================
def now_timestamp():
    """Restituisce il timestamp attuale come oggetto datetime."""
    return datetime.datetime.now()

# ============================
# FUNZIONI SALVATAGGIO DATABASE
# ============================
def save_current_weather_data(data: dict):
    """Salva i dati meteo attuali nel database."""
    con = duckdb.connect(database=DB_NAME)
    location = data.get('location', {})
    current = data.get('current', {})
    temp = current.get('temp_c')
    feels = current.get('feelslike_c')
    avg_temp = (temp + feels) / 2 if temp is not None and feels is not None else None
    
    con.execute("""
        INSERT INTO current_weather_data VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        location.get("name"),
        location.get("country"),
        location.get("lat"),
        location.get("lon"),
        temp,
        feels,
        avg_temp,
        current.get('condition', {}).get('text'),
        current.get('wind_kph'),
        current.get('humidity'),
        current.get('last_updated'),
        now_timestamp()
    ))
    con.close()

def save_forecast_data(data: dict):
    """Salva i dati di previsione multi-giorno nel database."""
    con = duckdb.connect(database=DB_NAME)
    location = data.get('location', {})
    city = location.get('name')
    forecast_days = data.get('forecast', {}).get('forecastday', [])
    
    timestamp = now_timestamp()
    data_to_insert = []

    for day_entry in forecast_days:
        day = day_entry.get('day', {})

        data_to_insert.append((
            city,
            day_entry.get('date'),
            day.get('maxtemp_c'),
            day.get('mintemp_c'),
            day.get('avgtemp_c'),
            day.get('avghumidity'),
            day.get('maxwind_kph'),
            day.get('daily_chance_of_rain'),
            day.get('condition', {}).get('text'),
            timestamp   
        ))

    if data_to_insert:
        con.executemany("""
            INSERT INTO forecast_data (
                city, forecast_date, max_temp_c, min_temp_c, avg_temp_c,
                avg_humidity, max_wind_kph, chance_of_rain, condition_text, api_timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, data_to_insert)
        
    con.close()


def save_pollen_data(data: dict):
    """Salva i dati sui pollini nel database."""
    con = duckdb.connect(database=DB_NAME)
    location = data.get("location", {})
    current = data.get("current", {})
    pollen = current.get("air_quality", {}).get("pollen", {}) if current.get("air_quality") else {}
    
    con.execute("""
        INSERT INTO pollen_data VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        location.get('name'),
        pollen.get("Hazel"),
        pollen.get("Alder"),
        pollen.get("Birch"),
        pollen.get("Oak"),
        pollen.get("Grass"),
        pollen.get("Mugwort"),
        pollen.get("Ragweed"),
        current.get("last_updated"),
        now_timestamp()
    ))
    con.close()

def save_air_quality_data(data: dict):
    """Estrae e salva i dati di qualità dell'aria nel database."""
    con = duckdb.connect(database=DB_NAME)
    location = data.get("location", {})
    current = data.get("current", {})
    aqi = current.get("air_quality", {}) if current else {}
    
    con.execute("""
        INSERT INTO air_quality_data VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        location.get("name"),
        aqi.get("co"),
        aqi.get("o3"),
        aqi.get("no2"),
        aqi.get("so2"),
        aqi.get("pm2_5"),
        aqi.get("pm10"),
        aqi.get("us-epa-index"),
        aqi.get("gb-defra-index"),
        now_timestamp()
    ))
    con.close()

# ============================
# TOOL MCP - RACCOLTA DATI
# ============================

@mcp.tool()
async def get_current_weather(q: str = "Rome", aqi: str = "yes", lang: str = "it") -> str:
    """
    TOOL 1: Ottiene il meteo attuale di una città.
    Salva temperatura, umidità, vento, condizioni meteo nel database.
    
    Parametri:
    - q: nome città o coordinate (default: "Rome")
    - aqi: include qualità dell'aria (default: "yes")
    - lang: lingua risposta (default: "it")
    """
    url = f"{WEATHER_BASE}/current.json?key={WEATHER_API_KEY}&q={q}&aqi={aqi}&lang={lang}"
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(url, timeout=10)
            r.raise_for_status()
            data = r.json()
            save_current_weather_data(data)
            return json.dumps(data, indent=4)
        except Exception as e:
            return f"WeatherAPI current error: {type(e).__name__}"

@mcp.tool()
async def get_forecast_weather(q: str = "Rome", days: int = 3, aqi: str = "yes", alerts: str = "yes", lang: str = "it") -> str:
    """
    TOOL 2: Ottiene le previsioni meteo per i prossimi giorni (fino a 14).
    Salva temperatura massima, umidità, vento, probabilità pioggia nel database.
    
    Parametri:
    - q: nome città (default: "Rome")
    - days: numero giorni previsione 1-14 (default: 3)
    - aqi: include qualità dell'aria (default: "yes")
    - alerts: include allerte meteo (default: "yes")
    - lang: lingua risposta (default: "it")
    """
    url = f"{WEATHER_BASE}/forecast.json?key={WEATHER_API_KEY}&q={q}&days={days}&aqi={aqi}&alerts={alerts}&lang={lang}"
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(url, timeout=10)
            r.raise_for_status()
            data = r.json()
            save_forecast_data(data)
            return json.dumps(data, indent=4)
        except Exception as e:
            return f"WeatherAPI forecast error: {type(e).__name__}"

@mcp.tool()
async def get_pollen_weather(q: str = "Rome", lang: str = "it") -> str:
    """
    TOOL 3: Ottiene i livelli di pollini attuali per una città.
    Salva dati su Hazel, Alder, Birch, Oak, Grass, Mugwort, Ragweed nel database.
    
    Parametri:
    - q: nome città (default: "Rome")
    - lang: lingua risposta (default: "it")
    """
    url = f"{WEATHER_BASE}/current.json?key={WEATHER_API_KEY}&q={q}&aqi=yes&lang={lang}"
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(url, timeout=10)
            r.raise_for_status()
            data = r.json()
            save_pollen_data(data)
            return json.dumps(data, indent=4)
        except Exception as e:
            return f"Pollen API error: {type(e).__name__}"

@mcp.tool()
async def get_weather_alerts(q: str = "Rome", lang: str = "it") -> str:
    """
    TOOL 4: Ottiene allerte meteo attive per una città.
    Non salva dati nel database, restituisce solo informazioni correnti.
    
    Parametri:
    - q: nome città (default: "Rome")
    - lang: lingua risposta (default: "it")
    """
    url = f"{WEATHER_BASE}/alerts.json?key={WEATHER_API_KEY}&q={q}&lang={lang}"
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(url, timeout=10)
            r.raise_for_status()
            return json.dumps(r.json(), indent=4)
        except Exception as e:
            return f"WeatherAPI alerts error: {type(e).__name__}"

@mcp.tool()
async def get_astronomy(q: str = "Rome", dt: str = None) -> str:
    """
    TOOL 5: Ottiene dati astronomici (alba, tramonto, fasi lunari).
    Non salva dati nel database, restituisce solo informazioni correnti.
    
    Parametri:
    - q: nome città (default: "Rome")
    - dt: data formato YYYY-MM-DD (default: oggi)
    """
    date_param = dt or datetime.datetime.now().strftime("%Y-%m-%d")
    url = f"{WEATHER_BASE}/astronomy.json?key={WEATHER_API_KEY}&q={q}&dt={date_param}"
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(url, timeout=10)
            r.raise_for_status()
            return json.dumps(r.json(), indent=4)
        except Exception as e:
            return f"Astronomy API error: {type(e).__name__}"

@mcp.tool()
async def get_air_quality(q: str = "Rome", lang: str = "it") -> str:
    """
    TOOL 6: Ottiene i dati sulla qualità dell'aria.
    Salva CO, O3, NO2, SO2, PM2.5, PM10 e indici EPA/DEFRA nel database.
    
    Parametri:
    - q: nome città (default: "Rome")
    - lang: lingua risposta (default: "it")
    """
    url = f"{WEATHER_BASE}/current.json?key={WEATHER_API_KEY}&q={q}&aqi=yes&lang={lang}"
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(url, timeout=10)
            r.raise_for_status()
            data = r.json()
            save_air_quality_data(data)
            return json.dumps(data.get("current", {}).get("air_quality", {}), indent=4)
        except Exception as e:
            return f"Air Quality API error: {type(e).__name__}"

# ============================
# TOOL MCP - ANALISI DATI SALVATI
# ============================

@mcp.tool()
def get_weather_summary(city: str = "Rome") -> str:
    """
    TOOL 7: Restituisce statistiche aggregate del meteo salvato nel database.
    Include temperatura media/min/max, umidità media, vento medio e range temporale.
    
    Parametri:
    - city: nome città (default: "Rome")
    """
    con = duckdb.connect(database=DB_NAME, read_only=True)
    rows = con.execute("SELECT * FROM current_weather_data WHERE city = ?", (city,)).fetchall()
    con.close()
    
    if not rows:
        return json.dumps({"city": city, "error": f"Nessun dato meteo trovato per {city}"})
    
    temperatures = [r[4] for r in rows if r[4] is not None]
    humidity = [r[9] for r in rows if r[9] is not None]
    wind = [r[8] for r in rows if r[8] is not None]
    
    summary = {
        "city": city,
        "records_found": len(rows),
        "temperature": {
            "avg_c": round(sum(temperatures)/len(temperatures), 2) if temperatures else None,
            "min_c": min(temperatures) if temperatures else None,
            "max_c": max(temperatures) if temperatures else None
        },
        "humidity": {"avg_percent": round(sum(humidity)/len(humidity), 2) if humidity else None},
        "wind": {"avg_kph": round(sum(wind)/len(wind), 2) if wind else None},
        "data_range": {"first_record": rows[0][10], "last_record": rows[-1][10]},
        "generated_at": datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    }
    return json.dumps(summary, indent=4)


@mcp.tool()
def get_air_quality_summary(city: str = "Rome") -> str:
    """
    TOOL 8: Restituisce statistiche storiche della qualità dell'aria.
    Include medie di tutti gli inquinanti (CO, O3, NO2, SO2, PM2.5, PM10) e indici.
    
    Parametri:
    - city: nome città (default: "Rome")
    """
    con = duckdb.connect(database=DB_NAME, read_only=True)
    rows = con.execute("SELECT * FROM air_quality_data WHERE city = ?", (city,)).fetchall()
    con.close()
    
    if not rows:
        return json.dumps({"city": city, "error": f"Nessun dato AQI trovato per {city}"})
    
    summary = {
        "city": city,
        "records_found": len(rows),
        "average": {
            "co": round(sum(r[1] for r in rows if r[1] is not None)/len(rows), 2) if rows else None,
            "o3": round(sum(r[2] for r in rows if r[2] is not None)/len(rows), 2) if rows else None,
            "no2": round(sum(r[3] for r in rows if r[3] is not None)/len(rows), 2) if rows else None,
            "so2": round(sum(r[4] for r in rows if r[4] is not None)/len(rows), 2) if rows else None,
            "pm2_5": round(sum(r[5] for r in rows if r[5] is not None)/len(rows), 2) if rows else None,
            "pm10": round(sum(r[6] for r in rows if r[6] is not None)/len(rows), 2) if rows else None,
            "us_epa_index": round(sum(r[7] for r in rows if r[7] is not None)/len(rows), 2) if rows else None,
            "gb_defra_index": round(sum(r[8] for r in rows if r[8] is not None)/len(rows), 2) if rows else None,
        },
        "generated_at": datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    }
    return json.dumps(summary, indent=4)

# ============================
# TOOL MCP - VISUALIZZAZIONI GRAFICHE
# ============================

@mcp.tool()
def plot_temperature_trend(city: str = "Rome") -> Image:
    """
    TOOL 9: Trend Temperatura
    Genera un grafico moderno e leggibile della temperatura massima,
    minima e media utilizzando i dati di previsione salvati.
    """
 # Connessione al database DuckDB in sola lettura
    con = duckdb.connect(database=DB_NAME, read_only=True)
    
    # Query: estrae temperature massima, minima e media per città
    # DISTINCT evita duplicati, ORDER BY ordina cronologicamente
    rows = con.execute("""
        SELECT DISTINCT forecast_date, max_temp_c, min_temp_c, avg_temp_c
        FROM forecast_data 
        WHERE city = ? 
        ORDER BY forecast_date
    """, (city,)).fetchall()
    con.close()

    # Se non ci sono dati, restituisci messaggio di errore
    if not rows:
        return f"Nessun dato trovato per {city}"

    # ---- FILTRAGGIO RECORD INCOMPLETI ----
    # Itera sui record e accetta solo quelli senza valori None
    dates = []
    max_temps = []
    min_temps = []
    avg_temps = []

    for r in rows:
        # Controlla che tutti e 4 i valori siano presenti (non None)
        if None not in (r[0], r[1], r[2], r[3]):
            # Converte il timestamp in oggetto datetime di pandas
            date_obj = pd.to_datetime(r[0])  
            dates.append(date_obj)
            max_temps.append(r[1])
            min_temps.append(r[2])
            avg_temps.append(r[3])

    # Se dopo il filtraggio non rimane nulla, errore
    if not dates:
        return f"Nessun dato completo trovato per {city}"

    # ---- CREAZIONE DATAFRAME ----
    # Organizza i dati in una tabella pandas per manipolazioni più facili
    df = pd.DataFrame({
        'date': dates,
        'max_temp': max_temps,
        'min_temp': min_temps,
        'avg_temp': avg_temps
    })
    
    # ---- AGGREGAZIONE PER DATA ----
    # In caso ci fossero più record per la stessa data, raggruppa:
    df['date_only'] = df['date'].dt.date  # Estrae solo la data (senza orario)
    df_grouped = df.groupby('date_only').agg({
        'max_temp': 'max',      # Prende il massimo tra più valori
        'min_temp': 'min',      # Prende il minimo tra più valori
        'avg_temp': 'mean'      # Calcola la media tra più valori
    }).reset_index()
    
    # Converte la colonna 'date_only' back a datetime per il plotting
    df_grouped['date_only'] = pd.to_datetime(df_grouped['date_only'])

    # ---- CREAZIONE GRAFICO ----
    fig, ax = plt.subplots(figsize=(14, 6), dpi=140)

    # ---- TRE LINEE CON MARKER DIVERSI ----
    # Linea rossa per la massima (marker cerchio)
    ax.plot(df_grouped['date_only'], df_grouped['max_temp'], 
            marker="o", linewidth=2.6, label="Massima", color="#e63946", markersize=8)
    # Linea blu per la media (marker quadrato)
    ax.plot(df_grouped['date_only'], df_grouped['avg_temp'], 
            marker="s", linewidth=2.6, label="Media", color="#457b9d", markersize=8)
    # Linea blu scuro per la minima (marker triangolo)
    ax.plot(df_grouped['date_only'], df_grouped['min_temp'], 
            marker="^", linewidth=2.6, label="Minima", color="#1d3557", markersize=8)

    # ---- AREE COLORATE (SHADING) ----
    # Area rossa tra massima e media (alpha=0.18 la rende leggera)
    ax.fill_between(df_grouped['date_only'], df_grouped['max_temp'], 
                     df_grouped['avg_temp'], alpha=0.18, color="#e63946")
    # Area blu scura tra media e minima
    ax.fill_between(df_grouped['date_only'], df_grouped['avg_temp'], 
                     df_grouped['min_temp'], alpha=0.15, color="#1d3557")

    # ---- LABELS E TITOLO ----
    # Titolo dinamico che mostra il numero di giorni
    num_days = len(df_grouped)
    # Plurale: "giorno" se 1, "giorni" se più di 1
    ax.set_title(f"Trend Temperatura — {city} ({num_days} {'giorno' if num_days == 1 else 'giorni'})", 
                 fontsize=17, weight="bold")
    ax.set_xlabel("Data", fontsize=12, weight="bold")
    ax.set_ylabel("Temperatura (°C)", fontsize=12, weight="bold")

    # ---- STILE GRAFICO ----
    # Griglia leggera con linee tratteggiate
    ax.grid(alpha=0.28, linestyle="--")
    # Legenda posizionata automaticamente nel miglior posto disponibile
    ax.legend(fontsize=11, loc="best")
    # Sfondo del grafico grigio chiaro
    ax.set_facecolor("#f7f7f7")
    # Sfondo della figura bianco
    fig.patch.set_facecolor("white")

    # ---- FORMATTAZIONE ASSE X ----
    # Mostra le date nel formato "gg mese" (es. "12 dic")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    
    # Ruota le etichette di 45° per evitare sovrapposizioni
    fig.autofmt_xdate(rotation=45, ha="right")

    # ---- SALVATAGGIO ----
    output_path = os.path.join(PLOTS_DIR, f"{city}_temperature_trend.png")
    fig.savefig(output_path, bbox_inches="tight")  # bbox_inches="tight" elimina spazi bianchi
    plt.close(fig)  # Libera memoria

    return Image(path=output_path)


@mcp.tool()
def plot_air_quality_comparison(city: str = "Rome") -> Image:
    """
    TOOL 10: plot_air_quality_comparison
    Genera un grafico a istogrammi che confronta direttamente i principali inquinanti
    atmosferici (PM2.5, PM10, O₃, NO₂) per la città indicata.
    
    Il tool:
    • Estrae la serie temporale degli inquinanti dal database DuckDB
    • Crea istogrammi affiancati per ogni campione temporale
    • Ogni inquinante ha un colore distintivo
    • Applica uno stile professionale
    • Salva il grafico come immagine PNG
    • Restituisce l'immagine tramite l'oggetto Image (FastMCP)
    
    Ideale per analisi ambientale, monitoraggi AQI e dashboard.
    """
   # Connessione al database DuckDB in sola lettura
    con = duckdb.connect(database=DB_NAME, read_only=True)
    
    # Query: estrae timestamp e concentrazioni dei 4 inquinanti
    # Filtra per città e ordina cronologicamente
    rows = con.execute("""
        SELECT api_timestamp, pm2_5, pm10, o3, no2 
        FROM air_quality_data 
        WHERE city = ? 
        ORDER BY api_timestamp
    """, (city,)).fetchall()
    con.close()

    # Se non ci sono dati, restituisci messaggio di errore
    if not rows:
        return f"Nessun dato AQI trovato per {city}"

    # Estrai i dati dalle righe
    # [:10] formatta il timestamp come data (es. "2025-12-12" da "2025-12-12 14:30:00")
    timestamps = [str(r[0])[:10] for r in rows]
    pm25 = [r[1] for r in rows]
    pm10 = [r[2] for r in rows]
    o3 = [r[3] for r in rows]
    no2 = [r[4] for r in rows]

    # ---- CREAZIONE DEL GRAFICO ----
    fig, ax = plt.subplots(figsize=(14, 7), dpi=140)

    # Crea una lista di posizioni sull'asse X (0, 1, 2, 3, ...)
    x = range(len(timestamps))
    width = 0.2  # Larghezza di ogni singola barra

    # Tavolozza di colori per i 4 inquinanti
    colors = ["#FF6B6B", "#FFA500", "#45B7D1", "#96CEB4"]  # Rosso, Arancio, Blu, Verde
    
    # ---- ISTOGRAMMI AFFIANCATI ----
    # Ogni inquinante è spostato orizzontalmente per non sovrapporsi:
    # PM2.5 a: i - 1.5*width
    # PM10  a: i - 0.5*width
    # O₃    a: i + 0.5*width
    # NO₂   a: i + 1.5*width
    
    bars1 = ax.bar([i - 1.5*width for i in x], pm25, width, 
                   label="PM2.5", color=colors[0], alpha=0.85, edgecolor="black", linewidth=1)
    bars2 = ax.bar([i - 0.5*width for i in x], pm10, width, 
                   label="PM10", color=colors[1], alpha=0.85, edgecolor="black", linewidth=1)
    bars3 = ax.bar([i + 0.5*width for i in x], o3, width, 
                   label="O₃", color=colors[2], alpha=0.85, edgecolor="black", linewidth=1)
    bars4 = ax.bar([i + 1.5*width for i in x], no2, width, 
                   label="NO₂", color=colors[3], alpha=0.85, edgecolor="black", linewidth=1)

    # ---- AGGIUNGE VALORI SOPRA LE BARRE ----
    # Itera su tutti e 4 i gruppi di barre
    for bars in [bars1, bars2, bars3, bars4]:
        for bar in bars:
            height = bar.get_height()  # Ottieni l'altezza della barra
            # Se il valore è valido e positivo, stampa il numero sopra
            if height is not None and height > 0:
                ax.text(
                    bar.get_x() + bar.get_width()/2.,  # Centra orizzontalmente
                    height,                             # Posiziona sopra la barra
                    f'{height:.1f}',                    # Formatta con 1 decimale
                    ha='center', va='bottom',           # Centra e posiziona sotto il testo
                    fontsize=8, weight="bold"
                )

    # ---- STYLING GRAFICO ----
    ax.set_title(f"Qualità dell'Aria - {city}", weight="bold", fontsize=16)
    ax.set_xlabel("Data", weight="bold", fontsize=12)
    ax.set_ylabel("Concentrazione (µg/m³)", weight="bold", fontsize=12)
    
    # Imposta le etichette dell'asse X alle date
    ax.set_xticks(x)
    ax.set_xticklabels(timestamps, ha="right")
    
    # Legenda nell'angolo in alto a sinistra con sfondo semitrasparente
    ax.legend(loc="upper left", fontsize=11, framealpha=0.95)
    
    # Griglia orizzontale con linee tratteggiate (alpha=0.3 la rende leggera)
    ax.grid(axis="y", alpha=0.3, linestyle="--")
    
    # Colore di sfondo del grafico (grigio chiaro)
    ax.set_facecolor('#f8f9fa')

    # Colore di sfondo della figura (bianco)
    fig.patch.set_facecolor('white')
    plt.tight_layout()  # Adatta automaticamente i margini

    # Salva il grafico come PNG
    output_path = os.path.join(PLOTS_DIR, f"{city}_air_quality.png")
    fig.savefig(output_path, bbox_inches="tight", facecolor='white')
    plt.close(fig)  # Libera la memoria

    # Rielabora con PIL (probabilmente per ottimizzazione)
    PILImage.open(output_path).save(output_path)

    return Image(path=output_path)

# ============================
# TOOL MCP - UTILITY
# ============================

@mcp.tool()
def clear_weather_database() -> str:
    """
    TOOL 11: Svuota tutte le tabelle del database mantenendo le strutture.
    Esegue TRUNCATE su tutte le tabelle (current_weather, forecast, pollen, air_quality).
    """
    con = duckdb.connect(database=DB_NAME)
    
    tables = ["current_weather_data", "forecast_data", "pollen_data", "air_quality_data"]
    for table in tables:
        con.execute(f"TRUNCATE TABLE {table}")
        
    con.close()
    return f"Tutte le tabelle del database {DB_NAME} sono state svuotate."

# ============================
# AVVIO SERVER MCP
# ============================
if __name__ == "__main__":
    mcp.run(transport="stdio")