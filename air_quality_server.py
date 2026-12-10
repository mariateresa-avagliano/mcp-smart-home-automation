# ======================================
#   AIR QUALITY MCP SERVER
# ======================================

"""
TOOL MCP DISPONIBILI:
----------------------
DATA PIPELINE - FASI:
1. extract_weather_aqi_to_csv(city)            -> EXTRACTION: Estrae dati da DuckDB e salva nel CSV
2. pipeline_cleaning(columns,strategy)         -> CLEANING: Conta e rimuove valori mancanti (NaN)
3. pipeline_wrangling_pivot_table()            -> WRANGLING: Rimodella dati usando pivot table
4. pipeline_aggregation_groupby_mean(city)     -> AGGREGATION: Calcola media oraria AQI per città 

ANALISI E UTILITY:
5. get_available_cities()                      -> Restituisce elenco città con dati disponibili
6. get_summary_statistics()                    -> Restituisce statistiche descrittive globali
7. get_latest_pollutants(city)                 -> Restituisce ultimo record disponibile per una città 
8. get_pollution_rank(pollutant)               -> Classifica città per inquinante (pm25, pm10, o3, aqi)
9. clear_realtime_csv()                        -> Svuota completamente il CSV
10. remove_city_records(city)                  -> Rimuove tutti i record di una città specifica
"""

# ============================
# IMPORT LIBRERIE
# ============================
from fastmcp import FastMCP
import pandas as pd
import numpy as np
import duckdb
import os
import json 
from datetime import datetime

# ============================
# INIZIALIZZAZIONE SERVER MCP
# ============================
mcp = FastMCP("air_quality_server")

# ============================
# CONFIGURAZIONE FILE E DATABASE
# ============================
BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
REALTIME_CSV = os.path.join(BASE_DIR, "air_quality.csv")
DB_NAME = os.path.join(BASE_DIR, "weather_data.duckdb")

os.makedirs(BASE_DIR, exist_ok=True)

# Crea CSV vuoto se non esiste
if not os.path.exists(REALTIME_CSV):
    columns = [
        "city", "timestamp", "aqi", "pm25", "pm10", "o3",
        "temperature", "humidity", "pressure", "wind",
        "lat", "lon", "no2", "so2", "co"
    ]
    pd.DataFrame(columns=columns).to_csv(REALTIME_CSV, index=False)

# ============================
# UTILITY FUNCTIONS
# ============================
def now_timestamp():
    """Restituisce timestamp attuale in formato stringa."""
    return datetime.now().strftime('%Y-%m-%d %H:%M')

def save_realtime_record(record: dict):
    """Salva un singolo record nel CSV."""
    df = pd.DataFrame([record])
    if not os.path.exists(REALTIME_CSV):
        df.to_csv(REALTIME_CSV, index=False)
    else:
        df.to_csv(REALTIME_CSV, mode="a", header=False, index=False)

