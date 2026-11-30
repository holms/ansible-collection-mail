# holms.mail.roundcube

Roundcube webmail for the `holms.mail` platform — browser access to the
virtual mailboxes the dovecot role serves, with the managesieve plugin for
user sieve filter rules.

Part of the [holms.mail](https://galaxy.ansible.com/ui/repo/published/holms/mail/)
collection. Tested on Debian 12/13, Ubuntu 24.04, Rocky Linux 9/10 and
Fedora 42.

## What it does

- Installs roundcube from the official complete release tarball with pinned
  sha256 — no composer step, no distro package archaeology
- nginx + php-fpm on a uniform tcp upstream (`127.0.0.1:9000`) across all
  platforms; EL9 switches to the `php:8.3` module stream since roundcube 1.7
  requires PHP ≥ 8.1 and EL9's default is 8.0
- TLS reuses the postfix role's certificate — webmail lives on the same
  hostname; HTTP redirects to HTTPS while keeping the ACME webroot reachable
  so certificate renewals keep working
- SQLite database by default — webmail preferences and cache need no extra
  services; any PDO DSN can be configured instead
- IMAP login against the local dovecot (the same virtual user database as
  everything else), SMTP submission on localhost:587 with the user's own
  credentials, managesieve plugin wired to the local sieve server

## Usage

```yaml
- hosts: mail
  roles:
    - role: holms.mail.postfix
      postfix_dkim_signer: rspamd
      postfix_dovecot_lmtp: true
    - role: holms.mail.dovecot
      dovecot_users:
        - name: alice@example.com
          password: "{{ vault_alice_pw }}"
    - role: holms.mail.rspamd
      rspamd_controller_password: "{{ vault_rspamd_pw }}"
    - role: holms.mail.roundcube
```

## Key variables

| Variable | Default | Purpose |
|---|---|---|
| `roundcube_version` | `1.7.7` | Upstream release to install |
| `roundcube_sha256` | pinned | sha256 of the complete tarball — supply-chain verification |
| `roundcube_server_name` | postfix hostname | nginx vhost name |
| `roundcube_db_dsn` | sqlite | Any PDO DSN for larger installs |
| `roundcube_plugins` | archive, zipdownload, managesieve | Enabled plugins |
| `roundcube_manage_firewall` | `true` | Open http/https in firewalld |

## Operational notes

- `des_key` is generated once on the target and persisted root-only in
  `/etc/roundcube/des-key` — convergent across runs, never logged
- Peer verification for IMAP/SMTP/sieve is off by default because the
  endpoints are localhost and the certificate belongs to the public
  hostname; traffic never leaves the host
