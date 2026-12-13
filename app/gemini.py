
"""Bounded Gemini retries and stable Flash fallback."""

import asyncio
import os
import re
import json as jsonlib
import logging
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx
from app.limits import BudgetExceeded

BASE = 'https://generativelanguage.googleapis.com/v1beta/models'
TRANSIENT = {429, 500, 502, 503, 504}

log = logging.getLogger("rivaliq.gemini")


class InvalidGeminiResponse(ValueError):
    pass


def delay(response, attempt):
    wait = 2 ** attempt
    value = response.headers.get('Retry-After')

    if value:
        try:
            seconds = float(value)
        except ValueError:
            try:
                seconds = (
                    parsedate_to_datetime(value)
                    - datetime.now(timezone.utc)
                ).total_seconds()
            except (ValueError, TypeError, OverflowError):
                seconds = 0

        if seconds > 15:
            return None

        wait = max(wait, seconds)

    return wait


def validate_response(response, request_body):
    config = request_body.get('generationConfig', {})

    if config.get('responseMimeType') != 'application/json':
        return

    try:
        payload = response.json()
        candidates = payload.get('candidates') or []

        if not candidates:
            raise InvalidGeminiResponse("No candidates returned")

        candidate = candidates[0]

        if candidate.get('finishReason') == 'MAX_TOKENS':
            raise InvalidGeminiResponse("Output token limit reached")

        parts = candidate.get('content', {}).get('parts', [])

        raw = ''.join(
            p.get('text', '')
            for p in parts
            if not p.get('thought')
        ).strip()

        if not raw:
            raise InvalidGeminiResponse("Empty JSON response")

        parsed = jsonlib.loads(raw)

        if not isinstance(parsed, dict):
            raise InvalidGeminiResponse("Expected JSON object")

    except InvalidGeminiResponse:
        raise

    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        raise InvalidGeminiResponse("Invalid JSON response") from None


async def catalog(client, headers, primary):
    if not hasattr(client, '_model_lock'):
        client._model_lock = asyncio.Lock()

    async with client._model_lock:
        if not hasattr(client, '_model_catalog'):
            names = []
            token = None

            for _ in range(3):
                params = {'pageSize': 100}

                if token:
                    params['pageToken'] = token

                r = await client.get(
                    BASE,
                    headers=headers,
                    params=params
                )

                r.raise_for_status()
                data = r.json()

                for item in data.get('models', []):
                    name = item.get('name', '').removeprefix('models/')

                    if (
                        re.fullmatch(
                            r'gemini-\d+(?:\.\d+)?-flash(?:-lite)?(?:-\d{3})?',
                            name
                        )
                        and 'generateContent' in item.get(
                            'supportedGenerationMethods', []
                        )
                    ):
                        names.append(name)

                token = data.get('nextPageToken')

                if not token:
                    break

            client._model_catalog = list(dict.fromkeys(names))

        names = client._model_catalog

    configured = [
        x.strip().removeprefix('models/')
        for x in os.getenv('GEMINI_FALLBACK_MODELS', '').split(',')
        if x.strip()
    ]

    if configured:
        return [
            x for x in configured
            if x in names and x != primary
        ][:1]

    return sorted(
        (x for x in names if x != primary and '-lite' in x),
        reverse=True
    )[:1]


async def generate(client, model, *, headers, json):
    model = model.removeprefix('models/')

    if not re.fullmatch(r'gemini-[a-zA-Z0-9.-]+', model):
        raise ValueError('Invalid Gemini model name')

    models = [model]
    last = None
    invalid_responses = 0

    for current in models:
        for attempt in range(3):
            try:
                response = await client.post(
                    f'{BASE}/{current}:generateContent',
                    headers=headers,
                    json=json
                )

                response.raise_for_status()
                validate_response(response, json)

                log.info("Gemini response successful model=%s", current)

                return response

            except BudgetExceeded:
                raise

            except InvalidGeminiResponse as exc:
                last = exc
                invalid_responses += 1

                log.warning(
                    "Gemini invalid response model=%s reason=%s attempt=%s",
                    current,
                    str(exc),
                    attempt + 1
                )

                if invalid_responses >= 2:
                    raise

                if attempt < 2:
                    await asyncio.sleep(2)

            except httpx.HTTPStatusError as exc:
                last = exc
                code = exc.response.status_code

                log.warning(
                    "Gemini model=%s HTTP=%s attempt=%s",
                    current,
                    code,
                    attempt + 1
                )

                if code not in TRANSIENT and code != 404:
                    raise

                if code == 404:
                    break

                wait = delay(exc.response, attempt)

                if wait is None:
                    raise

                if attempt < 2:
                    await asyncio.sleep(wait)

            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last = exc

                log.warning(
                    "Gemini network failure model=%s type=%s",
                    current,
                    type(exc).__name__
                )

                if attempt < 2:
                    await asyncio.sleep(2 ** attempt)

        if (
            current == model
            and os.getenv('GEMINI_ENABLE_FALLBACK', '1') == '1'
        ):
            try:
                models.extend(
                    await catalog(client, headers, model)
                )

            except BudgetExceeded:
                raise

            except (
                httpx.HTTPError,
                ValueError,
                TypeError,
                AttributeError
            ):
                log.warning("Gemini fallback discovery failed")

    if last is not None:
        raise last

    raise RuntimeError("Gemini generation failed")
