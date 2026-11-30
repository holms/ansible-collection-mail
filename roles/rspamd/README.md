# holms.mail.rspamd

Spam filtering, DKIM signing and mail-policy enforcement for the
`holms.mail` platform, integrated with postfix through the milter protocol.

Part of the [holms.mail](https://galaxy.ansible.com/ui/repo/published/holms/mail/)
collection. Tested on Debian 12/13, Ubuntu 24.04 and Rocky Linux 9/10 with
rspamd 4.x from the official upstream repositories.

**Fedora is not supported**: rspamd publishes no Fedora package and the EL
binaries require OpenSSL symbols Fedora does not ship. The postfix and
dovecot roles retain full Fedora support.

## What it does

- Installs rspamd 4.x from the official upstream repository (distro packages
  are ancient or nonexistent) plus redis for state storage
- Runs the proxy worker in self-scan mode on `localhost:11332` and wires it
  into postfix as the smtpd milter — spam scoring, greylisting, ratelimits
  and DKIM signing all happen in one pass
- Signs outbound mail with the DKIM keys managed by the postfix role
  (`postfix_dkim_signer: rspamd`) — keys are generated once and shared
  between signers, so switching back to opendkim needs no DNS changes
- Adds scan result headers to all mail, including host-originated mail
- Enforces metric actions: reject at SMTP time above the reject threshold,
  flag with `X-Spam: yes` between flag and reject (the dovecot role's sieve
  rule files flagged mail into Junk)
- Optional controller web UI on port 11334 with convergent password handling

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
```

Role order matters: postfix first (DKIM keys and user database), then
dovecot, then rspamd.

## Key variables

| Variable | Default | Purpose |
|---|---|---|
| `rspamd_controller_enable` | `true` | Run the controller web UI on 11334 |
| `rspamd_controller_password` | — | Controller password (vault it); required when the controller is enabled |
| `rspamd_actions` | `{reject: 15, add_header: 6}` | Metric action thresholds |
| `rspamd_redis_servers` | `127.0.0.1` | redis for greylist/ratelimit/bayes |
| `rspamd_greylist_enable` | `true` | Greylist unknown triplets |
| `rspamd_ratelimit_enable` | `true` | Per-IP/sender/user ratelimits |
| `rspamd_antivirus_enable` | `true` | clamav hook when the daemon is present |

See `defaults/main.yml` for the full list.

## Operational notes

- **Controller auth**: use the `Password` header — HTTP basic auth is not
  supported by rspamd. The stock configuration bypasses authentication for
  localhost connections (`secure_ip`); remote access always requires the
  password.
- **Password convergence**: `rspamadm pw` salts randomly, so the role keeps
  a sha256 of the configured plaintext in `/etc/rspamd/.controller-pw.sha256`
  and only re-hashes when the password changes. Both state files are
  root-only.
- **Bayes autolearn** runs at stock thresholds (spam ≥ 6, ham ≤ −0.5); no
  manual training is needed for typical traffic volumes.
