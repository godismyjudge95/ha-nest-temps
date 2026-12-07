"""Constants for Nest Room Temperatures."""

from datetime import timedelta

DOMAIN = "nest_temps"

CONF_OAUTH_TOKEN = "oauth_token"
CONF_MASTER_TOKEN = "master_token"
CONF_ANDROID_ID = "android_id"

OAUTH_TOKEN_PREFIX = "oauth2_4/"
MASTER_TOKEN_PREFIX = "aas_et/"
BROWSE_SETUP_URL = "https://accounts.google.com/EmbeddedSetup"

FOYER_HOST = "https://googlehomefoyer-pa.googleapis.com"
FOYER_HOST_FALLBACK = "https://googlehomefoyer-pa.clients6.google.com"
RPC_GET_HOME_GRAPH = "/$rpc/google.internal.home.foyer.v1.StructuresService/GetHomeGraph"
RPC_GET_TRAITS = "/$rpc/google.internal.home.foyer.v1.HomeControlService/GetTraits"

UPDATE_INTERVAL = timedelta(minutes=5)
