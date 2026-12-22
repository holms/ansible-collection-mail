#!/usr/bin/env python3
"""Drive the listmonk end-to-end flow through the admin API.

Steps: configure settings (GET-merge-PUT — PUT is a full replacement),
create list + subscriber, send a campaign. The ansible-side assertions then
check delivery, unsubscribe and bounce processing.
"""
import json
import sys
import time
import urllib.request
import base64

BASE = "http://127.0.0.1:9001"


def load_token():
    with open("/etc/listmonk/api-token") as f:
        return f.read().strip()


def call(method, path, payload=None, token=None):
    req = urllib.request.Request(BASE + path, method=method)
    cred = base64.b64encode(("api:" + token).encode()).decode()
    req.add_header("Authorization", "Basic " + cred)
    body = None
    if payload is not None:
        body = json.dumps(payload).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, body, timeout=15) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        print("FAIL", method, path, e.code, e.read()[:300])
        sys.exit(1)


def step(msg):
    print("step:", msg, flush=True)


token = load_token()

# Settings: PUT replaces the whole object, so merge into the current one.
step("configure settings")
settings = call("GET", "/api/settings", token=token)["data"]
settings["app.root_url"] = "http://127.0.0.1:9001"
settings["app.from_email"] = "newsletter@example.test"
settings["bounce.enabled"] = True
settings["bounce.mailboxes"] = [{
    "uuid": "", "enabled": True, "type": "pop", "host": "localhost", "port": 995,
    "auth_protocol": "userpass", "return_path": "bounces@example.test",
    "username": "bounces@example.test", "password": "molecule-test-bounces-password",
    "tls_enabled": True, "tls_skip_verify": True, "scan_interval": "1m",
}]
settings["smtp"] = [{
    "name": "local", "uuid": "", "enabled": True, "host": "localhost",
    "hello_hostname": "", "port": 25, "auth_protocol": "none", "username": "",
    "password": "", "email_headers": [], "max_conns": 10, "max_msg_retries": 2,
    "msg_retry_delay": "10ms", "idle_timeout": "15s", "wait_timeout": "5s",
    "tls_type": "none", "tls_skip_verify": False, "from_addresses": [],
}]
call("PUT", "/api/settings", settings, token)

step("create list")
lst = call("POST", "/api/lists", {"name": "Newsletter", "type": "public", "optin": "single"}, token)
list_id = lst["data"]["id"]
print("list id:", list_id)

step("create subscribers")
for email, name in [("alice@example.test", "Alice"), ("gone@example.test", "Gone")]:
    call("POST", "/api/subscribers", {
        "email": email, "name": name, "status": "enabled",
        "lists": [list_id], "preconfirm_subscriptions": True,
    }, token)

step("create campaign")
camp = call("POST", "/api/campaigns", {
    "name": "e2e-test", "subject": "Molecule end-to-end campaign",
    "from_email": "newsletter@example.test",
    "lists": [list_id], "type": "regular", "content_type": "plain",
    "body": "Hello {{ .Subscriber.Name }}, this is the end-to-end test.",
    "messenger": "email",
}, token)
camp_id = camp["data"]["id"]
print("campaign id:", camp_id)

step("start campaign")
call("PUT", "/api/campaigns/%d/status" % camp_id, {"status": "running"}, token)

step("waiting for campaign to finish")
for _ in range(30):
    c = call("GET", "/api/campaigns/%d" % camp_id, token=token)["data"]
    if c["status"] in ("finished", "cancelled"):
        print("campaign status:", c["status"], "sent:", c.get("sent"))
        break
    time.sleep(2)
else:
    print("FAIL campaign never finished")
    sys.exit(1)

# gone@ is rejected at RCPT time by design (the bounce test needs a
# nonexistent recipient), so exactly one copy — alice's — must send. A
# campaign that "finishes" with nothing sent otherwise passes silently and
# the failure surfaces much later as a missing Maildir delivery.
if c["status"] != "finished" or not c.get("sent"):
    print("FAIL no copy of the campaign was sent — check the listmonk log")
    sys.exit(1)

print("E2E-FLOW-OK")
