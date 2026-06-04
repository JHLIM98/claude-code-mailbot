#!/usr/bin/env python3
"""Fetch and print one email's headers + plain-text body by UID.
Usage: fetch.py <uid> [--mark]   (--mark sets the \\Seen flag)"""
import sys
import email
import mailbot_lib as mb


def main():
    if len(sys.argv) < 2:
        print("usage: fetch.py <uid> [--mark]")
        return
    uid = sys.argv[1]
    mark = "--mark" in sys.argv
    M, user = mb.connect(readonly=not mark)
    typ, md = M.uid("fetch", uid, "(RFC822)")
    if not md or not md[0]:
        print(f"UID {uid} not found")
        M.logout()
        return
    msg = email.message_from_bytes(md[0][1])
    print("FROM:", mb.dec(msg.get("From")))
    print("ADDR:", mb.sender_addr(msg.get("From")))
    print("SUBJECT:", mb.dec(msg.get("Subject")))
    print("DATE:", msg.get("Date"))
    print("MESSAGE-ID:", msg.get("Message-ID"))
    print("---BODY---")
    print((mb.get_body(msg) or "").strip())
    print("---END---")
    if mark:
        M.uid("store", uid, "+FLAGS", "(\\Seen)")
        print("[marked \\Seen]")
    M.logout()


main()
