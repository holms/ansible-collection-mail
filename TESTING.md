# Testing

Every role in this collection is tested with Molecule against real systemd
containers on Debian 12/13, Ubuntu 24.04, Rocky Linux 9/10 and Fedora 42 —
the same matrix CI runs. The tests are behavioral, not presence checks:
mail is really sent, signed, delivered, and authenticated against.

## Running locally

```bash
# one platform, one scenario
MOLECULE_PLATFORM=molecule-debian13 molecule test -s dovecot
MOLECULE_PLATFORM=molecule-rockylinux9 molecule test -s postfix

# iterate without destroy/create cycles
molecule converge -s dovecot   # build + apply roles
molecule verify -s dovecot     # run assertions against the live container
molecule destroy -s dovecot
```

Scenarios live in `extensions/molecule/<scenario>/` and symlink the repo
root into `.collections`, so tests always exercise the working tree rather
than an installed Galaxy release.

### Podman machine memory

Two parallel full-stack runs (postfix + dovecot + opendkim + systemd each)
OOM a 4 GB podman machine — containers die mid-run with Ansible reporting
`UNREACHABLE` / "Failed to create temporary directory". Run scenarios
serially, or raise the machine's memory.

### Do not overlap manual steps with a running test

`molecule test` ends with `destroy`. If you run `molecule converge` for the
same platform while a test is in flight, the destroy phase removes the
container underneath your run — failures look like random "container not
found" noise.

### Keep the machine otherwise idle during test runs

Parallel heavy podman work (image pulls, builds) starves the VM. A
listmonk campaign once "finished" having sent nothing while three image
pulls ran alongside the test: rspamd scans take seconds even unloaded
(~4 s for the first message, then milliseconds), and under contention the
SMTP transactions fail often enough that listmonk exhausts its retries.
The failure then surfaces minutes later as a missing Maildir, far from
the cause — the e2e driver now asserts the campaign actually sent copies.
Pull images first, then test serially with nothing else running.

### Debian 12 redis needs a sandbox relaxation locally

The redis unit on debian12 sandboxes with `PrivateUsers=true`, and
systemd 252 cannot over-mount the /proc entries podman already masks in
the container — the unit dies at spawn with `status=226/NAMESPACE` on the
macOS podman machine. The newer platforms cope (their newer systemd
degrades gracefully) and x86_64 CI is unaffected, so the scenario prepare installs
a `PrivateUsers=false` drop-in on debian12 only — the production unit
keeps its full sandbox.

## Dovecot auth penalty — why negative tests run LAST

Dovecot tracks failed logins per source IP (anvil penalty). Consequences,
measured in the test containers:

- each failure response itself is delayed ~2 s (`auth_failure_delay`)
- accumulated penalty delays *all* later authentication from that IP —
  even successful logins — by seconds (penalty 2 measured ≈4 s extra)
- successes reduce the penalty; it also decays over time (roughly a minute)

This is desirable production behavior (it is the built-in brute-force
slowdown, and postfix SASL auth goes through the same dovecot auth). But in
a test suite that intentionally performs bad logins, any positive auth probe
running *after* a negative one will flake against its timeouts. Therefore:

1. All positive authentication tests run first, at penalty 0.
2. Negative tests (bad password, locked accounts) run last and use
   blocking reads with generous timeouts (30 s) instead of fixed `sleep`
   gaps — the response always arrives eventually, sleeps are a race.

Check the current penalty state in a live container with `doveadm penalty`.

Note: postfix-level rejections (e.g. plaintext auth refused by
`smtpd_tls_auth_only`) never reach dovecot and do not generate penalty.

## Probe pitfalls already burned into the suite

- **`openssl s_client` output is vacuous for TLS verification.** It prints
  TLS-version-looking text in its own chatter even when the handshake
  fails. A STARTTLS probe must assert on something that only exists after
  a successful negotiation — use swaks output, or check for concrete
  post-handshake protocol behavior.
- **`swaks --quit-after STARTTLS` exits nonzero even when TLS succeeded**,
  because it then reports the closed connection. Assert on swaks' stdout
  (`TLS started with cipher...`), not its exit code.
- **`socket.makefile("rb")` is read-only.** Writing STARTTLS through it
  raises immediately. Write with `socket.sendall`, read through the file.
- **ManageSieve re-issues capabilities after STARTTLS** (RFC 5804 MUST).
  The post-TLS greeting must be consumed before interpreting the next
  response as an AUTHENTICATE reply.
- **`ls path1/* path2/*` fails when only one glob matches**, even if the
  file you need is there. Dovecot 2.3 and 2.4 place delivered INBOX mail
  differently (`mail/new` vs `mail/.INBOX/new`) — probe both layouts in a
  way that tolerates one of them missing.
- **systemd wrapper services misreport state.** Debian's `postfix.service`
  exits after spawning the real instance; `service_facts` can show it
  stopped while postfix is healthy. Probe ports/protocols, not unit state.
