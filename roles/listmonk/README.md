# holms.mail.listmonk

listmonk newsletter management — campaigns, lists, templates, subscriber
imports, one-click unsubscribe — handing mail to the local postfix and
closing the bounce-driven list-hygiene loop the collection exists for.

Part of the [holms.mail](https://galaxy.ansible.com/ui/repo/published/holms/mail/)
collection. Tested on Debian 12/13, Ubuntu 24.04, Rocky Linux 9/10 and
Fedora 42.

## What it does

- Installs the pinned, sha256-verified listmonk release binary (per
  architecture — aarch64 and x86_64) with a systemd unit
- PostgreSQL from distro packages — peer authentication over the unix
  socket means **no database password exists anywhere**: the listmonk
  system user IS the database user
- Provisions the super admin and an automation API user at install time;
  the API token is persisted to `/etc/listmonk/api-token` (mode 0600)
- Listens on localhost:9001 — port 9000 is the roundcube role's php-fpm
  upstream in the integrated stack. Production exposure of the public
  subscription endpoints belongs to the reverse proxy (holms.balancer);
  the admin UI should never be public

## The mail flow this completes

```
listmonk ──SMTP localhost:25──▶ postfix ──milter──▶ rspamd (DKIM sign + scan)
                                       │
                                       ▼
                              remote recipients ──bounce──▶ bounces@domain
                                                                │
                                       ┌────────────────────────┘
                                       ▼ POP3S scan (every minute)
                              listmonk parses X-Listmonk-* headers
                              and blocklists the subscriber
```

## Wiring bounce processing

1. Define the bounce mailbox in `dovecot_users` with a real password
   (the dovecot role's auto-created bounces user is deliberately locked)
2. Enable `dovecot_pop3: true`
3. Pass the same credentials as `listmonk_bounce_user` /
   `listmonk_bounce_password`
4. Configure the mailbox in listmonk's Settings → Bounces (or through the
   API — see the molecule scenario for a working example)

listmonk identifies bounced subscribers by the `X-Listmonk-Subscriber` /
`X-Listmonk-Campaign` headers every campaign mail carries — bounces must
return content for the parse to work, which real remote bounces do.

## Key variables

| Variable | Default | Purpose |
|---|---|---|
| `listmonk_version` | `6.2.0` | Pinned release |
| `listmonk_address` | `localhost:9001` | Web listener |
| `listmonk_admin_user` / `_password` | admin / empty | Super admin — vault the password |
| `listmonk_api_user` | `api` | Automation user; token persisted root-only |
| `listmonk_bounce_user` / `_password` | empty | POP3 bounce-scan credentials |

## Operational notes

- The API token regenerates only on fresh installs — it is part of the
  install-time provisioning, not a convergent secret
- `PUT /api/settings` replaces the entire settings object; automation must
  GET-merge-PUT, never write partial payloads
- Schema upgrades run automatically when the binary version changes
