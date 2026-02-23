import hmac
import hashlib
import json
import re
from collections import deque
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import requests
from django.conf import settings
from django.http import HttpResponse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


@dataclass
class Event:
    owner_id: str
    comment_id: str
    text: str
    from_id: str
    username: str


class GraphAPIError(Exception):
    def __init__(self, message: str, details: Any = None):
        super().__init__(message)
        self.details = details


def normalize_text(value: Any) -> str:
    return str(value or '').strip()


BOT = settings.INSTAGRAM_BOT
MAX_DEDUPE = 10_000
processed_comments: set[str] = set()
processed_queue: deque[str] = deque()


def is_placeholder(value: Any) -> bool:
    text = normalize_text(value)
    return text.startswith('REQUIRED_')


def get_config_value(key: str, default: str = '') -> str:
    value = normalize_text(BOT.get(key, default))
    if is_placeholder(value):
        return ''
    return value


def get_trigger_regex() -> re.Pattern[str]:
    custom = normalize_text(BOT.get('TRIGGER_REGEX'))
    if custom:
        return re.compile(custom, re.UNICODE)

    mode = normalize_text(BOT.get('TRIGGER_MODE', 'any')).lower()
    if mode == 'plus_only':
        return re.compile(r'^\s*\+\s*$', re.UNICODE)

    return re.compile(r'^\s*\S(?:[\s\S]*\S)?\s*$', re.UNICODE)


TRIGGER_REGEX = get_trigger_regex()


def is_valid_signature(raw_body: bytes, signature_header: str | None) -> bool:
    app_secret = get_config_value('APP_SECRET')
    if not app_secret:
        return True

    if not signature_header or not raw_body:
        return False

    expected = 'sha256=' + hmac.new(
        app_secret.encode('utf-8'), raw_body, hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(signature_header, expected)


def add_processed(comment_id: str) -> None:
    if comment_id in processed_comments:
        return

    processed_comments.add(comment_id)
    processed_queue.append(comment_id)

    while len(processed_queue) > MAX_DEDUPE:
        oldest = processed_queue.popleft()
        processed_comments.discard(oldest)


def graph_post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    access_token = get_config_value('ACCESS_TOKEN')
    if not access_token:
        raise GraphAPIError('Missing ACCESS_TOKEN in environment')

    api_version = normalize_text(BOT.get('API_VERSION', 'v22.0'))
    graph_base_url = normalize_text(BOT.get('GRAPH_BASE_URL', 'https://graph.instagram.com')).rstrip('/')
    url = f'{graph_base_url}/{api_version}/{path.lstrip("/")}'

    try:
        response = requests.post(
            url,
            headers={
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json',
            },
            data=json.dumps(payload),
            timeout=20,
        )
    except requests.RequestException as exc:
        raise GraphAPIError('Graph API connection failed', details=str(exc)) from exc

    try:
        data = response.json()
    except ValueError:
        data = {'raw': response.text}

    if not response.ok:
        raise GraphAPIError(f'Graph API {response.status_code}', details=data)

    if isinstance(data, dict):
        return data

    return {'data': data}


def send_private_reply(comment_id: str) -> dict[str, Any]:
    endpoint_id = get_config_value('MESSAGING_ENDPOINT_ID')
    if not endpoint_id:
        raise GraphAPIError('Missing MESSAGING_ENDPOINT_ID in environment')

    dm_text = normalize_text(BOT.get('DM_TEXT'))
    if not dm_text:
        raise GraphAPIError('Missing DM_TEXT in environment')

    path = f'{quote(endpoint_id, safe="")}/messages'

    return graph_post(
        path,
        {
            'recipient': {'comment_id': comment_id},
            'message': {'text': dm_text},
        },
    )


def send_heart_reply(comment_id: str) -> dict[str, Any]:
    heart_reply_text = BOT.get('HEART_REPLY_TEXT', '❤️')
    path = f'{quote(comment_id, safe="")}/replies'
    return graph_post(path, {'message': heart_reply_text})


def extract_comment_events(payload: dict[str, Any]) -> list[Event]:
    results: list[Event] = []
    entries = payload.get('entry') if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        return results

    for entry in entries:
        owner_id = str((entry or {}).get('id') or '')
        changes = (entry or {}).get('changes') if isinstance(entry, dict) else None
        if not isinstance(changes, list):
            continue

        for change in changes:
            field = (change or {}).get('field')
            if field not in {'comments', 'live_comments'}:
                continue

            value = (change or {}).get('value') if isinstance(change, dict) else {}
            if not isinstance(value, dict):
                continue

            comment_id = str(value.get('id') or value.get('comment_id') or '')
            if not comment_id:
                continue

            from_obj = value.get('from') if isinstance(value.get('from'), dict) else {}
            results.append(
                Event(
                    owner_id=owner_id,
                    comment_id=comment_id,
                    text=str(value.get('text') or ''),
                    from_id=str(from_obj.get('id') or ''),
                    username=str(from_obj.get('username') or ''),
                )
            )

    return results


def can_process_event(event: Event) -> bool:
    if not event.comment_id:
        return False

    if event.comment_id in processed_comments:
        return False

    if BOT.get('IGNORE_SELF', True) and event.owner_id and event.from_id and event.owner_id == event.from_id:
        return False

    return bool(TRIGGER_REGEX.match(event.text or ''))


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'ok': True})


class WebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        mode = request.query_params.get('hub.mode')
        token = request.query_params.get('hub.verify_token')
        challenge = request.query_params.get('hub.challenge', '')

        verify_token = normalize_text(BOT.get('VERIFY_TOKEN'))
        if mode == 'subscribe' and token == verify_token:
            return HttpResponse(str(challenge), status=200)

        return HttpResponse('Forbidden', status=403)

    def post(self, request):
        raw_body = request.body
        signature_header = request.headers.get('X-Hub-Signature-256')

        if not is_valid_signature(raw_body, signature_header):
            return Response({'error': 'Invalid signature'}, status=status.HTTP_401_UNAUTHORIZED)

        payload = request.data if isinstance(request.data, dict) else {}
        if not payload.get('object') or not isinstance(payload.get('entry'), list):
            return Response({'ok': True, 'skipped': 'no_entry'})

        events = extract_comment_events(payload)
        if not events:
            return Response({'ok': True, 'skipped': 'no_comment_events'})

        results: list[dict[str, Any]] = []
        for event in events:
            if not can_process_event(event):
                results.append({'comment_id': event.comment_id, 'action': 'skipped'})
                continue

            try:
                dm_response = send_private_reply(event.comment_id)
                heart_response: dict[str, Any] | None = None

                if BOT.get('PUBLIC_HEART_REPLY', True):
                    try:
                        heart_response = send_heart_reply(event.comment_id)
                    except GraphAPIError as heart_error:
                        heart_response = {
                            'error': str(heart_error),
                            'details': heart_error.details,
                        }

                add_processed(event.comment_id)
                results.append(
                    {
                        'comment_id': event.comment_id,
                        'username': event.username,
                        'action': 'dm_sent',
                        'dm': dm_response,
                        'heart': heart_response,
                    }
                )
            except GraphAPIError as error:
                results.append(
                    {
                        'comment_id': event.comment_id,
                        'username': event.username,
                        'action': 'error',
                        'error': str(error),
                        'details': error.details,
                    }
                )

        return Response({'ok': True, 'results': results})


def instagram_callback(request):
    code = request.GET.get('code')
    if not code:
        return HttpResponse('Code not found')

    return HttpResponse(f'Instagram code: {code}')
