"""Client for the local ZONT WebSocket API.

This module has no Home Assistant dependencies (only aiohttp/asyncio),
which makes it testable standalone.

All functions are read-only (req_ids / req_state): no commands (cmd)
are ever sent to the controller, so integration never changes any
controller or boiler settings.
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
    """Base ZONT API error."""


class ZontConnectionError(ZontError):
    """Connection or protocol error."""


class ZontAuthError(ZontError):
    """Authentication error."""


def _normalize_host(host: str) -> str:
    """Strip scheme and trailing slashes if the user typed them into the host field."""
    host = host.strip().removeprefix("ws://").removeprefix("wss://")
    host = host.removeprefix("http://").removeprefix("https://")
    return host.rstrip("/")


async def async_get_state(
    session: aiohttp.ClientSession,
    host: str,
    username: str,
    password: str,
) -> dict[str, dict[str, Any]]:
    """Connect to the controller and return {key: payload} for every device.

    The key is "<type name>_<id>", mirroring the WebUI JS (C[type][id]).
    """
    url = f"ws://{_normalize_host(host)}/ws"
    ws: aiohttp.ClientWebSocketResponse | None = None
    try:
        try:
            ws = await session.ws_connect(url)
        except (TimeoutError, aiohttp.ClientError, OSError) as err:
            raise ZontConnectionError(f"Failed to connect to {url}: {err}") from err

        # 1) Authentication
        try:
            await ws.send_json({"user": username, "pass": password})
            auth_response = await ws.receive_json(timeout=AUTH_TIMEOUT)
        except TimeoutError as err:
            raise ZontConnectionError("Timeout during authentication") from err
        except (ValueError, TypeError) as err:
            raise ZontConnectionError(f"Invalid controller response: {err}") from err

        if not isinstance(auth_response, dict) or "auth" not in auth_response:
            raise ZontConnectionError(f"Unexpected auth response: {auth_response}")
        if auth_response.get("auth") != 200:
            raise ZontAuthError(f"Authentication failed: {auth_response}")

        # 2) Request the list of device ids for every type
        for sensor_type in SENSOR_TYPES:
            await ws.send_json({"req_ids": sensor_type})

        ids: list[int] = []
        pending = len(SENSOR_TYPES)
        while pending > 0:
            try:
                msg = await ws.receive_json(timeout=STEP_TIMEOUT)
            except TimeoutError as err:
                raise ZontConnectionError("Timeout waiting for device id lists") from err
            except (ValueError, TypeError) as err:
                raise ZontConnectionError(f"Invalid message while fetching ids: {err}") from err
            if "ids" in msg:
                ids.extend(msg["ids"])
                pending -= 1
            elif "error" in msg:
                _LOGGER.warning("req_ids error: %s", msg["error"])
                pending -= 1

        if not ids:
            raise ZontError("The controller reported no devices")

        _LOGGER.debug("Found %d devices", len(set(ids)))

        # 3) Request the state of every device
        for device_id in set(ids):
            await ws.send_json({"id": device_id, "req_state": 0})

        # 4) Collect responses until we have all of them or the timeout expires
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
                continue  # broken message — skip it
            if not isinstance(msg, dict):
                continue
            if "type" in msg and "id" in msg:
                type_name = TYPE_MAP.get(msg["type"], f"unknown_{msg['type']}")
                data[f"{type_name}_{msg['id']}"] = msg

        if not data:
            raise ZontError("The controller returned no device states")

        _LOGGER.debug("Received data for %d of %d devices", len(data), expected)
        return data

    finally:
        if ws is not None and not ws.closed:
            await ws.close()
