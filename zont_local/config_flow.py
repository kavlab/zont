import asyncio
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import logging

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class ZontConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    CONNECTION_CLASS = config_entries.CONN_CLASS_LOCAL_POLL

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input:
            # Проверяем подключение
            try:
                await self._test_connection(
                    user_input[CONF_HOST],
                    user_input[CONF_USERNAME],
                    user_input[CONF_PASSWORD],
                )
                return self.async_create_entry(
                    title=f"Zont ({user_input[CONF_HOST]})", data=user_input
                )
            except Exception as e:
                _LOGGER.error(f"Connection test failed: {e}")
                errors["base"] = "cannot_connect"

        data_schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default="192.168.1.100"): str,
                vol.Required(CONF_USERNAME, default=""): str,
                vol.Required(CONF_PASSWORD, default=""): str,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=data_schema,
            errors=errors,
            description_placeholders={
                "host_example": "10.1.1.37",
            },
        )

    async def _test_connection(self, host: str, username: str, password: str):
        """Тестируем подключение к Zont."""
        session = async_get_clientsession(self.hass)
        ws_url = f"ws://{host}/ws"

        try:
            ws = await session.ws_connect(ws_url)

            # Отправляем авторизацию
            await ws.send_json({"user": username, "pass": password})

            # Ждем ответ
            response = await ws.receive_json(timeout=10)

            if response.get("error"):
                await ws.close()
                raise Exception(f"Auth failed: {response['error']}")

            await ws.close()
            _LOGGER.info("Connection test successful")

        except asyncio.TimeoutError:
            raise Exception("Connection timeout")
        except Exception as e:
            raise Exception(f"Connection failed: {e}")
