"""Autenticación OAuth2 (client credentials) con Copernicus Data Space / Sentinel Hub."""
from pathlib import Path
import requests

TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
ROOT = Path(__file__).resolve().parent.parent


def load_env(path=ROOT / ".env"):
    env = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def get_token():
    env = load_env()
    r = requests.post(TOKEN_URL, data={
        "grant_type": "client_credentials",
        "client_id": env["CDSE_CLIENT_ID"],
        "client_secret": env["CDSE_CLIENT_SECRET"],
    }, timeout=60)
    if r.status_code != 200:
        raise RuntimeError(f"Autenticación fallida: HTTP {r.status_code} {r.json().get('error', '')}")
    return r.json()


if __name__ == "__main__":
    t = get_token()
    print("Autenticación OK | token_type:", t["token_type"], "| expira en (s):", t["expires_in"],
          "| longitud token:", len(t["access_token"]))
