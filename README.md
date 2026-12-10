# MCP Smart Home Automation

**Weather, Air Quality & Smart Home Automation**

![Python](https://img.shields.io/badge/Python-3.11%2B-blue) ![MCP](https://img.shields.io/badge/Protocol-MCP-purple) ![DuckDB](https://img.shields.io/badge/Database-DuckDB-yellow)

University project — Programming for Data Science, 2025–2026.  
**Author:** Mariateresa Avagliano — University of Salerno, MSc Data Science and Innovation Management (LM-DATA).

## Table of contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Repository structure](#repository-structure)
- [Technology stack](#technology-stack)
- [Installation](#installation)
- [Claude Desktop configuration](#claude-desktop-configuration)
- [MCP tool reference](#mcp-tool-reference)
- [Data pipeline and storage](#data-pipeline-and-storage)
- [Automation rules](#automation-rules)
- [Example workflow](#example-workflow)
- [Troubleshooting](#troubleshooting)
- [Documentation](#documentation)
- [Limitations and future work](#limitations-and-future-work)

## Overview

This academic prototype integrates real-time environmental observations, weather forecasts and air quality analytics with simulated smart home automation. Claude Desktop acts as the MCP client, invoking specialized Python tools to acquire, transform and interpret environmental data.

The project explores how an AI assistant can combine heterogeneous data sources with deterministic multi-criteria rules, rather than relying exclusively on natural-language reasoning. Its main objectives are modular integration, reproducible data processing, persistent analytical storage and explainable device-control decisions.

### Key features

- Asynchronous weather and air quality requests through WeatherAPI.
- Persistent analytical storage in DuckDB and city-level snapshots in CSV.
- Missing-value analysis, pivot tables, hourly aggregation and pollution rankings.
- Temperature and pollutant charts generated with Matplotlib.
- Rule-based automation and manual control of simulated devices.
- Integrated reports containing environmental observations, actions and device states.

## Architecture

![MCP system architecture](mcp_architecture.png)

*Original project architecture diagram.*

| Component | Role | Data source / output |
|---|---|---|
| Claude Desktop | MCP client and natural-language interface | Tool calls and responses over stdio |
| Weather MCP Server | API acquisition, persistence, summaries and charts | WeatherAPI → DuckDB / PNG |
| Air Quality MCP Server | Extraction and analytical processing | DuckDB → CSV |
| Smart Home Controller | Rules engine and device simulation | DuckDB + CSV → report and in-memory state |

The servers run as separate local processes launched by the MCP client. The air quality server extracts existing observations from DuckDB; it does not independently fetch fresh WeatherAPI observations in the published implementation. The controller reads the stored observations and applies deterministic rules when a report is requested.

## Repository structure

```text
mcp-smart-home-automation/
├── README.md
├── architecture.png
├── requirements.txt
├── .env.example
├── .gitignore
├── claude_desktop_config.example.json
├── weather_server.py
├── air_quality_server.py
├── smart_home_controller_server.py
├── docs/                         # Academic documentation
│   ├── technical_report.pdf
│   └── presentation.pptx
├── .env                          # Local only: create from example
├── .venv/                        # Local Python environment
├── data/                         # Generated locally
│   ├── weather_data.duckdb
│   └── air_quality.csv
└── plots/                        # Generated charts
    ├── <city>_temperature_trend.png
    └── <city>_air_quality.png
```

Paths are relative to the directory containing the Python scripts, not to the current working directory. Keep the three servers together so they share the same data directory. The `.env`, virtual environment, data and plots are excluded from Git by `.gitignore`.

## Technology stack

| Technology | Purpose |
|---|---|
| Python 3.11 (recommended) | Application logic |
| FastMCP | MCP tool registration and stdio transport |
| HTTPX | Asynchronous HTTP requests |
| DuckDB | Embedded analytical database |
| pandas / NumPy | Data manipulation and statistics |
| Matplotlib / Pillow | Chart generation and image handling |
| python-dotenv | Local credential loading |
| WeatherAPI | External environmental data |
| Claude Desktop | MCP client |

## Installation

### 1. Prerequisites

Install Python, Claude Desktop and optionally Git. Obtain a WeatherAPI key from [WeatherAPI](https://www.weatherapi.com/). Forecast and pollen availability depend on the subscription.

### 2. Download the project

Use **Code → Download ZIP** on GitHub and extract the archive, or copy the HTTPS clone URL from the Code menu and run `git clone` followed by that URL. Open a terminal in the extracted repository root.

### 3. Create the environment

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
```

### 4. Configure credentials

Edit `.env` in the repository root:

```dotenv
WEATHER_API_KEY=your_weatherapi_key_here
```

Replace the placeholder locally. Never upload the real key, `.env`, or a configuration containing secrets. Rotate any previously exposed key.

## Claude Desktop configuration

Open Claude Desktop settings and locate the developer/MCP configuration. Typical configuration file locations are:

| Platform | Configuration path |
|---|---|
| Windows | `%APPDATA%\Claude\claude_desktop_config.json` |
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |

Use the client-supported configuration location if it differs. Merge the following entries into the existing configuration rather than overwriting unrelated servers.

```json
{
  "mcpServers": {
    "weather_server": {
      "command": "C:/path/to/project/.venv/Scripts/python.exe",
      "args": [
        "C:/path/to/project/weather_server.py"
      ]
    },
    "air_quality_server": {
      "command": "C:/path/to/project/.venv/Scripts/python.exe",
      "args": [
        "C:/path/to/project/air_quality_server.py"
      ]
    },
    "smart_home_controller_server": {
      "command": "C:/path/to/project/.venv/Scripts/python.exe",
      "args": [
        "C:/path/to/project/smart_home_controller_server.py"
      ]
    }
  }
}

```

Replace every `C:/path/to/project` with the actual absolute project path. On macOS use the absolute path to `.venv/bin/python` instead of `.venv/Scripts/python.exe`. The example configuration is a template, not a ready-to-run machine-specific file. Restart Claude Desktop after saving. No separate HTTP server or port is required. Linux installation commands apply to the Python servers; an MCP-compatible client is required and Claude Desktop availability may differ.

## MCP tool reference

### Weather server

| Tool | Main arguments | Purpose |
|---|---|---|
| `get_current_weather` | `q`, `aqi`, `lang` | Retrieve and store current weather |
| `get_forecast_weather` | `q`, `days`, `aqi`, `alerts`, `lang` | Retrieve and store forecasts |
| `get_pollen_weather` | `q`, `lang` | Retrieve and store pollen data |
| `get_weather_alerts` | `q`, `lang` | Retrieve weather alerts |
| `get_astronomy` | `q`, `dt` | Retrieve astronomical information |
| `get_air_quality` | `q`, `lang` | Retrieve and store pollutant observations |
| `get_weather_summary` | `city` | Summarize stored weather |
| `get_air_quality_summary` | `city` | Summarize stored air quality |
| `plot_temperature_trend` | `city` | Generate temperature chart |
| `plot_air_quality_comparison` | `city` | Generate pollutant chart |
| `clear_weather_database` | — | Delete stored observations |

### Air quality server

| Tool | Main arguments | Purpose |
|---|---|---|
| `extract_weather_aqi_to_csv` | `city` | Combine latest weather and AQI records in CSV |
| `pipeline_cleaning` | `columns`, `strategy` | Report missing-value treatment statistics |
| `pipeline_wrangling_pivot_table` | — | Reshape data for comparative analysis |
| `pipeline_aggregation_groupby_mean` | `city` | Aggregate observations by hour |
| `get_available_cities` | — | List monitored cities |
| `get_summary_statistics` | — | Descriptive statistics |
| `get_latest_pollutants` | `city` | Latest pollutant measurements |
| `get_pollution_rank` | `pollutant` | Rank cities by pollutant |
| `clear_realtime_csv` | — | Reset CSV |
| `remove_city_records` | `city` | Delete records for a city |

### Smart home controller

| Tool | Main arguments | Purpose |
|---|---|---|
| `get_smart_home_report` | `city` | Evaluate rules, change simulated states and return report |
| `get_device_state` | — | Inspect simulated device state |
| `set_manual_thermostat` | `temp_c` | Set thermostat temperature |
| `set_windows` | `open` / `closed` | Control windows |
| `control_purifier` | `low` / `high` / `off` | Control purifier |
| `control_dehumidifier` | `on` / `off` | Control dehumidifier |

Deletion tools are destructive; use them only when intentionally resetting the local dataset.

## Data pipeline and storage

1. **Acquisition:** WeatherAPI observations are collected asynchronously using HTTPX.
2. **Persistence:** Weather and air quality records are stored in DuckDB.
3. **Extraction:** The latest city-level records from the weather and air quality tables are combined and appended to `data/air_quality.csv`.
4. **Cleaning:** `selective` removes rows missing critical fields (default: AQI, PM2.5, PM10); `dropna` removes rows containing missing values; `imputate` uses numeric means and forward/backward filling. Cleaning returns statistics and does not overwrite the CSV.
5. **Wrangling and aggregation:** Independent tools read the CSV for pivot tables and hourly means; they do not automatically consume the cleaned dataframe.
6. **Decision and reporting:** The controller reads stored observations, evaluates rules and reports simulated actions.

### DuckDB schema

| Table | Selected fields |
|---|---|
| `current_weather_data` | city, country, latitude, longitude, temperature_c, feelslike_c, humidity, wind_kph, api_timestamp |
| `forecast_data` | city, forecast_date, max_temp_c, min_temp_c, avg_temp_c, chance_of_rain, api_timestamp |
| `pollen_data` | city, hazel, alder, birch, oak, grass, mugwort, ragweed, api_timestamp |
| `air_quality_data` | city, co, o3, no2, so2, pm2_5, pm10, us_epa_index, gb_defra_index, api_timestamp |

### CSV output

`data/air_quality.csv` contains city, timestamp, temperature, humidity, wind, lat, lon, aqi, pm25, pm10, o3, no2, so2 and co. The AQI field uses the provider's US EPA index. Extraction timestamps are local processing timestamps; they are not necessarily the original observation times.

## Automation rules

The following thresholds describe the implemented academic rules, not validated health or safety recommendations.

| Device | Condition | Action |
|---|---|---|
| Windows | PM2.5 > 35, rain probability ≥ 50%, outdoor temperature < 15°C, or pollen sum > 3 | Close |
| Windows | No closing condition triggered | Open |
| Thermostat | Outdoor temperature < 15°C | Set point 21°C |
| Thermostat | Outdoor temperature > 28°C | Set point 20°C |
| Thermostat | Outdoor temperature 15–28°C | Off |
| Dehumidifier | Humidity > 75% | On |
| Purifier | PM2.5 > 35 | High |
| Purifier | 20 < PM2.5 ≤ 35 | Low |
| Purifier | Nonzero PM2.5 ≤ 20 | Off |

Device states are stored in memory and reset on process restart. No physical devices are connected. Missing values and zero PM2.5 require additional handling; the current implementation can treat absent inputs as no closing condition. Thermostat mode assignment should be reviewed separately from the requested set point.

## Example workflow

Use the following prompt in the configured MCP client:

> Collect current weather, air quality and a three-day forecast for Salerno. Retrieve pollen data if available, extract the latest observations into the CSV, and generate an integrated smart home report explaining the simulated actions.

Expected tool sequence (illustrative, not a recorded execution):

```text
get_current_weather(q="Salerno")
get_air_quality(q="Salerno")
get_forecast_weather(q="Salerno", days=3)
get_pollen_weather(q="Salerno")  # if supported
extract_weather_aqi_to_csv(city="Salerno")
get_smart_home_report(city="Salerno")
```

Additional prompts:

- Compare missing-value cleaning strategies and report data retention.
- Generate the temperature trend and air quality comparison charts for Salerno.
- Rank monitored cities by PM2.5 and summarize the latest pollutant measurements.
- Show the current simulated device states without requesting a new automation report.

## Troubleshooting

| Issue | Suggested check |
|---|---|
| Server not visible | Verify absolute interpreter and script paths, JSON syntax and client restart |
| Import error | Install requirements using the same interpreter configured in the client |
| API authentication error | Check the local `.env` and API subscription without exposing the key |
| No city records | Fetch weather and AQI before extraction; use consistent city names |
| Missing CSV or plots | Run the corresponding extraction or plotting tool first |
| DuckDB lock error | Avoid overlapping writes and retry after the active operation completes |

## Documentation

- [Technical report (PDF)](docs/technical_report.pdf) — architecture, implementation and project evaluation.
- [Project presentation (PowerPoint)](docs/presentation.pptx) — academic presentation and demonstrations.

## Limitations and future work

- Live API integration and dependency compatibility have not been retested for the publication package.
- The requirements specify minimum versions rather than a fully locked environment.
- API plan restrictions, data freshness, missing observations and concurrent database access need further handling.
- Automation is invoked by tools rather than a continuously scheduled background service.
- The prototype is not a validated production or safety-critical home control system.
- Future work could include automated tests, dependency locking, timestamp validation, persistent device states, improved rule handling and integration with physical devices under appropriate safeguards.

## Author

**Mariateresa Avagliano** — University of Salerno, MSc Data Science and Innovation Management (LM-DATA).

Academic project for Programming for Data Science, academic year 2025–2026.
