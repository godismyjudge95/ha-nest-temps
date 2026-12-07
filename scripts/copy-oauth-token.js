/* Nest Room Temperatures / ha-google-home
 *
 * Run this in the browser console on https://accounts.google.com/EmbeddedSetup
 * after you sign in and select "I agree".
 *
 * If oauth_token is HttpOnly, this script cannot read it. Use DevTools →
 * Application → Cookies → https://accounts.google.com → oauth_token instead.
 */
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
