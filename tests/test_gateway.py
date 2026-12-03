import json
import time
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from reporting_system_inference.gateway import Gateway, Verifier
from reporting_system_inference.runtime import InvalidSelection, parse_request, select

TENANT = "aa000000-0000-0000-0000-000000000001"
AUD = "aa000000-0000-0000-0000-000000000002"


@pytest.fixture
def identity():
    verifier = Verifier(TENANT, AUD)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    verifier.keys = Mock()
    verifier.keys.get_signing_key_from_jwt.return_value = SimpleNamespace(key=key.public_key())
    now = int(time.time())
    claims = dict(
        tid=TENANT,
        aud=AUD,
        iss=verifier.issuer,
        ver="2.0",
        exp=now + 120,
        nbf=now - 10,
        roles=["Inference.Invoke"],
        idtyp="app",
    )
    return Gateway(verifier, "http://runtime:8080"), key, claims


def invoke(app, path="/v1/findings/select", token="", data=None, run_id=""):
    raw = json.dumps(data or {"question": "How did revenue change?", "findings": ["Revenue rose."]}).encode()
    env = {
        "PATH_INFO": path,
        "REQUEST_METHOD": "GET" if path == "/ready" else "POST",
        "HTTP_AUTHORIZATION": token,
        "HTTP_X_REPORT_RUN_ID": run_id,
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": str(len(raw)),
        "wsgi.input": BytesIO(raw),
    }
    start = Mock()
    body = json.loads(b"".join(app(env, start)))
    return int(start.call_args.args[0][:3]), body


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"aud": TENANT}, 401),
        ({"tid": AUD}, 401),
        ({"iss": "https://other.invalid"}, 401),
        ({"exp": 1}, 401),
        ({"nbf": 2500000000}, 401),
        ({"ver": "1.0"}, 401),
        ({"roles": []}, 403),
        ({"roles": "Inference.Invoke"}, 403),
        ({"idtyp": "user"}, 403),
        ({"scp": "user_impersonation"}, 403),
    ],
)
def test_claims(identity, changes, status):
    app, key, claims = identity
    token = jwt.encode(claims | changes, key, algorithm="RS256")
    assert invoke(app, token=f"Bearer {token}")[0] == status


def test_signed_workload_and_model_failure(identity):
    app, key, claims = identity
    token = "Bearer " + jwt.encode(claims, key, algorithm="RS256")
    assert invoke(app)[0] == 401
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    assert invoke(app, token="Bearer " + jwt.encode(claims, other, algorithm="RS256"))[0] == 401
    with patch("reporting_system_inference.gateway.select", return_value={"index": 1, "finding": "Revenue rose."}):
        assert invoke(app, token=token) == (200, {"index": 1, "finding": "Revenue rose."})
    with patch("reporting_system_inference.gateway.select", side_effect=OSError):
        assert invoke(app, token=token)[0] == 503
    with patch("reporting_system_inference.gateway.urlopen", side_effect=OSError):
        assert invoke(app, path="/ready")[0] == 503


def runtime_reply(content):
    reply = {"choices": [{"finish_reason": "stop", "message": {"content": content}}]}
    return BytesIO(json.dumps(reply).encode())


@pytest.mark.parametrize("content", ['{"index":true}', '{"index":3}', '{"index":0,"comment":"x"}', "not json"])
def test_invalid_output(content):
    with (
        patch("reporting_system_inference.runtime.urlopen", return_value=runtime_reply(content)),
        pytest.raises(InvalidSelection),
    ):
        select("http://runtime", "why?", ["one"])


def test_abstention_and_input_bounds():
    with patch("reporting_system_inference.runtime.urlopen", return_value=runtime_reply('{"index":0}')):
        assert select("http://runtime", "where?", ["one"]) == {"index": 0, "finding": None}
    with pytest.raises(ValueError):
        parse_request({"question": "When?", "findings": ["a" * 221]})


def test_only_authenticated_uuid_and_status_are_emitted(identity, capsys):
    app, key, claims = identity
    token = "Bearer " + jwt.encode(claims, key, algorithm="RS256")
    run_id = "00000000-0000-4000-8000-000000000001"
    with patch("reporting_system_inference.gateway.select", return_value={"index": 0, "finding": None}):
        invoke(app, run_id=run_id)
        invoke(app, token=token, run_id="sensitive workbook name")
        assert capsys.readouterr().out == ""
        invoke(app, token=token, run_id=run_id)
    assert json.loads(capsys.readouterr().out) == {
        "component": "gateway",
        "event": "selection",
        "status": 200,
        "run_id": run_id,
    }
