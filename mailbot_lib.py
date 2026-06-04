"""Shared helpers for the email remote-control loop.
Reuses the Gmail App Password already stored in ~/.msmtprc for IMAP too."""
import os
import re
import imaplib
import email
from email.header import decode_header, make_header
from email.utils import parseaddr

RC = os.path.expanduser("~/.msmtprc")
IMAP_HOST = "imap.gmail.com"
STATE = os.path.expanduser("~/.mailbot/state.json")
TAG_FILE = os.path.expanduser("~/.mailbot/secret")

# Only mail FROM these addresses is ever treated as a command (security allowlist).
# EDIT THIS to your own Gmail address(es) before running.
ALLOWED = {"you@example.com"}


def required_tag():
    """Secret token that must appear in the Subject for a mail to count as a
    command (defends against From-spoofing). Stored in ~/.mailbot/secret.
    Returns "" if the file is absent/empty -> no tag required (back-compat)."""
    try:
        return open(TAG_FILE, encoding="utf-8").read().strip()
    except Exception:
        return ""


def load_creds():
    user = pw = None
    for line in open(RC, encoding="utf-8", errors="replace"):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("user "):
            user = s.split(None, 1)[1].strip()
        elif s.startswith("password "):
            pw = s.split(None, 1)[1].strip()
    if not user or not pw:
        raise SystemExit("ERROR: could not parse user/password from ~/.msmtprc")
    return user, pw


def connect(readonly=True):
    user, pw = load_creds()
    M = imaplib.IMAP4_SSL(IMAP_HOST, 993)
    M.login(user, pw)
    M.select("INBOX", readonly=readonly)
    return M, user


def dec(v):
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:
        return v or ""


def sender_addr(from_header):
    return parseaddr(from_header or "")[1].lower()


def get_body(msg):
    """Return best-effort plain-text body."""
    if msg.is_multipart():
        for part in msg.walk():
            disp = str(part.get("Content-Disposition", ""))
            if part.get_content_type() == "text/plain" and "attachment" not in disp:
                try:
                    return part.get_payload(decode=True).decode(
                        part.get_content_charset() or "utf-8", "replace")
                except Exception:
                    pass
        for part in msg.walk():
            if part.get_content_type() == "text/html":
                try:
                    html = part.get_payload(decode=True).decode(
                        part.get_content_charset() or "utf-8", "replace")
                    return re.sub("<[^>]+>", " ", html)
                except Exception:
                    pass
        return ""
    try:
        return msg.get_payload(decode=True).decode(
            msg.get_content_charset() or "utf-8", "replace")
    except Exception:
        return msg.get_payload()
