# HelpCircle

HelpCircle is a Pune-focused volunteer and opportunity management platform. It connects volunteers with organizations/providers that publish opportunities and manage applications.

## Features

- User registration and login
- Volunteer, provider, and admin roles
- Opportunity creation and browsing
- Volunteer applications
- Provider application management
- Admin opportunity approval workflow
- User profile updates
- Document uploads

> This README describes the features present in the current project code. Update it as you add or change functionality.

## Technology

- Python
- Flask
- SQLite
- HTML, CSS, Bootstrap, and JavaScript
- Gunicorn for production serving
- Render for deployment

## Project structure

```text
HelpCircle/
├── app.py
├── database.py
├── requirements.txt
├── .gitignore
├── instance/              # Local SQLite database (not committed)
├── templates/
└── static/
    └── uploads/           # Local uploads (not committed)
```

Your actual project may contain additional files and folders.

## Run locally on Windows

### 1. Open the project folder

Open PowerShell in the folder containing `app.py`.

### 2. Create and activate a virtual environment

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, you can run the environment's Python directly:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 4. Start the application

```powershell
python app.py
```

Open the local address printed by Flask (typically `http://127.0.0.1:5000`).

## Configuration

The application reads these environment variables:

| Variable | Local development | Render production |
|---|---|---|
| `APP_ENV` | `development` | `production` |
| `SECRET_KEY` | Optional local fallback, if supported by your app | Set a long, random secret |
| `DATABASE_PATH` | Leave unset to use `instance/helpcircle.db` | `/var/data/helpcircle.db` |
| `UPLOAD_FOLDER` | Leave unset to use the app's local upload folder | `/var/data/uploads` |

Never commit your real `.env` file or production secret key.

## Deploy on Render

This project is configured for a Render **Python web service** using Gunicorn and SQLite on a persistent disk.

1. Push the project to a GitHub repository.
2. In Render, create a new **Web Service** and connect the repository.
3. Use these commands:

   **Build command**
   ```bash
   pip install -r requirements.txt
   ```

   **Start command**
   ```bash
   gunicorn app:app
   ```

4. Add a persistent disk to the service with mount path:
   ```text
   /var/data
   ```

5. Add the following environment variables in Render:

   ```text
   APP_ENV=production
   DATABASE_PATH=/var/data/helpcircle.db
   UPLOAD_FOLDER=/var/data/uploads
   SECRET_KEY=<your-long-random-secret>
   ```

   Generate a secret key locally with:

   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

   Copy the generated value into Render's `SECRET_KEY` setting. Do not put it in GitHub or this README.

6. Deploy and check the service logs.

### Important SQLite note

The Render disk must be mounted at `/var/data`, and `DATABASE_PATH` must point inside that mount. The app and database modules must use the same path. A persistent disk is required to keep SQLite data across redeploys/restarts; confirm the disk and pricing options in your Render dashboard.

SQLite is suitable for a small, low-write-traffic deployment. If the application grows to handle substantial concurrent writes or multiple service instances, consider moving to PostgreSQL.

## Before pushing to GitHub

Check that these are not included in your commit:

- `venv/` or `.venv/`
- `.env`
- `instance/` and local `.db` files
- uploaded user documents
- `__pycache__/`

The `.gitignore` in this repository helps exclude these files. If a database, secret, or upload was already committed, adding it to `.gitignore` does not remove it from Git history or automatically untrack it.

## License

Add a license here if you intend to distribute this project publicly.
