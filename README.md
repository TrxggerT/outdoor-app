# Outdoor

A social app for sharing outdoor adventures. Built with a Flet (Python) client
and a Flask REST API, migrated from an earlier PHP/MySQL web app.

## Features
- Register and log in (JWT auth, bcrypt password hashing)
- Personalised feed and explore page
- Posts with photos and locations
- Likes, comments, follow/unfollow
- User profiles with avatar uploads

## Tech stack
- **Client:** Flet (Python)
- **API:** Flask, Gunicorn
- **Database:** MySQL-compatible (TiDB Cloud)
- **Image storage:** Cloudinary

## Project structure
- `app/src/main.py`: Flet app entry point
- `api/app.py`: Flask API
- `app/requirements.txt`, `api/requirements.txt`: dependencies

## Running locally
1. Copy `api/.env.example` to `api/.env` and fill in your own values.
2. Start the API: `python api/app.py`
3. Start the app: `flet run app/src/main.py`

Secrets are never committed to this repo.
