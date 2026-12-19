import logging

from homeassistant.components.sensor import SensorEntity
from homeassistant.components.sensor.const import SensorDeviceClass, SensorStateClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.typing import StateType

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]

    # Проверяем, есть ли уже данные
    if not coordinator.data:
        _LOGGER.info("No data available yet, entities will be added when data arrives")
        # Добавляем пустой список - сенсоры будут добавлены позже через слушатель
        async_add_entities([])

        # Регистрируем слушатель для добавления сенсоров при получении данных
        def _add_entities():
            if coordinator.data:
                entities = [
                    ZontSensor(coordinator, key) for key in coordinator.data.keys()
                ]
                if entities:
                    _LOGGER.info(f"Adding {len(entities)} sensor entities")
                    async_add_entities(entities)

        # Подписываемся на обновления координатора
        coordinator.async_add_listener(_add_entities)
        return

    # Если данные уже есть, создаем сенсоры сразу
    entities = [ZontSensor(coordinator, key) for key in coordinator.data.keys()]

    if entities:
        _LOGGER.info(f"Adding {len(entities)} sensor entities immediately")
        async_add_entities(entities)
    else:
        _LOGGER.warning("No sensor data available to create entities")


class ZontSensor(CoordinatorEntity, SensorEntity):
    """Датчик Zont с координатором обновлений."""

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        self.key = key
        self._attr_unique_id = f"zont_{key}"

        # Получаем данные датчика для настройки
        payload = coordinator.data.get(key, {})
        sensor_type = payload.get("type")

        # Устанавливаем начальное имя
        self._attr_name = payload.get("name", key)

        # Настраиваем единицы измерения и класс устройства
        self._setup_sensor_properties(sensor_type)

    def _setup_sensor_properties(self, sensor_type):
        """Настраиваем свойства датчика в зависимости от типа."""
        if sensor_type in (0, 1, 27):  # analog_inp, temp_sens_dig, temp_sens_an
            if sensor_type in (1, 27):  # температурные датчики
                self._attr_native_unit_of_measurement = "°C"
                self._attr_unit_of_measurement = "°C"
                self._attr_device_class = SensorDeviceClass.TEMPERATURE
                self._attr_state_class = SensorStateClass.MEASUREMENT
            else:  # аналоговый вход
                self._attr_unit_of_measurement = None
                self._attr_device_class = None
                self._attr_state_class = SensorStateClass.MEASUREMENT
        elif sensor_type == 8:  # radio_sens
            self._attr_unit_of_measurement = "dBm"
            self._attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif sensor_type == 16:  # temp_circuit
            self._attr_native_unit_of_measurement = "°C"
            self._attr_unit_of_measurement = "°C"
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif sensor_type == 20:  # heat_mode - булево значение
            self._attr_unit_of_measurement = None
            self._attr_device_class = None
            self._attr_state_class = None
        else:
            self._attr_unit_of_measurement = None
            self._attr_device_class = None
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def available(self) -> bool:
        """Сущность доступна если координатор имеет данные и последнее обновление прошло успешно."""
        return (
            self.coordinator.last_update_success and self.key in self.coordinator.data
        )

    @property
    def native_value(self):
        """Возвращаем основное значение датчика с правильным типом."""
        if not self.available:
            return None

        payload = self.coordinator.data.get(self.key, {})
        sensor_type = payload.get("type")

        # Получаем сырое значение
        raw_value = None
        if "v" in payload:
            raw_value = payload["v"]
        elif "t" in payload:
            raw_value = payload["t"]

        if raw_value is None:
            return None

        # Преобразуем значение в зависимости от типа датчика
        return self._convert_value(raw_value, sensor_type)

    def _convert_value(self, value, sensor_type):
        """Преобразуем значение в нужный тип."""
        if sensor_type in (0, 1, 27):  # Числовые типы
            try:
                # Пытаемся преобразовать в float
                return float(value)
            except (ValueError, TypeError):
                return None
        elif sensor_type == 20:  # heat_mode - булево
            # Преобразуем в булево значение
            if isinstance(value, bool):
                return value
            elif isinstance(value, (int, float)):
                return bool(value)
            elif isinstance(value, str):
                return value.lower() in ("true", "1", "on", "yes")
            else:
                return bool(value)
        else:
            # Для остальных типов оставляем как есть, но пытаемся сделать числом
            try:
                return float(value)
            except (ValueError, TypeError):
                return value

    @property
    def extra_state_attributes(self):
        """Дополнительные атрибуты из полезной нагрузки."""
        if not self.available:
            return {}

        payload = self.coordinator.data.get(self.key, {})
        # Исключаем основные поля из атрибутов
        excluded_keys = {"v", "t", "name", "type", "id"}
        return {k: v for k, v in payload.items() if k not in excluded_keys}

    @property
    def name(self):
        """Имя датчика, может обновляться."""
        if not self.available:
            return self._attr_name
        payload = self.coordinator.data.get(self.key, {})
        return payload.get("name", self._attr_name)
