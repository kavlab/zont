import asyncio
import logging
from datetime import timedelta

from aiohttp import ClientConnectionError, WSMsgType
from homeassistant import core
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, SENSOR_TYPES, TYPE_MAP

_LOGGER = logging.getLogger(__name__)


class ZontDataUpdateCoordinator(DataUpdateCoordinator):
    """Координатор обновления данных Zont."""

    def __init__(
        self, hass: core.HomeAssistant, host: str, username: str, password: str
    ):
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=60),
        )
        self.host = host
        self.username = username
        self.password = password
        self.session = async_get_clientsession(hass)
        self._entities_added = False  # Флаг для отслеживания добавления сенсоров

    async def _async_update_data(self):
        """Подключаемся по WebSocket и собираем словарь {key: payload}."""
        ws_url = f"ws://{self.host}/ws"
        ws = None

        try:
            _LOGGER.debug(f"Connecting to {ws_url}")
            ws = await self.session.ws_connect(ws_url)

            # 1) Авторизация
            await ws.send_json({"user": self.username, "pass": self.password})

            # Ждем ответ на авторизацию
            try:
                auth_response = await ws.receive_json(timeout=5)
                _LOGGER.debug(f"Auth response: {auth_response}")
                # Проверяем успешность авторизации
                if auth_response.get("error"):
                    raise UpdateFailed(
                        f"Authentication failed: {auth_response.get('error')}"
                    )
            except asyncio.TimeoutError:
                raise UpdateFailed("Timeout during authentication")

            # 2) Запрашиваем ID всех датчиков
            all_ids = []
            for sensor_type in SENSOR_TYPES:
                await ws.send_json({"req_ids": sensor_type})
                try:
                    msg = await ws.receive_json(timeout=5)
                    if "ids" in msg and isinstance(msg["ids"], list):
                        for sensor_id in msg["ids"]:
                            all_ids.append((sensor_type, sensor_id))
                    elif "error" in msg:
                        _LOGGER.warning(
                            f"Error getting IDs for type {sensor_type}: {msg['error']}"
                        )
                except asyncio.TimeoutError:
                    _LOGGER.warning(
                        f"Timeout getting IDs for sensor type {sensor_type}"
                    )
                    continue

            _LOGGER.info(f"Found {len(all_ids)} sensors")

            if not all_ids:
                raise UpdateFailed("No sensors found")

            # 3) Запрашиваем текущее состояние по каждому ID
            for sensor_type, sensor_id in all_ids:
                await ws.send_json({"id": sensor_id, "req_state": 0})

            # 4) Собираем ответы в течение 5 секунд
            sensors = {}
            end = asyncio.get_event_loop().time() + 5

            while asyncio.get_event_loop().time() < end:
                try:
                    remaining_time = end - asyncio.get_event_loop().time()
                    if remaining_time <= 0:
                        break

                    msg = await ws.receive_json(timeout=remaining_time)

                    if "type" in msg and "id" in msg:
                        typ = TYPE_MAP.get(msg["type"], f"unknown_{msg['type']}")
                        key = f"{typ}_{msg['id']}"
                        sensors[key] = msg
                        _LOGGER.debug(f"Received data for {key}: {msg}")

                except asyncio.TimeoutError:
                    break
                except Exception as e:
                    _LOGGER.warning(f"Error receiving message: {e}")
                    break

            _LOGGER.info(f"Collected data for {len(sensors)} sensors")

            if not sensors:
                raise UpdateFailed("No sensor data received")

            return sensors

        except ClientConnectionError as err:
            raise UpdateFailed(f"Connection error: {err}") from err
        except Exception as err:
            _LOGGER.error(f"Unexpected error during data update: {err}")
            raise UpdateFailed(f"Unexpected error: {err}") from err
        finally:
            if ws and not ws.closed:
                await ws.close()