def load_realtime_df() -> pd.DataFrame:
    """
    Carica il CSV e converte colonne numeriche.
    """
    if not os.path.exists(REALTIME_CSV):
        return pd.DataFrame()
    df = pd.read_csv(REALTIME_CSV)
    numeric_cols = ["aqi", "pm25", "pm10", "o3", "temperature", "humidity", "pressure", "wind", "no2", "so2", "co"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    return df

# ============================
# TOOL MCP - DATA PIPELINE
# ============================

@mcp.tool()
def extract_weather_aqi_to_csv(city: str) -> dict:
    """
    TOOL 1 - EXTRACTION: Estrae dati meteo e AQI da DuckDB e salva nel CSV.
    
    Estrae da due tabelle:
    - current_weather_data: temperatura, umidità, vento, coordinate
    - air_quality_data: AQI e inquinanti (CO, O3, NO2, SO2, PM2.5, PM10)
    
    Parametri:
    - city: nome città da cui estrarre i dati
    
    Ritorna: dizionario con i dati estratti o messaggio errore
    """
    try:
        conn = duckdb.connect(database=DB_NAME, read_only=True)

        # Estrazione dati meteo
        weather_row = conn.execute("""
            SELECT city, temperature_c, humidity, wind_kph, latitude, longitude, last_updated
            FROM current_weather_data
            WHERE LOWER(city) = LOWER(?)
            ORDER BY api_timestamp DESC
            LIMIT 1
        """, (city,)).fetchone()

        if not weather_row:
            conn.close()
            return {"status": "error", "message": f"Nessun dato meteo trovato per {city}"}

        # Estrazione dati AQI
        aqi_row = conn.execute("""
            SELECT co, o3, no2, so2, pm2_5, pm10, us_epa_index, gb_defra_index
            FROM air_quality_data
            WHERE LOWER(city) = LOWER(?)
            ORDER BY api_timestamp DESC
            LIMIT 1
        """, (city,)).fetchone()
        conn.close()

        record = {
            "city": weather_row[0],
            "timestamp": now_timestamp(),
            "temperature": weather_row[1],
            "humidity": weather_row[2],
            "wind": weather_row[3],
            "lat": weather_row[4],
            "lon": weather_row[5],
            "aqi": aqi_row[6] if aqi_row else None,
            "pm25": aqi_row[4] if aqi_row else None,
            "pm10": aqi_row[5] if aqi_row else None,
            "o3": aqi_row[1] if aqi_row else None,
            "no2": aqi_row[2] if aqi_row else None,
            "so2": aqi_row[3] if aqi_row else None,
            "co": aqi_row[0] if aqi_row else None
        }

        save_realtime_record(record)
        return record

    except Exception as e:
        return {"status": "error", "message": str(e)}

@mcp.tool()
def pipeline_cleaning(columns: list = None, strategy: str = "selective") -> dict:
    """
    TOOL 2 - CLEANING MIGLIORATO: Tre strategie di pulizia intelligente.
    
    Strategie disponibili:
    1. "selective" (DEFAULT): Rimuove NA solo nelle colonne critiche (aqi, pm25, pm10)
    2. "dropna": Rimuove righe con almeno un NA (strategia originale - AGGRESSIVA)
    3. "imputate": Riempie NA con media (per numeriche) e forward fill (per categoriche)
    
    Parametri:
    - columns: lista colonne da controllare (opzionale)
    - strategy: "selective", "dropna", "imputate", "threshold"
    
    Ritorna: dict con statistiche pulizia e dataframe ripulito
    """
    df = load_realtime_df()
    if df.empty:
        return {"status": "error", "message": "Dataset vuoto. Nessun controllo pulizia eseguito."}
    
    df_original = df.copy()
    missing_before = df.isna().sum()
    
    # STRATEGIE DI PULIZIA
    if strategy == "selective":
        # Rimuove NA solo nelle colonne critiche
        critical_cols = columns if columns else ["aqi", "pm25", "pm10"]
        critical_cols = [col for col in critical_cols if col in df.columns]
        if critical_cols:
            df_cleaned = df.dropna(subset=critical_cols)
        else:
            df_cleaned = df
            
    elif strategy == "dropna":
        # Strategia originale - rimuove righe con almeno un NA
        df_cleaned = df.dropna()
        
    elif strategy == "imputate":
        # Imputazione: media per numeriche, forward fill per categoriche
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            if col in df.columns:
                df[col].fillna(df[col].mean(), inplace=True)
        # Forward fill per colonne categoriche
        df.fillna(method='ffill', inplace=True)
        df.fillna(method='bfill', inplace=True)
        df_cleaned = df
    
    missing_after = df_cleaned.isna().sum()
    removed_rows = len(df) - len(df_cleaned)
    
    result = {
        "phase": "Cleaning",
        "strategy_used": strategy,
        "total_records_before": len(df),
        "total_records_after": len(df_cleaned),
        "rows_removed": removed_rows,
        "removal_percentage": f"{(removed_rows / len(df) * 100):.2f}%" if len(df) > 0 else "0%",
        "missing_values_before": missing_before[missing_before > 0].to_dict(),
        "missing_values_after": missing_after[missing_after > 0].to_dict(),
        "data_retention": f"{(len(df_cleaned) / len(df) * 100):.2f}%" if len(df) > 0 else "0%"
    }
    
    return result


@mcp.tool()
def pipeline_wrangling_pivot_table() -> dict:
    """
    TOOL 3 - WRANGLING: Rimodella i dati usando pivot table.
    
    Crea una pivot table con:
    - Righe: città
    - Valori: AQI, PM2.5, Temperatura (ultima osservazione per città)
    - Aggregazione: media
    
    Ritorna: dizionario con pivot table risultante
    """
    df = load_realtime_df()
    if df.empty:
        return {
            "phase": "Wrangling",
            "status": "error",
            "message": "Dataset vuoto. Nessun wrangling eseguito.",
            "pivot_table": []
        }
    
    df['datetime'] = pd.to_datetime(df['timestamp'])
    latest_data = df.loc[df.groupby('city')['datetime'].idxmax()]
    
    pivot_table = latest_data.pivot_table(
        index='city', 
        values=['aqi', 'pm25', 'temperature'],
        aggfunc=np.mean, 
        fill_value='N/A'
    ).reset_index()
    
    result = {
        "phase": "Wrangling",
        "description": "Pivot (city vs AQI/PM2.5/Temp) dati recenti",
        "total_cities": len(pivot_table),
        "pivot_table": pivot_table.to_dict(orient='records')
    }
    return result

@mcp.tool()
def pipeline_aggregation_groupby_mean(city: str) -> dict:
    """
    TOOL 4 - AGGREGATION: Calcola media oraria AQI per città.
    
    Raggruppa i dati per ora e calcola la media dell'AQI per ogni gruppo.
    Utile per analizzare variazioni orarie della qualità dell'aria.
    
    Parametri:
    - city: nome città da analizzare
    
    Ritorna: dizionario con medie orarie AQI
    """
    df = load_realtime_df()
    if df.empty:
        return {
            "phase": "Aggregation",
            "city": city,
            "status": "error",
            "message": "Dataset vuoto. Nessuna aggregazione eseguita.",
            "hourly_mean_aqi": []
        }
    
    filtered_df = df[df["city"].str.lower() == city.lower()].copy()
    if filtered_df.empty:
        return {
            "phase": "Aggregation",
            "city": city,
            "status": "error",
            "message": f"Nessun dato trovato per {city}.",
            "hourly_mean_aqi": []
        }
    
    filtered_df['timestamp'] = pd.to_datetime(filtered_df['timestamp'])
    filtered_df['hour_group'] = filtered_df['timestamp'].dt.to_period('H')
    
    hourly_mean_aqi = filtered_df.groupby('hour_group')['aqi'].mean().reset_index()
    hourly_mean_aqi['hour_group'] = hourly_mean_aqi['hour_group'].astype(str)
    
    result = {
        "phase": "Aggregation",
        "city": city,
        "status": "success",
        "total_hours": len(hourly_mean_aqi),
        "hourly_mean_aqi": hourly_mean_aqi.to_dict(orient='records')
    }
    return result

# ============================
# TOOL MCP - ANALISI E UTILITY
# ============================

@mcp.tool()
def get_available_cities() -> str:
    """
    TOOL 5: Restituisce l'elenco delle città con dati disponibili nel CSV.
    
    Ritorna: JSON array con nomi città (ordinati alfabeticamente)
    """
    df = load_realtime_df()
    if df.empty:
        return "Nessun dato disponibile."
    return pd.Series(sorted(df["city"].dropna().unique())).to_json(orient="values")

@mcp.tool()
def get_summary_statistics() -> dict:
    """
    TOOL 6: Restituisce statistiche descrittive globali dei valori numerici.
    
    Include per ogni colonna numerica:
    - count, mean, std, min, 25%, 50%, 75%, max
    
    Ritorna: dizionario con statistiche descrittive (pandas describe)
    """
    df = load_realtime_df()
    if df.empty:
        return {"message": "Dataset vuoto."}
    numeric_cols = df.select_dtypes(include=np.number).columns
    return df[numeric_cols].describe().to_dict()

@mcp.tool()
def get_latest_pollutants(city: str) -> dict:
    """
    TOOL 7: Restituisce l'ultimo record disponibile per una città.
    
    Include tutti i dati più recenti:
    - Inquinanti (AQI, PM2.5, PM10, O3, NO2, SO2, CO)
    - Meteo (temperatura, umidità, vento)
    - Coordinate geografiche
    
    Parametri:
    - city: nome città
    
    Ritorna: dizionario con ultimo record o messaggio errore
    """
    df = load_realtime_df()
    filtered = df[df["city"].str.lower() == city.lower()]
    if filtered.empty:
        return {"city": city, "message": "Nessun dato trovato."}
    
    filtered['datetime'] = pd.to_datetime(filtered['timestamp'], errors='coerce')
    latest = filtered.sort_values(by="datetime", ascending=False).iloc[0].drop('datetime', errors='ignore')
    return latest.to_dict()

@mcp.tool()
def get_pollution_rank(pollutant: str) -> str:
    """
    TOOL 8: Restituisce la classifica delle città per un inquinante specifico.
    
    Calcola la media dell'inquinante per città e ordina in modo decrescente.
    Inquinanti validi: pm25, pm10, o3, aqi
    
    Parametri:
    - pollutant: nome inquinante (pm25/pm10/o3/aqi)
    
    Ritorna: JSON con ranking città (dalla più inquinata alla meno inquinata)
    """
    df = load_realtime_df()
    valid_cols = ["pm25", "pm10", "o3", "aqi"]
    if pollutant not in valid_cols:
        return f"Inquinante non valido. Scegli tra: {', '.join(valid_cols)}"
    
    ranking = df.groupby("city")[pollutant].mean().sort_values(ascending=False)
    return ranking.to_json()

@mcp.tool()
def clear_realtime_csv() -> str:
    """
    TOOL 9: Svuota completamente il CSV mantenendo la struttura.
    
    Ricrea un CSV vuoto con le colonne originali.
    Tutti i dati esistenti vengono eliminati.
    
    Ritorna: messaggio di conferma
    """
    columns = [
        "city", "timestamp", "aqi", "pm25", "pm10", "o3",
        "temperature", "humidity", "pressure", "wind",
        "lat", "lon", "no2", "so2", "co"
    ]
    pd.DataFrame(columns=columns).to_csv(REALTIME_CSV, index=False)
    return f"CSV {REALTIME_CSV} svuotato correttamente."

@mcp.tool()
def remove_city_records(city: str) -> dict:
    """
    TOOL 10: Rimuove tutti i record associati a una città specifica dal CSV.
    
    Parametri:
    - city: il nome della città i cui record devono essere eliminati.
    
    Ritorna: un dizionario con l'esito dell'operazione e il numero di righe rimosse.
    """
    df = load_realtime_df()
    if df.empty:
        return {"status": "error", "message": "Dataset vuoto. Nulla da eliminare."}
    
    # Conta i record prima della rimozione
    initial_count = len(df)
    
    # Filtra il dataframe mantenendo solo le città NON corrispondenti a quella inserita
    # Viene usato .str.lower() per rendere la ricerca case-insensitive
    df_filtered = df[df["city"].str.lower() != city.lower()]
    
    final_count = len(df_filtered)
    removed_count = initial_count - final_count
    
    if removed_count == 0:
        return {
            "status": "info", 
            "message": f"Nessun record trovato per la città '{city}'.",
            "removed_rows": 0
        }
    
    # Sovrascrive il file CSV con i dati filtrati
    df_filtered.to_csv(REALTIME_CSV, index=False)
    
    return {
        "status": "success",
        "message": f"Record per la città '{city}' rimossi con successo.",
        "removed_rows": removed_count,
        "remaining_rows": final_count
    }

# ============================
# AVVIO SERVER MCP
# ============================
if __name__ == "__main__":
    mcp.run(transport="stdio")