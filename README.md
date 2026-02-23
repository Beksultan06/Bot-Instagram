# Instagram Comment -> Direct Auto Reply (DRF)

DRF webhook server that:

1. Receives Instagram `comments` / `live_comments` events.
2. Sends private reply (Direct) to the commenter.
3. Optionally posts public `❤️` reply as workaround for auto-like behavior.

## API Reality

- Private reply to comment is supported by Meta APIs.
- One private reply per comment.
- Usually must be sent within 7 days after comment.
- Direct "like this comment" automation may be unavailable in official API for this flow.

## Project Endpoints

- `GET /health`
- `GET /webhook` (Meta verification)
- `POST /webhook` (incoming events)

## 1) Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill `.env` with real values.

## 2) Required `.env` values

- `VERIFY_TOKEN`
- `ACCESS_TOKEN`
- `MESSAGING_ENDPOINT_ID`
- `DM_TEXT`

Optional but recommended:

- `APP_SECRET` for webhook signature validation
- `TRIGGER_MODE=any` (your case: any non-empty comment)
- `PUBLIC_HEART_REPLY=true` to auto-post `❤️` as public comment reply

## 3) Run

```bash
python manage.py migrate
python manage.py runserver 0.0.0.0:8000
```

Check health:

```bash
curl http://localhost:8000/health
```

## 4) Webhook URL

Use public HTTPS URL (ngrok or server):

```bash
ngrok http 8000
```

In Meta Webhooks settings:

- Callback URL: `https://<your-public-host>/webhook`
- Verify token: same as `.env -> VERIFY_TOKEN`
- Subscribe to `comments` (and optionally `live_comments`)

## 5) Trigger behavior for your scenario

You asked: comment is `+` or any word.

Default config already does this:

- `TRIGGER_MODE=any`

If you want only `+`:

- `TRIGGER_MODE=plus_only`

## 6) Test local webhook

```bash
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "object":"instagram",
    "entry":[{
      "id":"1784XXXX",
      "changes":[{
        "field":"comments",
        "value":{
          "id":"1799XXXX",
          "text":"+",
          "from":{"id":"12345","username":"test_user"}
        }
      }]
    }]
  }'
```

## 7) Production notes

- Keep webhook server behind HTTPS.
- Store dedupe state in Redis/DB for multi-instance deploys.
- Rotate long-lived tokens and monitor API errors.

## File Map

- `manage.py`
- `config/settings.py`
- `config/urls.py`
- `bot/views.py`
- `bot/urls.py`
- `.env.example`
- `requirements.txt`
