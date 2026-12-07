"""Constants for Nest Room Temperatures."""

from datetime import timedelta

DOMAIN = "nest_temps"

OAUTH2_AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
OAUTH2_TOKEN = "https://oauth2.googleapis.com/token"

# Google Home Foyer scopes. A Cloud Console OAuth client may reject these.
# The config flow still uses them; Google then either consents or returns invalid_scope.
SCOPES = [
    "openid",
    "email",
    "https://www.googleapis.com/auth/nest-account",
    "https://www.googleapis.com/auth/homegraph",
]

FOYER_HOST = "https://googlehomefoyer-pa.googleapis.com"
RPC_GET_HOME_GRAPH = "/$rpc/google.internal.home.foyer.v1.StructuresService/GetHomeGraph"
RPC_GET_TRAITS = "/$rpc/google.internal.home.foyer.v1.HomeControlService/GetTraits"

NEST_TEMP_MODEL = "Nest Temperature Sensor"
NEST_AGENT = "nest-home-assistant-prod"
DEVICE_TYPE_SENSOR = "action.devices.types.SENSOR"

UPDATE_INTERVAL = timedelta(minutes=5)

USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
