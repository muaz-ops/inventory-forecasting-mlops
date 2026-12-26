# Inventory Forecasting (MLOps project)

An inventory management website that forecasts demand, warns about stockouts and flags slow-moving stock. Built step by step following MLOps.

Plan and database design are in the docs folder:

- docs/01_project_charter.md
- docs/schema.md

## Setup

Needs Python 3.10 or newer (developed and tested with Python 3.15.2).


1. Create and activate a virtual environment

   Windows: `python -m venv venv` then `venv\Scripts\activate`

   Mac or Linux: `python3 -m venv venv` then `source venv/bin/activate`

2. Install the packages: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and change the values if needed
4. Run the tests: `pytest`

## Folders

- data/raw: input files (holiday CSV, synthetic or real data)
- data/processed: cleaned data
- src: project code
- app: the website
- models: saved models
- tests: tests
- docs: charter and schema
