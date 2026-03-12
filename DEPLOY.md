# Deploy Online

This app is prepared to deploy as a mobile-style web app.

## Recommended: Render

Files already added:
- `render.yaml`
- `requirements.txt`
- `Procfile`

## Steps

1. Push `/Users/solmaz/relationship_app` to a GitHub repo.
2. Create a new Render account or sign in.
3. Create a new Blueprint instance from that GitHub repo.
4. Render will detect `render.yaml` and create:
   - a web service
   - a PostgreSQL database
5. In Render, set the environment variable:
   - `REL_APP_PASSWORD=Arda2035`
6. Deploy.

## Result

You will get a public URL such as:

`https://your-app-name.onrender.com`

Open that URL on iPhone or Android, then:
- log in with the shared password
- add it to the home screen

## iPhone

1. Open the deployed URL in Safari.
2. Tap Share.
3. Tap `Add to Home Screen`.

## Android

1. Open the deployed URL in Chrome.
2. Tap the browser menu.
3. Tap `Install app` or `Add to Home screen`.

## Local Run

```bash
cd /Users/solmaz/relationship_app
python3 app.py
```

## Local Run On Network

```bash
cd /Users/solmaz/relationship_app
REL_APP_HOST=0.0.0.0 python3 app.py
```
