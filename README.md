# Nest Room Temperatures

Home Assistant integration that reads **Nest Temperature Sensors** (KR1 / remote comfort sensors) from Google Home Foyer. Official Nest SDM only reports the active sensor on the thermostat. This integration lists each room sensor.

It is unofficial. Google can change or close Foyer. It does not control the thermostat and it does not add Nest Protect.

Sign-in matches [ha-google-home](https://github.com/leikoilja/ha-google-home): you paste a one-time `oauth_token` cookie from Google Embedded Setup. Home Assistant stores a **master token**, not the cookie. The cookie expires in minutes.

A Cloud Console OAuth client cannot call Foyer. Foyer accepts a Bearer token only when the audience is the Google Home app identity.

## Sensors per device

| Sensor | Source |
|---|---|
| Temperature | Foyer `GetTraits` `ambientAirTemperatureC` (Fahrenheit is converted) |
| Battery | Foyer energy-storage trait when present (diagnostic) |

Poll interval: 5 minutes.

## Setup

1. Install through HACS as a custom repository (category: Integration).
2. Restart Home Assistant.
3. Open [Google Embedded Setup](https://accounts.google.com/EmbeddedSetup) in a desktop browser and sign in with the Google account that owns the sensors.
4. Select **I agree**. The page may keep loading. That is normal.
5. Copy the `oauth_token` cookie (it starts with `oauth2_4/`). Use the console script below, or DevTools → Application → Cookies → `https://accounts.google.com` → `oauth_token`.
6. In Home Assistant, add **Nest Room Temperatures** and paste the cookie.

Do not paste the cookie into chat or into git. The cookie is one-time. The integration stores `aas_et/...` as the master token.

## Console script

On `https://accounts.google.com/EmbeddedSetup` after **I agree**, open the console (F12 → Console) and paste:

```js
(() => {
  const prefix = "oauth2_4/";
  const host = location.hostname;
  if (!host.endsWith("google.com")) {
    console.warn(
      "Open https://accounts.google.com/EmbeddedSetup, sign in, then run this script again.",
    );
    return;
  }
  const raw = document.cookie
    .split("; ")
    .find((part) => part.startsWith("oauth_token="));
  if (!raw) {
    console.warn(
      "oauth_token is not readable from JavaScript (it is often HttpOnly).\n" +
        "DevTools → Application → Cookies → https://accounts.google.com → oauth_token.\n" +
        "Copy the value. It starts with oauth2_4/.",
    );
    return;
  }
  const value = decodeURIComponent(raw.slice("oauth_token=".length));
  if (!value.startsWith(prefix)) {
    console.warn(
      "Found oauth_token, but it does not start with oauth2_4/. Copy it from Application → Cookies instead.",
    );
    return;
  }
  const done = () =>
    console.log("oauth_token is on the clipboard. Paste it in Home Assistant.");
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(value).then(done, () => console.log(value));
    return;
  }
  console.log(value);
})();
```

The same script is in [`scripts/copy-oauth-token.js`](scripts/copy-oauth-token.js).

If the cookie is HttpOnly, the script cannot read it. Copy it from the Application tab.

## Development

This integration uses `glocaltokens==2.1.1` (same pin as ha-google-home). That library does Google's Android token exchange. Writing that exchange by hand is not a good choice.

```bash
python3.14 -m venv .venv && .venv/bin/pip install -r requirements_test.txt
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pytest
```
