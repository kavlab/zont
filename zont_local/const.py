DOMAIN = "zont_local"
CONF_HOST = "host"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"

# Коды типов, как в JS:
SENSOR_TYPES = [16, 20, 1, 27, 0, 8, 10, 6]

TYPE_MAP = {
    0: "analog_inp",      # Аналоговый вход - числовое значение
    1: "temp_sens_dig",   # Цифровой температурный датчик - числовое значение
    6: "boiler_adapt",    # Адаптер котла
    8: "radio_sens",      # Радиодатчик - числовое значение (dBm)
    10: "web_elem",       # Веб-элемент
    16: "temp_circuit",   # Температурный контур - числовое значение
    20: "heat_mode",      # Режим отопления - булево значение
    27: "temp_sens_an"    # Аналоговый температурный датчик - числовое значение
}

# Типы данных для каждого сенсора
SENSOR_DATA_TYPES = {
    0: "numeric",    # analog_inp
    1: "numeric",    # temp_sens_dig
    6: "generic",    # boiler_adapt
    8: "numeric",    # radio_sens
    10: "generic",   # web_elem
    16: "numeric",   # temp_circuit
    20: "boolean",   # heat_mode
    27: "numeric"    # temp_sens_an
}
