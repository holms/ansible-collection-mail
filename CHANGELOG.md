# Changelog

## v1.0.0 — unreleased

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
