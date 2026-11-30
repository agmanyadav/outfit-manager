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

## Deploy to PythonAnywhere

PythonAnywhere's free Beginner account supports one web app and keeps its
filesystem between restarts, so the SQLite database and uploaded images persist
on the account. Its free plan restricts outbound internet access, so optional
AI and weather integrations may need a paid plan or may be unavailable.

1. Create a Beginner account at <https://www.pythonanywhere.com/> and open a
   Bash console.
2. Clone the public repository and install its dependencies:

   ```bash
   git clone https://github.com/agmanyadav/outfit-manager.git
   cd ~/outfit-manager
   mkvirtualenv --python=/usr/bin/python3.13 outfit-manager
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py seed_data
   python manage.py collectstatic --no-input
   ```

   If PythonAnywhere does not provide Python 3.13 for your account, select the
   newest available Python version and use that same version in both commands.

3. In the **Web** tab, create a **Manual configuration** web app using Python
   3.13. Set both the source code and working directory to
   `/home/<username>/outfit-manager`, and set the virtualenv to
   `/home/<username>/.virtualenvs/outfit-manager`.
4. In the web app's WSGI configuration file, replace its contents with the
   following, substituting your PythonAnywhere username and a newly generated
   secret key. Generate a key with
   `python -c "import secrets; print(secrets.token_urlsafe(64))"` in the Bash
   console. Keep the real secret key out of GitHub.

   ```python
   import os
   import sys

   path = '/home/<username>/outfit-manager'
   if path not in sys.path:
       sys.path.insert(0, path)

   os.environ['DJANGO_SETTINGS_MODULE'] = 'outfit.settings'
   os.environ['SECRET_KEY'] = '<generate-a-unique-secret-key>'
   os.environ['DEBUG'] = 'False'
   os.environ['ALLOWED_HOSTS'] = '<username>.pythonanywhere.com'

   from django.core.wsgi import get_wsgi_application
   application = get_wsgi_application()
   ```

5. Add static file mappings in the Web tab:
   - URL `/static/` to `/home/<username>/outfit-manager/staticfiles`
   - URL `/media/` to `/home/<username>/outfit-manager/media`
6. Save the WSGI file and click **Reload** in the Web tab.

## Local data

The SQLite database, uploaded clothing images, and `.env` file are intentionally
excluded from version control. They stay on your machine and are not included
when this project is published.
