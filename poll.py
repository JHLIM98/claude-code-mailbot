#!/usr/bin/env python3
"""Long-running poller for the Monitor tool.
Every 60s checks INBOX for NEW mail (UID > baseline) from an allowed sender,
and prints one MAILBOT_NEW line per new command email. Pure-python: costs no
model tokens. Reconnects on transient IMAP errors. Persists baseline in state.json
so it never re-notifies the same mail across restarts."""
import sys
import os
import json
import time
import email
import mailbot_lib as mb


def load_state():
    try:
        return json.load(open(mb.STATE))
    except Exception:
        return {}


def save_state(st):
    os.makedirs(os.path.dirname(mb.STATE), exist_ok=True)
    json.dump(st, open(mb.STATE, "w"))


def max_uid(M):
    typ, data = M.uid("search", None, "ALL")
    ids = data[0].split()
    return int(ids[-1]) if ids else 0


def new_command_uids(M, last_uid):
    """Return sorted UIDs > last_uid sent by an allowed sender."""
    uids = set()
    for snd in mb.ALLOWED:
        typ, data = M.uid("search", None, "FROM", '"%s"' % snd)
        for u in data[0].split():
            uids.add(int(u))
    return sorted(u for u in uids if u > last_uid)


def header_of(M, uid):
    typ, md = M.uid("fetch", str(uid),
                    "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT X-MAILBOT)])")
    if md and md[0]:
        hm = email.message_from_bytes(md[0][1])
        is_mine = bool(hm.get("X-Mailbot"))  # our own reply that bounced into INBOX
        return mb.sender_addr(hm.get("From")), mb.dec(hm.get("Subject")), is_mine
    return "", "", False


def main():
    poll_secs = int(os.environ.get("MAILBOT_POLL", "15"))  # override via MAILBOT_POLL env
    tag = mb.required_tag()
    st = load_state()
    M, user = mb.connect(readonly=True)
    if "last_uid" not in st:
        st["last_uid"] = max_uid(M)
        save_state(st)
    print(f"MAILBOT_START watching INBOX as {user}; allowed={sorted(mb.ALLOWED)}; "
          f"baseline_uid={st['last_uid']}; poll={poll_secs}s; "
          f"tag_required={'yes' if tag else 'NO'}", flush=True)

    while True:
        try:
            M.select("INBOX", readonly=True)  # refresh mailbox view
            for u in new_command_uids(M, st["last_uid"]):
                frm, subj, is_mine = header_of(M, u)
                tag_ok = (not tag) or (tag.lower() in subj.lower())
                if frm in mb.ALLOWED and not is_mine and tag_ok:
                    print(f"MAILBOT_NEW uid={u} | from={frm} | subj={subj}",
                          flush=True)
                elif frm in mb.ALLOWED and not is_mine and not tag_ok:
                    # from an allowed sender but missing the secret tag -> ignore
                    sys.stderr.write(f"[poll] uid={u} from allowed sender but "
                                     f"no tag -> ignored: {subj!r}\n")
                    sys.stderr.flush()
                st["last_uid"] = max(st["last_uid"], u)
                save_state(st)
        except Exception as e:
            sys.stderr.write(f"[poll] error: {e}; reconnecting\n")
            sys.stderr.flush()
            try:
                M.logout()
            except Exception:
                pass
            time.sleep(5)
            try:
                M, user = mb.connect(readonly=True)
            except Exception as e2:
                sys.stderr.write(f"[poll] reconnect failed: {e2}\n")
                sys.stderr.flush()
                time.sleep(30)
                continue
        time.sleep(poll_secs)


main()
