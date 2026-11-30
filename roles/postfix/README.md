# holms.mail.postfix

Postfix bulk MTA with DKIM signing, deliverability tooling and per-provider
throttling — built to meet the 2024+ Gmail/Yahoo/Microsoft bulk sender
requirements out of the box.

Part of the [holms.mail](https://github.com/holms/ansible-collection-mail)
collection. See the collection README for the full documentation, DNS guide
and firewall integration notes.

## Features

- Idempotent templated `main.cf`/`master.cf` (no `postconf` shell loops)
- Submission on 587 (STARTTLS) and 465 (implicit TLS); TLS-only
  authentication; anonymous relaying impossible
- TLS certificates: self-signed, provided files, or Let's Encrypt via
  certbot with renewal timers and deploy hooks
- DKIM signing with OpenDKIM (RSA-2048, multiple domains, selector rotation)
- Ready-to-paste DNS report (SPF/DKIM/DMARC/MX/PTR) written to
  `/etc/postfix/dns-records.txt`, fetched to the controller, and optionally
  verified live against published DNS
- Per-provider delivery lanes (Gmail, Outlook, Yahoo/AOL, iCloud) with
  tuned concurrency, rate and recipient limits
- Multiple sending IPs selectable by sender domain
- VERP bounce handling with a local `bounces@` Maildir mailbox
- Header privacy: internal client IPs stripped from submission `Received`
  headers
- firewalld integration; SELinux-safe certificate handling on EL

## Usage

```yaml
- hosts: mailserver
  roles:
    - role: holms.mail.postfix
      postfix_hostname: mx.example.com
      postfix_domain: example.com
```

Then publish the DNS records the role prints at the end of the run.

## Important variables

See `defaults/main.yml` for the full annotated list.

| Variable | Default | Purpose |
|---|---|---|
| `postfix_hostname` | `ansible_facts.fqdn` | MX hostname (HELO, banner, cert) |
| `postfix_domain` | derived | Primary sending domain |
| `postfix_tls_cert` | `selfsigned` | `selfsigned` / `letsencrypt` / `provided` |
| `postfix_dkim_signer` | `opendkim` | `opendkim` / `rspamd` / `none` — `rspamd` points the milter at the rspamd proxy and leaves signing to the rspamd role |
| `postfix_verify_dns` | `false` | Live-check published SPF/DKIM/DMARC/PTR |
| `postfix_provider_lanes` | gmail/outlook/yahoo/icloud | Per-provider transport tuning |
| `postfix_sending_ips` | `[]` | Extra IPs for multi-IP sending |
| `postfix_bounce_domain` | `postfix_domain` | Domain receiving VERP bounces |
| `postfix_dovecot_lmtp` | `false` | Deliver virtual mailboxes through Dovecot LMTP (apply `holms.mail.dovecot`); recipients validated from `dovecot_users` |
| `postfix_certbot_email` | — | Required for `letsencrypt` |

## Platforms

Debian 12/13, Ubuntu 24.04, Rocky Linux 9/10, Fedora 42. Ansible core ≥ 2.16.

## License

MIT. Author: Roman Gorodeckij.
