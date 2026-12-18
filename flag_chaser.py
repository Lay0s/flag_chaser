"""flag-chaser — solves the timed multi-step API chain and prints the flag.

Flow:
  1) POST /api/token   -> short-lived token
  2) POST /api/verify  -> token-specific secret (must happen fast)
  3) POST /api/flag    -> exchange token + secret for the flag

The deadlines between the steps are too short to do by hand: the output of
each step is needed immediately in the next one, so the chain has to run
automatically. Works against any instance of the lab API — pass the base
URL as an argument, or the script will ask for it.

Python 3 standard library only — no pip install needed.
"""

import http.client
import json
import socket
import sys
import time
import urllib.error
import urllib.request

# Expired/rejected token: a fresh one may work. 401 means our request is
# malformed, so retrying would be pointless.
RETRYABLE_STATUSES = {400, 404, 410}
REQUEST_TIMEOUT = 5.0  # seconds; the API's own deadlines are tighter than this


class ApiError(Exception):
    """The API rejected a step (non-2xx) or answered with unusable data."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def describe_error(err):
    """Human-readable one-liner for an exception."""
    if isinstance(err, ApiError):
        return err.message
    if isinstance(err, urllib.error.URLError):
        return str(err.reason)
    return str(err)


def get_base_url(argv):
    """Read the API base URL from the command line, else ask for it."""
    if len(argv) > 1:
        base = argv[1]
    else:
        try:
            base = input("API base URL (e.g. http://IP:PORT): ")
        except EOFError:
            print("Failed: no base URL provided.")
            raise SystemExit(1)
    base = base.strip().rstrip("/")
    if not base.startswith(("http://", "https://")):
        print(f"Failed: '{base}' is not a valid base URL (expected http:// or https://).")
        raise SystemExit(1)
    return base


def post_json(base_url, path, payload=None, token=None, timeout=REQUEST_TIMEOUT):
    """POST JSON (optionally with a Bearer token) and return the JSON response."""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(base_url + path, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except urllib.error.HTTPError as err:
        # Error bodies are JSON like {"error": "..."} when the API rejects a step.
        try:
            error_data = json.loads(err.read().decode("utf-8"))
            message = error_data.get("error", str(err.reason)) if isinstance(error_data, dict) else str(err.reason)
        except ValueError:  # non-JSON body (UnicodeDecodeError is a ValueError)
            message = str(err.reason)
        raise ApiError(err.code, message) from err
    try:
        data = json.loads(body.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("response is not a JSON object")
        return data
    except ValueError as err:
        raise ApiError(0, "API returned invalid JSON") from err


def fetch_token(base_url):
    """Step 1: create a short-lived token."""
    data = post_json(base_url, "/api/token")
    if "token" not in data:
        raise ApiError(0, "token response missing 'token' key")
    print(f"[1/3] Requesting token ... ok (verify within {data.get('verifyWithinMs', '?')} ms)")
    return data


def verify_token(base_url, token):
    """Step 2: verify the token quickly to receive its secret."""
    data = post_json(base_url, "/api/verify", token=token)
    if "secret" not in data:
        raise ApiError(0, "verify response missing 'secret' key")
    print(f"[2/3] Verifying token ... ok (claim within {data.get('claimWithinMs', '?')} ms)")
    return data["secret"]


def claim_flag(base_url, token, secret):
    """Step 3: exchange the verified token + secret for the flag."""
    data = post_json(base_url, "/api/flag", payload={"secret": secret}, token=token)
    if "flag" not in data:
        raise ApiError(0, "flag response missing 'flag' key")
    print("[3/3] Claiming flag ... ok")
    return data["flag"]


def solve(base_url, max_attempts=3):
    """Run the full chain, retrying with a fresh token when one expires."""
    for attempt in range(1, max_attempts + 1):
        try:
            token_data = fetch_token(base_url)
            token = token_data["token"]
            secret = verify_token(base_url, token)
            return claim_flag(base_url, token, secret)
        except (ApiError, TimeoutError, socket.timeout, ConnectionError, http.client.HTTPException) as err:
            if isinstance(err, ApiError) and err.status not in RETRYABLE_STATUSES:
                raise  # malformed request or unusable response: retrying won't help
            if attempt == max_attempts:
                raise ApiError(0, f"no flag after {max_attempts} attempts (last error: {describe_error(err)})") from err
            print(f"[!] Attempt {attempt} failed: {describe_error(err)} - trying a fresh token.")
            time.sleep(0.5)


def main():
    try:
        base_url = get_base_url(sys.argv)
        flag = solve(base_url)
        print(f"\nFLAG: {flag}")
    except (ApiError, urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError, http.client.HTTPException) as err:
        print(f"Failed: {describe_error(err)}")
        raise SystemExit(1)
    except KeyboardInterrupt:
        print("\nAborted.")
        raise SystemExit(130)


if __name__ == "__main__":
    main()
