# MCP Smart Home Automation

**Weather, Air Quality & Smart Home Automation**

![Python](https://img.shields.io/badge/Python-3.11%2B-blue) ![MCP](https://img.shields.io/badge/Protocol-MCP-purple) ![DuckDB](https://img.shields.io/badge/Database-DuckDB-yellow)

University project — Programming for Data Science, 2025–2026.  
**Author:** Mariateresa Avagliano — University of Salerno, MSc Data Science and Innovation Management (LM-DATA).

## Overview

A modular Model Context Protocol (MCP) prototype that connects an AI assistant to environmental data and simulated smart home devices. It combines weather observations, forecasts and air quality data with a rule-based decision engine.

## Architecture

![MCP system architecture](architecture.png)

| Server | Responsibilities |
| --- | --- |
| `weather_server.py` | Asynchronous API requests, weather and air quality storage, summaries and charts |
| `air_quality_server.py` | Extraction from DuckDB, CSV storage, missing-value analysis, pivot tables, hourly aggregation and pollution rankings |
| `smart_home_controller_server.py` | Multi-criteria rules, integrated reports and simulated device controls |

## Technology stack

Python, FastMCP, HTTPX, DuckDB, pandas, NumPy, Matplotlib, Pillow, python-dotenv, WeatherAPI and Claude Desktop.

## Installation

Download or clone this repository and open a terminal in its root directory. Python 3.11 is recommended.

```bash
python -m venv .venv
```

Activate the environment on Windows (PowerShell):

```powershell
.venv\Scripts\Activate.ps1
```

On macOS/Linux:

```bash
source .venv/bin/activate
```

```bash
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and replace the placeholder with your own key from [WeatherAPI](https://www.weatherapi.com/). Never commit the real key.

Copy the entries from `claude_desktop_config.example.json` into your Claude Desktop configuration, preserving any existing servers. Replace the example paths with absolute paths to your Python environment and scripts. On macOS/Linux the interpreter is typically `.venv/bin/python`. Restart Claude Desktop. The servers use stdio and are launched by the MCP client.

## Example workflow

1. Call `get_current_weather` and `get_air_quality` for a city.
2. Call `get_forecast_weather` and, if supported by your API plan, `get_pollen_weather`.
3. Call `extract_weather_aqi_to_csv` for the same city.
4. Explore `pipeline_cleaning`, `pipeline_wrangling_pivot_table` and `pipeline_aggregation_groupby_mean`.
5. Request `get_smart_home_report` for the city.

Example prompt: “Collect current weather and air quality data for Salerno, extract the data into the CSV and generate a smart home report.”

## Automation rules

The prototype uses PM2.5, forecast rain probability, outdoor temperature, humidity and pollen information to determine simulated window, thermostat, purifier and dehumidifier states. The devices are represented in memory; no physical devices are connected.

## Limitations

- API availability, forecast range and pollen data depend on the provider and subscription.
- The cleaning tool reports cleaned-data statistics but does not persist the cleaned dataset.
- Missing or stale observations and simultaneous database access require additional handling before production use.
- The rule engine is an academic prototype, not a validated safety or health control system.
- Dependency versions and live API integration have not been retested for this publication package.
- Original report and slides are not included pending a review of screenshots for credentials and personal paths.

## Documentation

The following documents provide a comprehensive overview
of the project, including its architecture, implementation,
methodology and experimental results.

- [Technical Report (PDF)](docs/technical_report.pdf)
- [Project Presentation (PowerPoint)](docs/presentation.pptx)

## Author

Mariateresa Avagliano — University of Salerno. Academic project, 2025–2026.
