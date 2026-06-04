# claude-code-mailbot

Drive a running **Claude Code** session by **email**: send a task to your own
Gmail from anywhere, and the session picks it up, does the work on your local
machine, and emails you back the result.

It's a tiny, pure-Python loop — no framework, no server, no model tokens spent
while idle. A background poller watches your inbox and only wakes Claude Code
when a *real* command email arrives.

```
[you, on the go]  --email-->  your Gmail INBOX
                                    |
                  (poll.py checks every ~15s, pure python, 0 tokens)
                                    |
                       new command mail detected
                                    |
              Claude Code reads it -> does the work locally -> replies
                                    |
        send.py (msmtp)  --email-->  your phone
```

## Why this exists

I wanted to keep tasking my local Claude Code session while away from the desk.
The local machine had `msmtp` + a Gmail App Password configured for *sending*,
and it turns out the same App Password works for *receiving* over IMAP — so the
whole thing fell out of pieces already on disk. It was a fun build.

> **Heads up — there's a native alternative.** Claude Code ships a
> **Remote Control** feature (`/remote-control` in a session → scan a QR code)
> that connects your local session to the Claude mobile app / `claude.ai/code`
> in real time, authenticated by your Claude account. For "talk to my session
> from my phone," that's simpler and more secure than email. This project is for
> the niche cases Remote Control doesn't cover: pure-email *fire-and-forget*,
> environments where you can only send mail, or email-triggered automation.

## How it works

| File | Role |
|------|------|
| `poll.py` | Long-running poller for the Claude Code **Monitor** tool. Every ~15s it checks INBOX for new mail (UID > baseline) from an allow-listed sender carrying the secret tag, and prints one `MAILBOT_NEW uid=...` line per command. Pure python — costs no model tokens. |
| `fetch.py <uid> [--mark]` | Print one email's headers + plain-text body; optionally mark it read. |
| `send.py --to --subject [--body-file]` | Send a reply via `msmtp`. Adds an `X-Mailbot` header so the poller ignores our own replies (no self-trigger loop). |
| `mailbot_lib.py` | Shared helpers (creds, IMAP connect, body extraction, the allow-list and secret-tag config). |

State lives in `~/.mailbot/state.json` (last processed UID) so the poller never
re-notifies the same mail across restarts.

## Security model

This lets an external channel (email) trigger work on your machine, so it is
guarded on three levels:

1. **Sender allow-list** — only mail `FROM` an address in `ALLOWED`
   (`mailbot_lib.py`) is ever treated as a command.
2. **Secret subject tag** — the Subject must contain a secret token stored in
   `~/.mailbot/secret` (chmod 600). Defends against `From:` spoofing, since an
   attacker would also need the token. Put it once in a new thread's subject;
   replies inherit it automatically.
3. **Confirm-before-danger (operating rule)** — instruct the handling agent to
   email you for confirmation before any irreversible/outbound/costly action
   (deletions, spend, submissions) and proceed only on an approving reply.

> Email `From:` is forgeable. The secret tag is what actually gates triggering.
> Treat this as "convenient remote control of my own machine," not a hardened
> public service.

## Prerequisites

- **msmtp** configured for Gmail at `~/.msmtprc` (used for *sending*; the IMAP
  side reuses the same `user`/`password`). Example:
  ```
  defaults
  auth on
  tls on
  account gmail
  host smtp.gmail.com
  port 587
  from you@gmail.com
  user you@gmail.com
  password <16-char Gmail App Password>
  account default : gmail
  ```
  Get an App Password at https://myaccount.google.com/apppasswords
- **IMAP enabled** on the Gmail account (Gmail settings → Forwarding and POP/IMAP).
- **Python 3** (standard library only — `imaplib`, `email`).

## Setup

```bash
# 1. install scripts somewhere stable
mkdir -p ~/.mailbot
cp poll.py fetch.py send.py mailbot_lib.py ~/.mailbot/

# 2. set your address in mailbot_lib.py
#    ALLOWED = {"you@gmail.com"}

# 3. create the secret tag (any short token)
echo '#mytag' > ~/.mailbot/secret
chmod 600 ~/.mailbot/secret

# 4. sanity check
python3 -m py_compile ~/.mailbot/*.py
```

## Run it with Claude Code

In a Claude Code session, launch the poller with the **Monitor** tool
(persistent), then handle each notification:

```
Run ~/.mailbot/poll.py with the Monitor tool (persistent).
Command: python3 -u /home/<user>/.mailbot/poll.py
When a MAILBOT_NEW notification arrives: read it with fetch.py <uid>,
do the work, then reply with send.py. For anything irreversible
(submit/spend/delete), email me to confirm first and only proceed on approval.
```

Because the launch command lets email drive the agent, Claude Code's safety
classifier will block it until **you** add a Bash permission allow-rule for that
exact command (via `/permissions` or your `settings.json`). That step is
intentionally yours to make — the agent cannot self-grant it.

Sending a command, from your phone: email your Gmail with the secret tag in the
subject, e.g. `Subject: run the build #mytag`. Replies keep the tag, so the
thread routes back automatically.

`MAILBOT_POLL=<seconds>` overrides the 15s poll interval.

## License

MIT — see [LICENSE](LICENSE).
