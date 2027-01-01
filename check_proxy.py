"""Run only against disposable loopback Compose services."""
import secrets
import sys
import httpx

port = int(sys.argv[1])
assert port in (3000, 3001)
creds = {"email": secrets.token_hex(8) + "@example.org", "password": secrets.token_urlsafe(24)}
with httpx.Client(base_url=f"http://127.0.0.1:{port}/api/", timeout=20) as c:
    assert c.get("health").json()["database"] == "connected"
    c.post("auth/register", json={**creds, "name": "Test account"}).raise_for_status()
    token = c.post("auth/login", json=creds).raise_for_status().json()["access_token"]
    c.headers["Authorization"] = "Bearer " + token
    session = c.post("sessions").raise_for_status().json()["id"]
    c.get(f"sessions/{session}/history").raise_for_status()
    ticket = c.post("tickets/create", params={"session_id": session, "subject": "Workflow test"})
    assert ticket.raise_for_status().json()["status"] == "open"
    del c.headers["Authorization"]
    assert c.get("sessions").status_code in (401, 403)
