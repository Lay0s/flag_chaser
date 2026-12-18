# flag-chaser

Solves the timed multi-step API chain from the LAB1 assignment and prints the flag.

## Why a script?

The API hands out a short-lived token that must be:

1. created (`POST /api/token`),
2. verified within a few seconds (`POST /api/verify`, Bearer token) to get a secret,
3. exchanged for the flag shortly after (`POST /api/flag`, Bearer token + secret).

The deadlines are too short to do manually — the output of each step is needed
immediately in the next one, so the whole chain has to run automatically.

## Run it

Python 3 only, no dependencies to install (`requirements.txt` is intentionally comment-only).

```bash
python3 flag_chaser.py http://<API-IP>:<PORT>
# or run without arguments and type the URL when asked:
python3 flag_chaser.py
```

## What you should see

```
[1/3] Requesting token ... ok (verify within 5000 ms)
[2/3] Verifying token ... ok (claim within 2000 ms)
[3/3] Claiming flag ... ok

FLAG: FLAG{automation_beats_manual}
```

## Error handling

- Invalid/missing base URL → clean usage error (URL is also asked for interactively).
- Connection errors / timeouts → one-line `Failed: ...` message instead of a traceback.
- Expired or rejected token (HTTP 400/404/410) → automatic retry with a fresh token, up to 3 attempts.
- Unexpected API responses (missing keys, bad JSON) → clear error message, no traceback.
