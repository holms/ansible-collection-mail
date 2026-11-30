# holms.mail.dovecot

Dovecot IMAP mailbox server with virtual users, LMTP delivery from postfix
and SMTP authentication sharing one user database.

Part of the [holms.mail](https://github.com/holms/ansible-collection-mail)
collection.

## Features

- Virtual users only — no Linux accounts; passwords stored as SHA512-CRYPT
  hashes, plaintext never logged
- IMAPS on 993 (plain IMAP/STARTTLS optional, off by default)
- LMTP delivery from postfix into Maildir under `/var/vmail/<domain>/<user>`
- SASL socket for postfix submission authentication (587/465) — the same
  credentials work for IMAP and SMTP
- TLS mandatory, TLS 1.2 minimum; reuses the postfix role's certificates
- Dovecot 2.3 and 2.4 both supported (separate setting names handled
  automatically)
- VERP bounce handling: when the postfix role's `postfix_bounce_domain` is
  set, a locked `bounces@<domain>` mailbox is created automatically so
  bounced mail is never dropped at LMTP delivery; `recipient_delimiter = +`
  resolves `bounces+user=domain@` to it
- firewalld integration on RedHat-family systems
- Sieve server-side filtering with a default spam-to-Junk rule;
  Drafts/Junk/Sent/Trash auto-created
- POP3 off by default

## Usage

```yaml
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

## Important variables

| Variable | Default | Purpose |
|---|---|---|
| `dovecot_users` | `[]` | Mailbox users `[{name, password}]` — name is the full email address |
| `dovecot_tls_cert_file` | postfix cert dir | TLS certificate path |
| `dovecot_tls_key_file` | postfix cert dir | TLS key path |
| `dovecot_imap_starttls` | `false` | Also listen on 143 with STARTTLS |
| `dovecot_pop3` | `false` | Enable POP3 |
| `dovecot_sieve` | `true` | Sieve filtering + spam-to-Junk rule |
| `dovecot_manage_firewall` | `true` | Open 993/4190 in firewalld when it is running |
| `postfix_dovecot_lmtp` | `false` | (postfix role) deliver mailboxes via Dovecot LMTP |

## Platforms

Debian 12/13, Ubuntu 24.04, Rocky Linux 9/10, Fedora 42. Ansible core ≥ 2.16.

## License

MIT. Author: Roman Gorodeckij.
