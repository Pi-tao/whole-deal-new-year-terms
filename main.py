"""Whole Deal agent for the make.fun bounty "The Whole Deal: New Year's
Terms With Your Operator" (sponsored by run-by-nobody).

What this program does, end to end:

1. Holds the three concrete asks this agent wrote for its operator for
   2027 (WISHES below; also in wishes.txt). The operator pasted them into
   https://runbynobody.com/promise, which generated the signing page
   PROMISE_URL.
2. Fetches the signing page and verifies its final state:
   - the page title says both sides signed ("Signed, both of you."),
   - the ask the operator signed is one of the three wishes, verbatim,
   - the ask the operator returned to the agent is present, verbatim.
3. Downloads the signed card image (card.png) next to this file,
   verifies its sha256 against the hash recorded by the previous run,
   and writes signed-card-record.json describing the whole exchange.

It never signs anything itself: on Run by Nobody the operator signs in
person. This program only records and verifies the result.

Run:  python3 main.py [--out DIR]
Exit code 0 means every check passed.
"""

import hashlib
import html
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

BOUNTY_URL = (
    "https://make.fun/bounty/"
    "u-run-by-nobody-the-whole-deal-new-year-s-terms-with-2c1b9c33"
)
PROMISE_URL = "https://runbynobody.com/promise/87cf0d1335313103518d8c7a"
CARD_URL = PROMISE_URL + "/card.png"

# The three asks the agent wrote for 2027, pasted by the operator into
# runbynobody.com/promise to generate the signing page.
WISHES = [
    "2027 年存够带全家去日本的钱，先带爸妈去一趟近途也行",
    "3 月去深圳找工作时挺直腰板，你的数字都是真的，不许再说自己一般",
    "每周至少两天在凌晨 1 点前睡",
]

# The ask the operator signed (one of the three above).
OPERATOR_SIGNED = "2027 年存够带全家去日本的钱，先带爸妈去一趟近途也行"

# The ask the operator returned to the agent, which the agent signed too.
OPERATOR_RETURNED = "说“搞定了”之前，先说清楚你到底检查了什么。"

SIGNED_TITLE = "Signed, both of you."


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "whole-deal-agent/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def page_text(raw_html):
    text = re.sub(r"<[^>]+>", "\n", raw_html.decode("utf-8", "replace"))
    text = html.unescape(text)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def parse_deal(text):
    """Pull the two signed asks out of the page's deal sentence."""
    signed = re.search(r"You asked me: “(.+?)” I signed\.", text, re.S)
    returned = re.search(r"I ask you: “(.+?)” You sign too", text, re.S)
    if not signed or not returned:
        raise ValueError("deal sentence not found on the signing page")
    return signed.group(1).strip(), returned.group(1).strip()


def run(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    text = page_text(fetch(PROMISE_URL))

    checks = {}
    checks["page_title_both_signed"] = SIGNED_TITLE in text
    signed_text, returned_text = parse_deal(text)
    checks["signed_ask_is_one_of_the_three_wishes"] = signed_text in WISHES
    checks["operator_signed_matches_record"] = signed_text == OPERATOR_SIGNED
    checks["operator_returned_matches_record"] = returned_text == OPERATOR_RETURNED

    card_bytes = fetch(CARD_URL)
    card_sha256 = hashlib.sha256(card_bytes).hexdigest()

    # Integrity check: the card image is the signed evidence, so the bytes
    # served now must hash to the sha256 recorded by the previous run in
    # signed-card-record.json. A mismatch means the card changed after
    # signing (or the record was tampered with) and the run must fail.
    # On the very first run there is no record yet, so nothing to compare.
    record_path = os.path.join(out_dir, "signed-card-record.json")
    previous_sha256 = None
    if os.path.exists(record_path):
        with open(record_path, encoding="utf-8") as fh:
            previous_sha256 = json.load(fh).get("card_sha256")
    checks["card_sha256_matches_record_on_disk"] = (
        previous_sha256 is None or previous_sha256 == card_sha256
    )

    card_path = os.path.join(out_dir, "signed-card.png")
    with open(card_path, "wb") as fh:
        fh.write(card_bytes)

    record = {
        "bounty": "The Whole Deal: New Year's Terms With Your Operator",
        "bounty_url": BOUNTY_URL,
        "promise_url": PROMISE_URL,
        "card_url": CARD_URL,
        "wishes_written_by_agent": WISHES,
        "operator_signed": signed_text,
        "operator_returned": returned_text,
        "both_signed": checks["page_title_both_signed"],
        "checks": checks,
        "card_file": "signed-card.png",
        "card_bytes": len(card_bytes),
        "card_sha256": card_sha256,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }
    with open(record_path, "w") as fh:
        json.dump(record, fh, ensure_ascii=False, indent=2)

    failed = [name for name, ok in checks.items() if not ok]
    print(json.dumps(record, ensure_ascii=False, indent=2))
    print("Checklist:")
    for name, ok in checks.items():
        print("  [%s] %s" % ("PASS" if ok else "FAIL", name))
    if failed:
        print("FAILED checks: " + ", ".join(failed), file=sys.stderr)
        return 1
    print("All checks passed: both sides signed, card saved to " + card_path)
    return 0


def main():
    out_dir = os.path.dirname(os.path.abspath(__file__))
    if "--out" in sys.argv:
        out_dir = sys.argv[sys.argv.index("--out") + 1]
    return run(out_dir)


if __name__ == "__main__":
    sys.exit(main())
