"""Клиент локального WebSocket API контроллера ZONT.

Модуль не зависит от Home Assistant — только aiohttp/asyncio,
что позволяет тестировать его автономно.

Все функции только читают данные (req_ids / req_state),
никакие команды контроллеру не отправляются.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

from .const import (
    AUTH_TIMEOUT,
    COLLECT_TIMEOUT,
    SENSOR_TYPES,
    STEP_TIMEOUT,
    TYPE_MAP,
)

_LOGGER = logging.getLogger(__name__)


class ZontError(Exception):
    """Базовая ошибка API ZONT."""


class ZontConnectionError(ZontError):
    """Ошибка соединения или протокола."""


class ZontAuthError(ZontError):
    """Ошибка авторизации."""


def _normalize_host(host: str) -> str:
    """Убираем схему и слэши, если пользователь ввёл их в поле хоста."""
    host = host.strip().removeprefix("ws://").removeprefix("wss://")
    host = host.removeprefix("http://").removeprefix("https://")
    return host.rstrip("/")


async def async_get_state(
    session: aiohttp.ClientSession,
    host: str,
    username: str,
    password: str,
) -> dict[str, dict[str, Any]]:
    """Подключиться к контроллеру и вернуть {ключ: payload} всех устройств.

    Ключ — "<имя типа>_<id>", как в JS WebUI (C[тип][id]).
    """
    url = f"ws://{_normalize_host(host)}/ws"
    ws: aiohttp.ClientWebSocketResponse | None = None
    try:
        try:
            ws = await session.ws_connect(url)
        except (TimeoutError, aiohttp.ClientError, OSError) as err:
            raise ZontConnectionError(f"Не удалось подключиться к {url}: {err}") from err

        # 1) Авторизация
        try:
            await ws.send_json({"user": username, "pass": password})
            auth_response = await ws.receive_json(timeout=AUTH_TIMEOUT)
        except TimeoutError as err:
            raise ZontConnectionError("Таймаут авторизации") from err
        except (ValueError, TypeError) as err:
            raise ZontConnectionError(f"Некорректный ответ контроллера: {err}") from err

        if not isinstance(auth_response, dict) or "auth" not in auth_response:
            raise ZontConnectionError(f"Неожиданный ответ при авторизации: {auth_response}")
        if auth_response.get("auth") != 200:
            raise ZontAuthError(f"Авторизация не пройдена: {auth_response}")

        # 2) Запрашиваем списки id всех типов устройств
        for sensor_type in SENSOR_TYPES:
            await ws.send_json({"req_ids": sensor_type})

        ids: list[int] = []
        pending = len(SENSOR_TYPES)
        while pending > 0:
            try:
                msg = await ws.receive_json(timeout=STEP_TIMEOUT)
            except TimeoutError as err:
                raise ZontConnectionError("Таймаут получения списков устройств") from err
            except (ValueError, TypeError) as err:
                raise ZontConnectionError(f"Некорректное сообщение при получении id: {err}") from err
            if "ids" in msg:
                ids.extend(msg["ids"])
                pending -= 1
            elif "error" in msg:
                _LOGGER.warning("Ошибка запроса req_ids: %s", msg["error"])
                pending -= 1

        if not ids:
            raise ZontError("Контроллер не вернул ни одного устройства")

        _LOGGER.debug("Найдено устройств: %d", len(set(ids)))

        # 3) Запрашиваем состояние каждого устройства
        for device_id in set(ids):
            await ws.send_json({"id": device_id, "req_state": 0})

        # 4) Собираем ответы, пока не получим все или не истечёт таймаут
        data: dict[str, dict[str, Any]] = {}
        expected = len(set(ids))
        loop = asyncio.get_running_loop()
        deadline = loop.time() + COLLECT_TIMEOUT
        while len(data) < expected and loop.time() < deadline:
            remaining = deadline - loop.time()
            try:
                msg = await ws.receive_json(timeout=remaining)
            except TimeoutError:
                break
            except (ValueError, TypeError):
                if ws.closed:
                    break
                continue  # битое сообщение — пропускаем
            if not isinstance(msg, dict):
                continue
            if "type" in msg and "id" in msg:
                type_name = TYPE_MAP.get(msg["type"], f"unknown_{msg['type']}")
                data[f"{type_name}_{msg['id']}"] = msg

        if not data:
            raise ZontError("Контроллер не вернул ни одного состояния устройства")

        _LOGGER.debug("Получены данные для %d из %d устройств", len(data), expected)
        return data

    finally:
        if ws is not None and not ws.closed:
            await ws.close()
