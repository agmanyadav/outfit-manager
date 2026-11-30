# Outfit Manager

A Django web application for managing a personal wardrobe, creating outfits, and
getting outfit recommendations.

## Requirements

- Python 3
- pip

## Setup

Run these commands from the project directory in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set a unique `SECRET_KEY` in `.env` before using the app beyond local
development. Configure `OPENAI_API_KEY` and `WEATHER_API_KEY` there if you want
to enable the optional AI and weather features.

Initialize the local database and start the development server:

```powershell
py manage.py migrate
py manage.py runserver
```

Open <http://127.0.0.1:8000/> in your browser. To add the initial wardrobe
categories, run `py manage.py seed_data`.

## Deploy to Render

The included `render.yaml` configures a Django web service, a managed
PostgreSQL database, and a persistent disk for uploaded wardrobe images. In
Render, create a Blueprint from this repository and apply the configuration.
Render generates the production secret key; optional AI and weather API keys
can be added to the service environment later.

The database, web service, and persistent disk use paid Render resources.
Review the current plan and storage charges in Render before applying the
Blueprint. Uploaded images and the database are not included in this repository.

## Local data

The SQLite database, uploaded clothing images, and `.env` file are intentionally
excluded from version control. They stay on your machine and are not included
when this project is published.
