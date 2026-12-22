#!/usr/bin/env python3
"""Extract the unsubscribe link from a delivered campaign mail.

The raw message body is MIME-encoded (base64/quoted-printable, with soft
line breaks) and long headers are folded, so a naive grep over the file
misses or truncates URLs. Parse the message properly: prefer the
List-Unsubscribe header, fall back to the decoded text/html and text/plain
parts. Prints the first /subscription/ URL found; empty output when there
is none.
"""
import email
import email.policy
import re
import sys

PATTERN = re.compile(r"https?://[^\s<>()\"'\]]+/subscription/[^\s<>()\"'\]]+")


def find(text):
    if not text:
        return None
    match = PATTERN.search(text)
    return match.group(0) if match else None


def find_in_header(header):
    if not header:
        return None
    # Header folding inserts whitespace mid-URL; inside angle brackets that
    # whitespace is not significant, so rejoin bracketed URLs before
    # searching.
    for bracketed in re.findall(r"<([^>]*)>", header, flags=re.S):
        hit = find(re.sub(r"\s+", "", bracketed))
        if hit:
            return hit
    return find(header)


def main(path):
    with open(path, "rb") as handle:
        message = email.message_from_binary_file(handle, policy=email.policy.default)

    hit = find_in_header(message.get("List-Unsubscribe", ""))
    if hit:
        print(hit)
        return 0

    for part in message.walk():
        if part.get_content_type() in ("text/html", "text/plain"):
            try:
                hit = find(part.get_content())
            except Exception:
                continue
            if hit:
                print(hit)
                return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
