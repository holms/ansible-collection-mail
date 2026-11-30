# Changelog

## v1.1.1 — 2026-11-30

### Fixed — `holms.mail.dovecot`

- VERP bounces were silently discarded with `postfix_dovecot_lmtp: true`:
  postfix accepted `bounces@<domain>` from the virtual mailbox map but
  Dovecot had no such user, so LMTP rejected the delivery and the double
  bounce was dropped. The role now creates the bounces mailbox automatically
  as a locked account (`*` can never match a password comparison) whenever
  `postfix_bounce_domain` is set, and `recipient_delimiter = +` is
  configured so `bounces+user=domain@` resolves. Covered by an end-to-end
  VERP delivery test plus a negative login test for the locked account.

### Added — `holms.mail.dovecot`

- firewalld integration: imaps (993) and managesieve (4190/tcp) are opened
  when firewalld is running, controlled by `dovecot_manage_firewall`
- Molecule coverage for managesieve: greeting, STARTTLS capability and a
  real PLAIN login over TLS on port 4190

## v1.1.0 — 2026-11-30

### Added — `holms.mail.dovecot` (new role)

- IMAP mailbox server with virtual users only — no Linux accounts; passwords
  stored as SHA512-CRYPT hashes computed on the target (no controller-side
  passlib dependency), never logged
- IMAPS on 993 with mandatory TLS 1.2+; plain IMAP/STARTTLS optional, off by
  default; POP3 off by default
- LMTP delivery into Maildir under `/var/vmail/<domain>/<user>` — enable with
  `postfix_dovecot_lmtp: true` in the postfix role, which then validates
  recipients from the same user database
- SASL socket for postfix submission authentication: the same credentials
  work for IMAP and SMTP on 587/465
- Sieve server-side filtering with a default spam-to-Junk rule, ready for
  the rspamd role; managesieve for user scripts
- Drafts/Junk/Sent/Trash auto-created on first login
- Dovecot 2.3 (Debian 12, Ubuntu 24.04, EL 9/10) and 2.4 (Debian 13)
  supported — the 2.4 configuration language restructure (named passdb
  sections, mail_driver/mail_path, protocol blocks, sieve_script storage) is
  branched automatically. On 2.4 the Debian username-domain stripping for
  LMTP is overridden; the global default sieve script is currently active on
  2.3 only (pigeonhole 2.4.1 storage regression)

### Fixed — `holms.mail.postfix`

- `smtpd_tls_protocols`/`smtp_tls_protocols` used the `>=TLSv1.2` syntax,
  which requires Postfix 3.6. EL9 ships Postfix 3.5, where the invalid value
  silently disabled TLS on submission entirely (`Invalid TLS protocol list`)
  — switched to the exclusion-list syntax valid on all supported versions
- The self-signed private key was left readable only by root; it is now
  `root:postfix 0640` like provided certificates
- `master.cf` was missing the `postlogd` service, breaking direct file
  logging; the TLS session cache type now follows the platform map type
  (lmdb on EL) instead of hardcoded btree
- Molecule coverage on all six platforms with real behavior tests: SASL auth
  over submission, plaintext-auth refusal, LMTP delivery, IMAP login with
  good and bad passwords

## v1.0.0 — 2026-11-30

Complete rewrite of the 2014/2019 `ansible-postfix` role as the Ansible
collection `holms.mail`. All variable names, the SASL backend and the
supported platforms changed — this is not backwards compatible.

### Added — `holms.mail.postfix`

- Idempotent, templated Postfix configuration (no `postconf` shell loops)
- Submission on 587/STARTTLS and 465/TLS with Dovecot SASL, TLS-only
  authentication, open relay impossible
- TLS certificates: self-signed, provided, or Let's Encrypt via certbot
- DKIM signing with OpenDKIM (RSA-2048, multiple domains, selector rotation)
- DNS report with ready-to-paste SPF/DKIM/DMARC/MX/PTR records and an
  optional pre-flight DNS check (PTR, SPF, DKIM, DMARC)
- Per-provider throttling lanes for Gmail, Outlook, Yahoo/AOL and iCloud
- Multiple sending IPs selected by sender domain
- Header privacy: internal `Received` lines and `X-Originating-IP` stripped
  for submitted mail
- Virtual mailbox domains and aliases for bounce processing
- firewalld integration; SELinux-safe certificate copies on EL

Historical credit: the original 2014 role was written by Roman Gorodeckij;
Alexander Rusa contributed the smtps/465 master.cf in 2019.
