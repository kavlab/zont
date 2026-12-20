"""Constants for the ZONT Smart Local integration (local WebSocket API of ZONT controllers)."""

DOMAIN = "zont_smart_local"

CONF_HOST = "host"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"

DEFAULT_SCAN_INTERVAL = 60  # seconds — same as the controller WebUI
AUTH_TIMEOUT = 10  # seconds, wait for the auth response
STEP_TIMEOUT = 10  # seconds, wait for a req_ids response
COLLECT_TIMEOUT = 10  # seconds, collecting states after req_state

# Device type codes, as in the WebUI JS (req_ids request order)
SENSOR_TYPES = [16, 20, 1, 27, 0, 8, 10, 6]

TYPE_MAP = {
    0: "analog_inp",      # Analog input
    1: "temp_sens_dig",   # Digital temperature sensor
    6: "boiler_adapt",    # Boiler adapter (digital bus)
    8: "radio_sens",      # Radio sensor
    10: "web_elem",       # Web element
    16: "temp_circuit",   # Heating circuit
    20: "heat_mode",      # Heating mode
    27: "temp_sens_an",   # Analog temperature sensor
}

TYPE_ANALOG_INP = 0
TYPE_TEMP_SENS_DIG = 1
TYPE_BOILER_ADAPT = 6
TYPE_RADIO_SENS = 8
TYPE_WEB_ELEM = 10
TYPE_TEMP_CIRCUIT = 16
TYPE_HEAT_MODE = 20
TYPE_TEMP_SENS_AN = 27

# Units of analog inputs by the "u" field index (as in the WebUI JS).
# Uses standard HA-friendly unit symbols so that unit conversion works.
ANALOG_UNITS = ("V", "kΩ", "bar", "km/h", "rpm", "L", "L/h", "%")

# Text states of analog input alarms by "stype" (mirrors the WebUI JS map "w").
# The strings are kept in Russian because that is what the controller WebUI shows.
ANALOG_ALARM_STATES = {
    3: ("Closed", "Open"),
    4: ("Normal", "Triggered"),
    5: ("Normal", "Alarm"),
    6: ("Normal", "Leak"),
    7: ("Normal", "Triggered"),
    8: ("No heat request", "Heat request"),
    9: ("Normal", "Fault"),
    10: ("Normal", "Fault"),
    11: ("Off", "On"),
    19: ("Normal", "Triggered"),
    20: ("Normal", "Triggered"),
}

# Text states of radio sensors by "stype" (mirrors the WebUI JS map "_")
RADIO_ALARM_STATES = {
    2: ("Normal", "Triggered"),
    3: ("Normal", "Triggered"),
    10: ("Normal", "Leak"),
    11: ("Normal", "Triggered"),
    19: ("Normal", "Triggered"),
    20: ("Normal", "Triggered"),
}

# Radio sensor "stype" values displayed in the "Temperature" section (t only, no h)
RADIO_TEMP_ONLY_STYPES = (5, 15, 18, 23)

# Boiler adapter states (the "state" field)
BOILER_STATE_MAP = {0: "off", 1: "on", 2: "error"}
BOILER_STATE_OPTIONS = ["off", "on", "error"]

# Sentinel "no sensor" value in heating circuits (shown as "--" in the WebUI)
NO_TEMPERATURE = -273.0
