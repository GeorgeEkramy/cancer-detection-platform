"""End-to-end and security checks against a running stack.

    EARLYLIGHT_ADMIN_PASSWORD=... python deploy/smoke_test.py http://localhost:8080

The last check uses up the sign-in rate limit, so wait a minute before running it again.
"""

import http.client
import json
import os
import re
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8080"
if not BASE.startswith(("https://", "http://")):
    sys.exit("give the address of the site, starting with http:// or https://")
PASSWORD = os.environ["EARLYLIGHT_ADMIN_PASSWORD"]
CSRF = {"X-Requested-With": "earlylight"}


def request(method: str, path: str, body=None, headers: dict | None = None, raw: bytes | None = None):
    data = raw if raw is not None else None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(  # noqa: S310 - the base URL is given by the operator
        BASE + path, data, {"Content-Type": "application/json", **(headers or {})}, method=method
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as response:  # noqa: S310  # nosec B310
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


def status_for_size(path: str, size: int, headers: dict) -> int:
    """Announce a body of this size: a server that refuses it answers without reading it.

    Some hosts take the whole body before they answer, so it is then really sent.
    """
    url = urllib.parse.urlsplit(BASE)
    kind = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    for body, patience in ((None, 20), (b"x" * size, 180)):
        connection = kind(url.netloc, timeout=patience)
        try:
            connection.putrequest("POST", path)
            for name, value in (headers | {"Content-Length": str(size)}).items():
                connection.putheader(name, value)
            connection.endheaders(body)
            return connection.getresponse().status
        except TimeoutError:
            if body:
                raise
        finally:
            connection.close()


def check(name: str, passed: bool) -> None:
    print(("ok    " if passed else "FAIL  ") + name)
    if not passed:
        sys.exit(1)


check("health check", request("GET", "/healthz")[0] == 200)

status, headers, page = request("GET", "/about")  # a client-side route
check("the web app is served, including deep links", status == 200 and b'id="root"' in page)


def first(pattern: str, path: str) -> str:
    """The first match in a page or script: the build gives its files new names every time."""
    found = re.search(pattern, request("GET", path)[2].decode()) if path else None
    return found[0] if found else ""


entry = first(r"/assets/index-[\w-]+\.js", "/")
lazy = first(r"PatientFile-[\w-]+\.js", entry)
kind = request("GET", f"/assets/{lazy}")[1].get("Content-Type", "") if lazy else ""
check("pages loaded on demand are served as scripts", "javascript" in kind)
policy = headers.get("Content-Security-Policy", "")
check("content security policy", "script-src 'self' 'wasm-unsafe-eval';" in policy)
sniffing = headers["X-Content-Type-Options"]
check("no framing, no sniffing", headers["X-Frame-Options"] == "DENY" and sniffing == "nosniff")
check("server version is hidden", not any(c.isdigit() for c in headers.get("Server", "")))
check("metrics are not public", b"http_requests_total" not in request("GET", "/metrics")[2])
kind = request("GET", "/ocr/worker.min.js")[1].get("Content-Type", "")
check("the text reader is served as a script", "javascript" in kind)

models = json.loads(request("GET", "/api/v1/models")[2])
check("the models are installed", {"breast", "skin"} <= set(models) and "sha256" not in models["breast"])
check("the withdrawn brain check is not offered", "brain" not in models)
check("the catalogue of cancers is public", len(json.loads(request("GET", "/api/v1/cancers")[2])) >= 100)

picture = request("GET", "/examples/breast.png")[2]
png = {"Content-Type": "image/png"}
check("the worklist needs a session", request("GET", "/api/v1/cases")[0] == 401)
check(
    "analysing needs a session", request("POST", "/api/v1/analyse/breast", headers=png, raw=picture)[0] == 401
)

credentials = {"username": "admin", "password": PASSWORD}
status, headers, body = request("POST", "/api/v1/auth/login", credentials)
check("sign in", status == 200)
cookie = headers.get("Set-Cookie", "").lower()
check(
    "refresh cookie is locked down", all(flag in cookie for flag in ("httponly", "secure", "samesite=strict"))
)
auth = {"Authorization": f"Bearer {json.loads(body)['access_token']}"}

status, headers, body = request("POST", "/api/v1/analyse/breast", headers=auth | png, raw=picture)
found = json.loads(body)
check("the breast model answers", status == 200 and found["answer"] in ("benign", "malignant", "unsure"))
check("nothing about a patient may be cached", headers.get("Cache-Control") == "no-store")
jpeg = {"Content-Type": "image/jpeg"}
scan = request("GET", "/examples/brain.jpg")[2]
status = request("POST", "/api/v1/analyse/brain", headers=auth | jpeg, raw=scan)[0]
check("the withdrawn check says it is not there", status == 503)
status, _, body = request("POST", "/api/v1/analyse/breast", headers=auth | jpeg, raw=scan)
stray = json.loads(body)
check(
    "a brain scan is turned away and no check is offered for it",
    status == 200 and (stray["answer"], stray.get("looks_like")) == ("other_kind", None),
)
spot = request("GET", "/examples/skin.jpg")[2]
status, _, body = request("POST", "/api/v1/analyse/skin", headers=auth | jpeg, raw=spot)
check("the skin model answers", status == 200 and "answer" in json.loads(body))
status, _, body = request("POST", "/api/v1/analyse/skin", headers=auth | png, raw=picture)  # a breast one
stray = json.loads(body)
check(
    "a picture sent to the wrong check is turned away and offered to the right one",
    status == 200 and (stray["answer"], stray.get("looks_like")) == ("other_kind", "breast"),
)
status, _, body = request("POST", "/api/v1/analyse/breast", headers=auth | png, raw=b"not a picture")
check("what is not a picture is refused in words", 400 <= status < 500 and "message" in json.loads(body))

patient = {"type": "BRCA", "age": 55, "sex": "female", "stage": "II"}
status, _, body = request("POST", "/api/v1/outlook", patient, auth)
check("survival in patients like this one", status == 200 and json.loads(body)["OS"]["survival"])

status, _, body = request("POST", "/api/v1/auth/keys", {"name": "smoke", "password": PASSWORD}, auth)
check("a key for software is made", status == 201)
key = json.loads(body)
machine = {"Authorization": f"Bearer {key['key']}"}
status = request("POST", "/api/v1/analyse/breast", headers=machine | png, raw=picture)[0]
check("the key may analyse", status == 200)
check("and nothing else", request("GET", "/api/v1/cases", headers=machine)[0] == 403)
check("the key is withdrawn", request("DELETE", f"/api/v1/auth/keys/{key['id']}", headers=auth)[0] == 204)
status = request("POST", "/api/v1/analyse/breast", headers=machine | png, raw=picture)[0]
check("and stops working", status == 401)

title = f"Smoke {secrets.token_hex(4)}"
forged = {"title": title, "receipt": "a-result-nobody-gave"}
check("a made-up result is not kept", request("POST", "/api/v1/cases", forged, auth)[0] == 422)
status, _, body = request("POST", "/api/v1/cases", {"title": title, "receipt": found["receipt"]}, auth)
check("a case is kept", status == 201)
kept = json.loads(body)["id"]
for _ in range(10):  # spread requests over the replicas
    listed = request("GET", "/api/v1/cases", headers=auth)[2]
    check("every replica reads the kept case", title.encode() in listed)
status, _, body = request("GET", f"/api/v1/cases/{kept}/fhir", headers=auth)
check("it exports as FHIR", status == 200 and b"resourceType" in body)
check("and it can be removed", request("DELETE", f"/api/v1/cases/{kept}", headers=auth)[0] == 204)

if json.loads(request("GET", "/api/v1/auth/options")[2])["signup"]:
    account = {"username": f"smoke-{secrets.token_hex(4)}", "password": secrets.token_urlsafe(18)}
    status, _, body = request("POST", "/api/v1/auth/register", account, CSRF)
    check("anyone can sign up", status == 201 and json.loads(body)["recovery_code"])
    mine = {"Authorization": f"Bearer {json.loads(body)['access_token']}"}
    theirs = json.loads(request("GET", "/api/v1/cases", headers=mine)[2])
    check("a new account sees nobody else's cases", theirs["total"] == 0)
    gone = request("POST", "/api/v1/auth/delete", {"password": account["password"]}, mine)[0]
    check("and can be deleted", gone == 204)

check("oversized body is refused", status_for_size("/api/v1/analyse/breast", 7_000_000, auth | png) == 413)

# A new forged address on every attempt must not reset the limit, on any replica.
attempts = [
    request(
        "POST",
        "/api/v1/auth/login",
        {"username": "admin", "password": "wrong-password"},  # nosec B105 - wrong on purpose
        {"X-Forwarded-For": f"203.0.113.{n}"},
    )[0]
    for n in range(12)
]
check("password guessing is rate limited", 429 in attempts)
print("all checks passed")
