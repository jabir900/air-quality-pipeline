# Nigeria Air Quality Pipeline

This project collects air quality and weather data from the Open-Meteo API, cleans it, checks it for quality issues, and loads it into PostgreSQL. The results are shown on a Streamlit dashboard. Apache Airflow handles running the whole pipeline on a schedule.

I chose air quality because Open-Meteo offers a free API with reliable, hourly data for Nigerian cities. Other data I considered (like fuel prices or exchange rates) didn't have an equally accessible source here.

## Architecture

The pipeline works in five steps:

1. **Extract** — a script pulls the latest hourly readings for seven Nigerian cities from the Open-Meteo API and saves the raw response as-is.
2. **Transform** — the raw data gets cleaned up: timestamps are converted properly, duplicate readings are removed, and future (forecast) hours are dropped so only real, recorded data stays.
3. **Quality checks** — before anything touches the database, the data is checked for problems: missing cities, impossible pollutant values, too much missing data, or data that's gone stale. If any check fails, the pipeline halts here and the bad data never reaches the database.
4. **Load** — clean, checked data is written into PostgreSQL. Loading is safe to run more than once, running it again just updates existing records instead of duplicating them.
5. **Dashboard** — a Streamlit app reads from the database and shows the data as charts and tables.

Apache Airflow ties all of this together, running the extract → transform → quality check → load sequence as a single pipeline.

```mermaid
flowchart LR
    A[Open-Meteo API] --> B[Extract]
    B --> C[Transform]
    C --> D[Quality Checks]
    D --> E[Load]
    E --> F[(PostgreSQL)]
    F --> G[Dashboard]

    H[Airflow] -.orchestrates.-> B
    H -.orchestrates.-> C
    H -.orchestrates.-> D
    H -.orchestrates.-> E
```
## Setup

Clone the repo and set up a virtual environment:

```bash
git clone <your-repo-url>
cd air-quality-pipeline
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a PostgreSQL database called `airquality`, then run the schema file against it to create the tables:

```bash
psql -h localhost -U <your_user> -d airquality -f load/schema.sql
```

Create a `.env` file in the project root with your database details:

```
DB_HOST=localhost
DB_NAME=airquality
DB_USER=<your_user>
DB_PASSWORD=<your_password>
```

## Running the pipeline

**Manually, one step at a time:**

```bash
python3 extract/fetch_all.py
python3 transform/transform_all.py
python3 quality/check_clean.py
python3 load/load_postgres.py
```

Each step depends on the one before it, so run them in this order.

**Via Airflow:**

Link `dags/air_quality_dag.py` into your Airflow DAGs folder, start Airflow, then unpause `air_quality_pipeline` in the UI and trigger it. This runs the same four steps in the same order, with retries and logging built in.

**Dashboard:**

```bash
streamlit run dashboard/app.py
```

Opens at `http://localhost:8501`.

## Key findings

Based on the data collected so far, all seven cities exceeded the WHO 24-hour PM2.5 guideline (15 µg/m³) on most days. Kano had the highest average PM2.5 at around 85 µg/m³, while Lagos had the lowest at around 22 µg/m³, still above the guideline. This fits with the harmattan season, which brings dust from the Sahara and tends to worsen air quality across Nigeria from around November through to February or March.

What surprised me most was realizing that, across all seven cities over one month, only one city (Lagos) had even a single day below the guideline. The other six cities were above the WHO guideline on every single day of the month.

![Dashboard screenshot](dashboard/screenshot.png)

## Limitations

- The air quality data from Open-Meteo is model-based, not from physical ground sensors, so the numbers are estimates rather than direct measurements.
- I run the pipeline manually rather than leaving it on a continuous schedule, to save bandwidth and avoid keeping my machine running constantly.
- The data currently covers about a month, so there isn't enough history yet to properly compare different seasons (for example, dry season versus rainy season).
