# Changelog

## v1.4.0 — 2026-12-01

### Added — `holms.mail.listmonk` (new role) + end-to-end scenario

- listmonk 6.2.0 newsletter management — campaigns, lists, templates,
  subscriber imports, one-click unsubscribe — from the pinned,
  sha256-verified release binary (per architecture: aarch64 and x86_64)
- PostgreSQL from distro packages with peer authentication over the unix
  socket — the listmonk system user IS the database user, so no database
  password exists anywhere to manage or leak
- Super admin and automation API users provisioned at install time; the
  API token persists mode-0600 for external automation
- Listens on localhost:9001 — the roundcube role's php-fpm upstream owns
  9000 in the integrated stack; production exposure belongs to the reverse
  proxy
- The end-to-end molecule scenario converges all five roles and proves
  the whole collection in one flow: a real campaign travels
  listmonk → postfix → rspamd (DKIM-signed and scanned) → dovecot, carries
  working unsubscribe links, and a bounce injected into the scanned
  mailbox gets the subscriber blocklisted — the list-hygiene loop the
  collection exists for

## v1.3.0 — 2026-11-30

### Added — `holms.mail.roundcube` (new role)

- Roundcube webmail 1.7.x installed from the official complete release
  tarball with pinned sha256 — no composer step, no distro package
  archaeology
- nginx + php-fpm on a uniform tcp upstream across all platforms; EL9
  switches to the php:8.3 module stream since roundcube 1.7 requires
  PHP >= 8.1 and EL9's default is 8.0
- TLS reuses the postfix role's certificate — webmail lives on the same
  hostname; HTTP redirects to HTTPS while the ACME webroot stays reachable
  so certificate renewals keep working (the balancer pattern)
- SQLite database by default — webmail preferences need no extra services;
  any PDO DSN can be configured instead
- IMAP login against the local dovecot (the same virtual user database as
  everything else), SMTP submission on localhost:587 with the user's own
  credentials, managesieve plugin wired to the dovecot role's sieve server
  so users manage their filter rules through the web UI
- Fedora is supported here even though the rspamd role excludes it — the
  roundcube scenario skips rspamd on Fedora and tests the remaining stack

## v1.2.0 — 2026-11-30

### Added — `holms.mail.rspamd` (new role)

- Spam filtering and DKIM signing through the milter protocol, integrated
  with the postfix role via `postfix_dkim_signer: rspamd` — signing keys are
  managed once by the postfix role and shared with whichever signer is
  selected
- Official rspamd 4.x upstream repositories (apt and rpm) — distro packages
  are too old (Debian 12 ships 3.4) or nonexistent (nothing in EPEL or
  Fedora). Fedora is therefore unsupported by this role; postfix and
  dovecot keep full Fedora support
- redis for greylisting, ratelimit and bayes storage (EPEL/CRB wired
  transactionally on EL, same pattern as the postfix role)
- Proxy worker in self-scan mode on localhost:11332, postfix smtpd_milters
  wired automatically
- DKIM signing reusing the postfix role's openssl keys, validated
  end-to-end in molecule with dkimpy cryptographic verification
- Configurable metric action thresholds (`rspamd_actions`): reject at 15,
  flag at 6 by default; flagged mail carries `X-Spam: yes` and the dovecot
  sieve rule files it into Junk
- Controller web UI on port 11334 with convergent password handling —
  `rspamadm pw` salts randomly, so the role persists a sha256 of the
  vault plaintext plus the generated hash and only re-hashes when the
  password actually changes
- Greylisting, ratelimit (per-IP, per-sender, per-authenticated-user),
  bayes autolearn at stock thresholds, antivirus hook for clamav when
  present
- Extended scan headers on all mail including host-originated: rspamd 4.x
  ships `use = []` upstream (no routines enabled at all) and `skip_local`
  suppresses headers for local IPs — both are configured explicitly

### Fixed — `holms.mail.dovecot`

- The global spam-to-Junk sieve rule is now active on dovecot 2.4 as well:
  pigeonhole 2.4 requires named `sieve_script` blocks (validated
  empirically) and global scripts must be pre-compiled with `sievec` since
  the vmail user cannot write compiled binaries into the config directory

### Notes

- The rspamd controller's stock configuration bypasses authentication for
  localhost (`secure_ip`); remote access requires the configured password,
  sent as the `Password` header — HTTP basic auth is not supported by
  rspamd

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
