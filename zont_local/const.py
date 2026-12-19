"""Константы интеграции Zont Local (локальный WebSocket API контроллера ZONT)."""

DOMAIN = "zont_local"

CONF_HOST = "host"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"

DEFAULT_SCAN_INTERVAL = 60  # сек — как в WebUI контроллера
AUTH_TIMEOUT = 10  # сек, ожидание ответа на авторизацию
STEP_TIMEOUT = 10  # сек, ожидание ответа на req_ids
COLLECT_TIMEOUT = 10  # сек, сбор состояний после req_state

# Коды типов устройств, как в JS WebUI (порядок запроса req_ids)
SENSOR_TYPES = [16, 20, 1, 27, 0, 8, 10, 6]

TYPE_MAP = {
    0: "analog_inp",      # Аналоговый вход
    1: "temp_sens_dig",   # Цифровой температурный датчик
    6: "boiler_adapt",    # Адаптер котла (цифровая шина)
    8: "radio_sens",      # Радиодатчик
    10: "web_elem",       # Веб-элемент
    16: "temp_circuit",   # Температурный контур
    20: "heat_mode",      # Режим отопления
    27: "temp_sens_an",   # Аналоговый температурный датчик
}

TYPE_ANALOG_INP = 0
TYPE_TEMP_SENS_DIG = 1
TYPE_BOILER_ADAPT = 6
TYPE_RADIO_SENS = 8
TYPE_WEB_ELEM = 10
TYPE_TEMP_CIRCUIT = 16
TYPE_HEAT_MODE = 20
TYPE_TEMP_SENS_AN = 27

# Единицы аналоговых входов по индексу u (как в JS WebUI)
ANALOG_UNITS = ("В", "кОм", "бар", "км/ч", "об/мин", "л", "л/ч", "%")

# Текстовые состояния тревог аналоговых входов по stype (как в JS WebUI: w)
ANALOG_ALARM_STATES = {
    3: ("Закрыто", "Открыто"),
    4: ("Норма", "Сработал"),
    5: ("Норма", "Тревога"),
    6: ("Норма", "Протечка"),
    7: ("Норма", "Сработал"),
    8: ("Нет запроса тепла", "Запрос тепла"),
    9: ("Норма", "Авария"),
    10: ("Норма", "Авария"),
    11: ("Выключено", "Включено"),
    19: ("Норма", "Сработал"),
    20: ("Норма", "Сработал"),
}

# Текстовые состояния радиодатчиков по stype (как в JS WebUI: _)
RADIO_ALARM_STATES = {
    2: ("Норма", "Сработал"),
    3: ("Норма", "Сработал"),
    10: ("Норма", "Протечка"),
    11: ("Норма", "Сработал"),
    19: ("Норма", "Сработал"),
    20: ("Норма", "Сработал"),
}

# stype радиодатчиков, отображаемых в разделе «Температура» (только t, без h)
RADIO_TEMP_ONLY_STYPES = (5, 15, 18, 23)

# Состояния адаптера котла (поле state)
BOILER_STATE_MAP = {0: "off", 1: "on", 2: "error"}
BOILER_STATE_OPTIONS = ["off", "on", "error"]

# Условное «нет датчика» в контурах (как в JS WebUI: "--")
NO_TEMPERATURE = -273.0
