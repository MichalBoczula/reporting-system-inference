"""Private WSGI endpoint for the reporting supervisor's managed identity."""

import json
import os
from http import HTTPStatus
from urllib.error import URLError
from urllib.request import urlopen
from uuid import UUID

import jwt
from jwt.exceptions import PyJWKClientConnectionError

from .runtime import InvalidSelection, parse_request, select


class InvalidRole(Exception):
    pass


class Verifier:
    def __init__(self, tenant, audience):
        self.tenant = str(UUID(tenant))
        self.audience = str(UUID(audience))
        self.issuer = f"https://login.microsoftonline.com/{self.tenant}/v2.0"
        self.keys = jwt.PyJWKClient(f"https://login.microsoftonline.com/{self.tenant}/discovery/v2.0/keys", timeout=5)

    def verify(self, token):
        if not token or len(token) > 16384:
            raise jwt.InvalidTokenError()
        key = self.keys.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            audience=self.audience,
            issuer=self.issuer,
            options={"require": ["iss", "aud", "exp", "nbf", "tid", "ver"]},
        )
        if claims["tid"] != self.tenant or claims["ver"] != "2.0":
            raise jwt.InvalidTokenError()
        roles = claims.get("roles")
        if (
            claims.get("idtyp") != "app"
            or "scp" in claims
            or not isinstance(roles, list)
            or "Inference.Invoke" not in roles
        ):
            raise InvalidRole()


def create_app():
    verifier = Verifier(os.environ["ENTRA_TENANT_ID"], os.environ["ENTRA_AUDIENCE"])
    return Gateway(verifier, os.environ.get("RUNTIME_URL", "http://runtime:8080").rstrip("/"))


class Gateway:
    def __init__(self, verifier, runtime):
        self.verifier, self.runtime = verifier, runtime

    def handle(self, env):
        path = env["PATH_INFO"]
        if path not in {"/ready", "/v1/findings/select"}:
            return 404, {}
        method = "GET" if path == "/ready" else "POST"
        if env["REQUEST_METHOD"] != method:
            return 405, {}
        if path == "/ready":
            with urlopen(self.runtime + "/health", timeout=3) as response:
                if json.load(response).get("status") != "ok":
                    return 503, {"ready": False}
            return 200, {"ready": True}
        scheme, _, token = env.get("HTTP_AUTHORIZATION", "").partition(" ")
        if scheme.lower() != "bearer":
            return 401, {}
        self.verifier.verify(token)
        try:
            env["reporting.run_id"] = str(UUID(env.get("HTTP_X_REPORT_RUN_ID", "")))
        except ValueError:
            pass
        if env.get("CONTENT_TYPE", "").split(";")[0].lower() != "application/json":
            return 415, {}
        try:
            length = int(env.get("CONTENT_LENGTH") or "0")
            if length > 16384:
                return 413, {}
            if length <= 0:
                return 400, {}
            question, findings = parse_request(json.loads(env["wsgi.input"].read(length)))
        except ValueError, RecursionError:
            return 400, {}
        return 200, select(self.runtime, question, findings)

    def __call__(self, env, start_response):
        try:
            status, body = self.handle(env)
        except PyJWKClientConnectionError:
            status, body = 503, {}
        except jwt.PyJWTError:
            status, body = 401, {}
        except InvalidRole:
            status, body = 403, {}
        except InvalidSelection:
            status, body = 502, {}
        except OSError, URLError, ValueError:
            status, body = 503, {}
        if run_id := env.get("reporting.run_id"):
            print(
                json.dumps({"component": "gateway", "event": "selection", "run_id": run_id, "status": status}),
                flush=True,
            )
        data = json.dumps(body).encode()
        headers = [
            ("Content-Type", "application/json"),
            ("Cache-Control", "no-store"),
            ("Content-Length", str(len(data))),
        ]
        if status == 401:
            headers.append(("WWW-Authenticate", "Bearer"))
        start_response(f"{status} {HTTPStatus(status).phrase}", headers)
        return [data]
