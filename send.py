#!/usr/bin/env python3
"""Send a reply via msmtp (Gmail). Body from --body-file or stdin (utf-8).
Usage: send.py --to ADDR --subject SUBJ [--body-file F] [--in-reply-to MID]
                [--html] [--attach FILE ...]"""
import sys
import os
import argparse
import subprocess
import mimetypes
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from email.utils import formatdate, make_msgid
import mailbot_lib as mb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--to", required=True)
    ap.add_argument("--subject", required=True)
    ap.add_argument("--body-file")
    ap.add_argument("--in-reply-to")
    ap.add_argument("--html", action="store_true",
                    help="treat body as HTML (renders tables cleanly in mail clients)")
    ap.add_argument("--attach", action="append", default=[],
                    help="file path to attach (repeatable)")
    args = ap.parse_args()

    user, _ = mb.load_creds()
    body = (open(args.body_file, encoding="utf-8").read()
            if args.body_file else sys.stdin.read())

    text = MIMEText(body, "html" if args.html else "plain", "utf-8")
    if args.attach:
        msg = MIMEMultipart()
        msg.attach(text)
        for path in args.attach:
            ctype, _ = mimetypes.guess_type(path)
            maintype, subtype = (ctype.split("/", 1) if ctype else ("application", "octet-stream"))
            part = MIMEBase(maintype, subtype)
            with open(path, "rb") as f:
                part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", "attachment",
                            filename=os.path.basename(path))
            msg.attach(part)
    else:
        msg = text
    msg["From"] = user
    msg["To"] = args.to
    msg["Subject"] = args.subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid()
    msg["X-Mailbot"] = "claude-reply"  # marks our own outbound so the poller ignores it
    if args.in_reply_to:
        msg["In-Reply-To"] = args.in_reply_to
        msg["References"] = args.in_reply_to

    p = subprocess.run(["msmtp", "-a", "gmail", args.to],
                       input=msg.as_bytes(), capture_output=True)
    if p.returncode == 0:
        print("SENT ok ->", args.to)
    else:
        print("SEND FAILED:", p.stderr.decode("utf-8", "replace"))
        sys.exit(1)


main()
