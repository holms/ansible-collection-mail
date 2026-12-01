# holms.mail — complete mail platform for Ansible

![CI](https://github.com/holms/ansible-collection-mail/actions/workflows/ci.yml/badge.svg)
[![Ansible Galaxy](https://img.shields.io/badge/galaxy-holms.mail-blue)](https://galaxy.ansible.com/ui/repo/published/holms/mail)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

An Ansible collection that turns a fresh VM into a mail platform built for
**bulk sending that actually reaches the inbox** — DKIM, SPF, DMARC, TLS,
provider-aware rate limiting, bounce handling, and a ready-to-paste DNS
report — with mailbox hosting, spam filtering, webmail, and newsletter
serving arriving in later phases (see below).

This collection is the ground-up modernization of the 2014
`holms/ansible-postfix` role.

## Roles

| Role | Status | Purpose |
|---|---|---|
| `holms.mail.postfix` | **available** | Bulk-capable outbound MTA: submission 587/465, DKIM signing, provider lanes, TLS, bounces, DNS report |
| `holms.mail.dovecot` | **available** | IMAP mailbox access, LMTP delivery + SMTP authentication for virtual users, one user database |
| `holms.mail.rspamd` | stable | Spam filtering, DKIM signing, greylisting, ratelimits — rspamd 4.x upstream |
| `holms.mail.roundcube` | stable | Roundcube webmail — nginx+php-fpm, sqlite, IMAP/SMTP/managesieve on localhost |
| `holms.mail.listmonk` | stable | Newsletter campaigns, lists, one-click unsubscribe, bounce-driven list hygiene |

## Quick start — outbound mail server in 5 minutes

```bash
ansible-galaxy collection install holms.mail
```

```yaml
# playbook.yml
- hosts: mailserver
  roles:
    - role: holms.mail.postfix
      postfix_hostname: mx.example.com
      postfix_domain: example.com
```

Run it, then publish the DNS records the role prints at the end of the run
(also written to `/etc/postfix/dns-records.txt` on the server and fetched to
the controller). That's it — you have a TLS-enforced, DKIM-signing,
open-relay-tested mail server that meets the 2024+ Gmail/Yahoo bulk sender
requirements.

Send mail from applications on the same machine by injecting locally
(port 25 on loopback or the `sendmail` binary). For remote authenticated
submission and mailboxes, add the dovecot role below.

## Quick start — full mail server with mailboxes

```yaml
# playbook.yml
- hosts: mailserver
  roles:
    - role: holms.mail.postfix
      postfix_hostname: mx.example.com
      postfix_domain: example.com
      postfix_dovecot_lmtp: true

    - role: holms.mail.dovecot
      dovecot_users:
        - name: alice@example.com
          password: "{{ vault_alice_password }}"
```

One user database now drives everything: alice logs into IMAPS on 993 and
authenticated SMTP submission on 587/465 with the same credentials, and mail
for alice@example.com is delivered by Dovecot LMTP into
`/var/vmail/example.com/alice`. Passwords belong in Ansible Vault; they are
stored as SHA512-CRYPT hashes and never logged.

## Roadmap

The collection grows one role per release; every role is tested on Debian
12/13, Ubuntu 24.04, Rocky Linux 9/10 and Fedora 42 before it ships
(the rspamd role excludes Fedora — no upstream package exists).

- ~~**v1.2 — `holms.mail.rspamd`**~~ — **shipped**: rspamd 4.x milter filtering,
  greylisting, rate limiting, bayes autolearn, DKIM signing as an
  alternative to opendkim, spam-to-Junk sieve activation including dovecot
  2.4. rspamd supports five platforms — Fedora is excluded because no
  upstream package exists for it.
- ~~**v1.3 — `holms.mail.roundcube`**~~ — **shipped**: roundcube 1.7 webmail
  on nginx+php-fpm with a sqlite database, TLS reusing the postfix
  certificate, IMAP login against the local dovecot, submission through
  localhost:587 and the managesieve plugin for user filter rules.
- ~~**v1.4 — `holms.mail.listmonk`**~~ — **shipped**: newsletter campaigns
  with one-click unsubscribe, postgres over peer-authenticated unix socket
  (no password anywhere), and the end-to-end molecule scenario that proves
  the whole stack — campaign delivery, DKIM signing, unsubscribe links and
  bounce-driven subscriber blocklisting.

After each phase the server should be a complete answer to "how do I send a
million newsletters without landing in spam": authenticated and rate-limited
outbound, filtered inbound, webmail for humans, and bounce-driven list
hygiene feeding back into the newsletter app.

## What the postfix role does

### Inbox-placement features (the reason this role exists)

- **DKIM signing** of every outgoing message with OpenDKIM (RSA-2048 by
  default, per-domain keys, multiple domains supported)
- **SPF, DKIM, DMARC, PTR records** generated for you as a ready-to-paste
  report — plus optional live verification (`postfix_verify_dns`) that the
  published records actually match before you send a million emails into
  rejections
- **TLS everywhere**: TLS 1.2+ only, authentication forbidden before TLS,
  modern cipher floors, certificates via certbot/Let's Encrypt (or
  self-signed, or your own files)
- **Reverse-hostname consistency**: warns when PTR, hostname and HELO don't
  line up — the classic spam-score killer

### Bulk-sending features

- **Per-provider delivery lanes** (`bulk_gmail`, `bulk_outlook`,
  `bulk_yahoo`, `bulk_icloud`): separate queues with per-destination
  concurrency, rate-delay and recipient limits tuned to what each provider
  tolerates, so one slow provider never clogs the rest
- **Multiple sending IPs** (optional): pin sender domains to specific IPs
  for IP warm-up or pool separation
- **VERP bounce handling** with a local `bounces@` mailbox, so each bounce
  identifies the exact recipient
- **Header privacy**: strips internal client IPs and hostnames from
  `Received` headers on the submission path
- **Backpressure tuning**: queue lifetime, backoff and concurrency
  slowdown when a provider defers mail

### Security

- Open-relay protection enforced and **tested in CI on every commit**:
  unauthenticated relaying is rejected
- TLS-only authentication (`smtpd_tls_auth_only = yes`) — plaintext
  credentials can never cross the wire
- No local system users for mail; virtual users only

## Requirements

- Ansible core ≥ 2.16
- Target: Debian 12/13, Ubuntu 24.04, Rocky Linux 9/10, Fedora 42
- Root or sudo on the target

## Important variables (postfix role)

See `roles/postfix/defaults/main.yml` for the full annotated list.

| Variable | Default | Purpose |
|---|---|---|
| `postfix_hostname` | `ansible_facts.fqdn` | MX hostname (HELO, banner, cert) — must be 3+ labels |
| `postfix_domain` | derived | Primary sending domain |
| `postfix_tls_cert` | `selfsigned` | `selfsigned` / `letsencrypt` / `provided` |
| `postfix_dkim_signer` | `opendkim` | `opendkim` / `rspamd` / `none` |
| `postfix_dkim_domains` | `[postfix_domain]` | Domains to sign, each `{domain, selector}` |
| `postfix_verify_dns` | `false` | Live-check published SPF/DKIM/DMARC/PTR and warn |
| `postfix_provider_lanes` | gmail/outlook/yahoo/icloud | Per-provider transport tuning, fully overridable |
| `postfix_sending_ips` | `[]` | Extra IPs for multi-IP sending |
| `postfix_bounce_domain` | `postfix_domain` | Domain receiving VERP bounces |
| `postfix_header_privacy` | `true` | Strip internal IPs from submission headers |
| `postfix_certbot_email` | — | Required for `letsencrypt` |

## The DNS report — the heart of deliverability

After each run the role writes `/etc/postfix/dns-records.txt` (and fetches a
copy to the controller) containing the exact records to publish:

```
# example.com — publish these DNS records
example.com.            TXT  "v=spf1 ip4:203.0.113.10 -all"
mail._domainkey.example.com. TXT  "v=DKIM1; k=rsa; p=MIIBIjANBg..."
_dmarc.example.com.     TXT  "v=DMARC1; p=none; rua=mailto:postmaster@example.com"
mx.example.com.         A    203.0.113.10
203.0.113.10 PTR        mx.example.com   (set at your hosting provider)
```

With `postfix_verify_dns: true` the role additionally queries live DNS and
warns exactly which records are missing or mismatched.

## Bulk-sending notes the role can't automate

- **IP warm-up**: a new IP blasting millions of messages day one will be
  blocked. Ramp volume over 2–4 weeks per provider.
- **Feedback loops**: register with Google Postmaster Tools, Microsoft
  SNDS/JMRP, Yahoo CFL.
- **One-click unsubscribe** (RFC 8058): required by Gmail/Yahoo for bulk
  senders — the newsletter application (listmonk role, v1.4) adds these
  headers.
- **Complaint rate** must stay under 0.3% — process bounces and
  unsubscribes promptly.
- **Outbound port 25**: many cloud providers block it by default; open a
  ticket before deploying.

## Firewall integration

The role enables firewalld rules for 25/587/465 when firewalld is active.
If you use the `holms.nftables` role, its default-drop policy wins — allow
the ports there:

```yaml
holms_nftables_allow:
  - { name: smtp, port: 25, protocol: tcp }
  - { name: submission, port: 587, protocol: tcp }
  - { name: submissions, port: 465, protocol: tcp }
```

## License

MIT — see [LICENSE](LICENSE).

## Credits

Author: Roman Gorodeckij. The 2019 smtps/465 contribution to the original
role came from Alexander Rusa.