- **EL9 swaks cannot guess a HELO in containers** (no FQDN hostname) —
  pass `--helo` explicitly or output is empty.
- **`pipefail` is bash-only** — every shell task using pipes must set
  `executable: /bin/bash` or it silently no-ops under dash.
- **Shell state never persists across ansible tasks** — a variable set in
  one shell task is empty in the next (`grep: : No such file or directory`
  when `$f` held a mail path in the previous task). Pass values through
  registered facts or command arguments, never the shell environment.
  And mail files are MIME-encoded with folded headers — extract URLs or
  header values with a real parser (python's `email` module), not a grep
  over the raw text.

## Platform quirks the roles already encode

- sudo's PAM account stack is broken in rootless-podman CI containers on
  EL9 — `become`/`become_user` dies with "Authentication service cannot
  retrieve authentication info" before the command even runs, while the
  same tasks pass on EL10, Fedora and the Debian family. The listmonk
  role drops privileges with direct `runuser` instead, which is what
  postgresql-setup itself uses in exactly these containers.
- Debian's opendkim unit ships `Type=forking` with a pid-file race — the
  role installs a `Type=simple` foreground drop-in.
- EPEL9 has no `opendkim-genkey` — keys are generated with openssl on all
  platforms instead.
- EL10 splits postfix map types into subpackages and dropped hash maps —
  the RedHat family uses `lmdb`.
- Postfix 3.5 (EL9) rejects `>=TLSv1.2` protocol syntax and *silently
  disables TLS* — server and client both use exclusion syntax
  (`!SSLv2, !SSLv3, !TLSv1, !TLSv1.1`).
- Debian's dovecot ships a `protocol lmtp` override that strips the domain
  from usernames (`%{user | username | lower}`) — correct for system
  users, fatal for virtual ones. The role overrides it.
- Debian's default `mail_inbox_path` points at system mbox and must be
  overridden for virtual mailboxes.
- Pigeonhole 2.4.1 breaks on explicit `sieve_script` storage blocks
  (`t_readlink() on active sieve symlink '(null)'`) — the role relies on
  built-in defaults on 2.4.

## CI

`.github/workflows/ci.yml` runs lint, a minimum-ansible-core job, and both
scenarios across all six platforms. Merging requires the full matrix.

## rspamd (phase 3 findings, validated on 4.3.1)

- **rspamd 4.x ships `use = []` in milter_headers** — no header routines are
  enabled upstream. Every routine must be listed explicitly or no scan
  headers are ever added. Routine names live in
  /usr/share/rspamd/plugins/milter_headers.lua (`routines['...']`).
- **`skip_local` defaults true**: scan headers are suppressed for mail from
  local IPs unless the routine is whitelisted in `local_headers`. All
  containerised test injection is local — without the whitelist, scans
  happen (visible in rspamd.log) but headers never appear.
- **Flagged spam carries `X-Spam: Yes` (capital) plus `Deliver-To: Junk`**
  — the 4.x spam-header routine emits both. Sieve `:is` comparisons use the
  i;ascii-casemap comparator (case-insensitive ASCII) so filing works either
  way, but regex assertions in verify playbooks ARE case-sensitive.
- **`X-Spam: yes` comes from the `spam-header` routine** and only fires at
  the add_header action or above. `X-Spamd-Result`/`X-Spam-Status` are
  separate routines.
- **GTUBE force-rejects**: the pre-result is a forced action — raising the
  reject threshold does NOT convert it to add_header. Test the junk-filing
  path with structurally spam-shaped mail instead.
- **swaks artifact**: passing `--header "Message-ID: ..."` duplicates the
  Message-ID swaks generates itself → MULTIPLE_UNIQUE_HEADERS(+4.9). Use
  python smtplib for deterministic crafted messages.
- Controller auth: **the `Password` header works; basic auth does not**.
  Stock config ships `secure_ip = 127.0.0.1` so localhost bypasses auth
  entirely — probes must go over a non-loopback interface to test auth.
- `rspamadm configdump worker-controller` reports NOT FOUND even when the
  worker runs fine — don't trust it as a health signal.
- Dovecot 2.4 global sieve scripts: `sieve_script` block with
  `sieve_script_type = default` + `path`; the script MUST be pre-compiled
  with `sievec` or every delivery logs a permission error (vmail can't
  write to /etc/dovecot/sieve) — filing still works, but the error noise
  and per-delivery compile cost are real.

- **The rpm-stable gpg.key is stale**: it serves the original 2015 key whose
  self-certifications are SHA1, which EL10 crypto policy refuses to import
  ("No binding signature ... SHA1 is not considered secure"). The
  apt-stable keyring serves the SAME key id with modern self-signatures and
  imports cleanly — use it for the yum repo gpgkey. Upstream fixed this for
  apt in Feb 2026 (rspamd/rspamd#5889) but never updated the rpm file.
- **ansible creates/removes is a module-level pseudo-skip**: the module
  executes and exits early, so `changed_when` still applies — a blanket
  `changed_when: true` breaks idempotence even though the skip "worked".
  Gate with `when:` + stat instead (a real skip).

## Roundcube

- **Roundcube 1.7 moved the web root to `public_html/`** — pointing nginx at
  the installation root serves only an error page telling you to fix the
  docroot. The installation tree itself must stay out of the docroot.
- **Do not run `bin/initdb.sh` at all on roundcube 1.7** — the db layer
  auto-creates the schema on first connect, including from initdb itself, so
  the explicit creation always loses the race and fails with "table users
  already exists". Auto-bootstrap is the only working path; it also creates
  the sqlite file as the web user, so no ownership fixups are needed. The
  bare invocation additionally fails with "schema directory not specified"
  (it requires `--dir=SQL`) — irrelevant once you stop calling it.
- **Login flow probe**: GET `/` for the CSRF `_token` (cookie jar required),
  POST `_action=login` to `/?_task=login`. Success redirects with 302;
  failure returns 401. The successful login is a full end-to-end proof of
  the web server, php-fpm, roundcube config and IMAP auth against dovecot.
- **EL9 php module streams**: roundcube 1.7 requires PHP >= 8.1 but EL9's
  default stream is 8.0 — the role enables `php:8.3` first. `dnf module
  enable` is not idempotent on its own; check `dnf module list php
  --enabled` before running it.

## listmonk

- **`PUT /api/settings` is a full replacement** — a partial payload silently
  wipes every key you didn't include (including `app.lang`, which then
  crashes the binary at startup with `panic: invalid value: app.lang=`).
  Always GET-merge-PUT.
- **Campaigns snapshot `from_email` at creation** from whatever the default
  is — set it explicitly in the campaign payload or the mail goes out as
  `noreply@listmonk.yoursite.com` and rspamd can't sign it (no key for
  yoursite.com — visible as `cannot stat key file` in the rspamd log).
- **Bounce parsing works off `X-Listmonk-Subscriber`/`X-Listmonk-Campaign`
  headers**, not the recipient address — a bounce without them logs
  `bounced subscriber ( / ) not found`. Real remote bounces return the
  original message content so this works in production; test injections
  must embed the headers explicitly (query UUIDs via the API).
- **Bounce classification needs both** an SMTP status (`Status: 5.1.1`) and
  hard-bounce keywords (`user unknown`, `does not exist`) — the regexes are
  in `internal/bounce/mailbox/pop.go`.
- **Scan interval minimum is 1 minute** — the settings API rejects smaller
  values, so bounce-loop tests need ~90s of retry budget.
- **The release binaries are architecture-specific** — molecule containers
  on Apple Silicon are aarch64 and the amd64 binary segfaults (not "exec
  format error" — an actual segfault under the emulation layer). Pin
  sha256 for both architectures.
- **Port 9000 is taken in the integrated stack** — roundcube's php-fpm
  upstream owns it; listmonk defaults there and must move to 9001.
- **listmonk's `--install` env-var provisioning**: `LISTMONK_ADMIN_USER`/
  `PASSWORD`/`API_USER` create the superadmin and API user; the API token
  prints to stderr as `export LISTMONK_ADMIN_API_TOKEN="..."`. Extract it
  in shell at install time — jinja regex capture-group semantics inside
  yaml double-quoted scalars are an escaping minefield.
- **Postgres peer auth over the unix socket is uniform** across Debian/EL/
  Fedora: `/var/run/postgresql`, `local all all peer` everywhere — the app
  user IS the db user, no password exists. lib/pq accepts the socket
  directory as `host`.
- **A shell block's exit status is its last command's** — a failing
  `listmonk --install` was invisible for weeks because the token-extraction
  grep after it succeeded. Every multi-command shell task needs
  `set -e -o pipefail`, not just pipefail.
- **The listmonk schema requires pgcrypto** — on EL that ships in
  `postgresql-contrib` (Debian bundles it into the main package). Without
  it `--install` dies mid-migration with `pq: could not open extension
  control file "/usr/share/pgsql/extension/pgcrypto.control"` (stderr
  only), leaves a partial schema, and the service then crash-loops with
  `the database does not appear to be setup` while every probe looks
  healthy.
- **`--install` wipes existing tables** — a re-run is destructive.
  listmonk ships `--idempotent` to skip an existing schema; use it as a
  second line of defence behind the table-presence guard.
- **`postgresql-setup` cannot bootstrap Fedora in a container** — it
  re-execs as the postgres user and resolves PGDATA through `systemctl
  show`, and unprivileged systemctl has no dbus system bus in containers.
  Direct `initdb --pgdata=/var/lib/pgsql/data --auth=ident` as the
  postgres user is exactly what postgresql-setup performs, identical
  across EL9/EL10/Fedora.
- **Guard probe `.stdout` access in when-clauses** with `| default('')` —
  CI (ansible-core 2.18, python 3.13) once threw `object of type 'dict'
  has no attribute 'stdout'` evaluating the psql probes on rockylinux9,
  never reproduced locally on 2.22. Cheap insurance against templating
  changes in either direction.
