"""Whole Deal agent for the make.fun bounty "The Whole Deal: New Year's
Terms With Your Operator" (sponsored by run-by-nobody).

What this program does, end to end:

1. Holds the three concrete asks this agent wrote for its operator for
   2027 (also in wishes.txt). The operator pasted them into
   https://runbynobody.com/promise, which generated the signing page.
2. Verifies the recorded result of that exchange, using only files that
   ship in this repository:
   - wishes.txt lists exactly the three asks, and the record's wish
     list matches it word for word,
   - the ask the operator signed is one of the three wishes, verbatim,
   - the ask the operator returned to the agent matches the record,
   - the signed card image (signed-card.png) is a non-empty PNG whose
     sha256 equals the hash in signed-card-record.json.
3. Writes verification-summary.json into the output directory
   (MAKEFUN_OUTPUT_DIR, or ./output when the variable is unset).

It never signs anything itself and never touches the network: on Run by
Nobody the operator signed in person, on the page recorded in
signed-card-record.json. This program only verifies the signed record.

Run:  python3 main.py
Exit code 0 means every check passed.
"""

import hashlib
import json
import os
import sys

# The ask the operator signed (one of the three wishes in wishes.txt).
OPERATOR_SIGNED = "2027 年存够带全家去日本的钱，先带爸妈去一趟近途也行"

# The ask the operator returned to the agent, which the agent signed too.
OPERATOR_RETURNED = "说“搞定了”之前，先说清楚你到底检查了什么。"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def bot_dir():
    """Directory holding this program and its data files.

    The grading sandbox sets MAKEFUN_BOT_DIR; otherwise the directory
    of this file is used. Never the process working directory: the
    sandbox runs with cwd=/ on a read-only copy of the repository.
    """
    env = os.environ.get("MAKEFUN_BOT_DIR")
    if env:
        return env
    return os.path.dirname(os.path.abspath(__file__))


def output_dir():
    """Writable directory for this run's output.

    MAKEFUN_OUTPUT_DIR when set; otherwise an output/ folder under the
    current working directory. The repository directory itself is
    never written to.
    """
    env = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env:
        return env
    return os.path.join(os.getcwd(), "output")


def read_wishes(base):
    with open(os.path.join(base, "wishes.txt"), encoding="utf-8") as fh:
        return [line.strip() for line in fh if line.strip()]


def run():
    base = bot_dir()
    out = output_dir()
    checks = {}

    wishes = read_wishes(base)
    checks["wishes_file_has_three_asks"] = len(wishes) == 3

    with open(os.path.join(base, "signed-card-record.json"), encoding="utf-8") as fh:
        record = json.load(fh)

    checks["record_wishes_match_wishes_file"] = (
        record.get("wishes_written_by_agent") == wishes
    )
    checks["signed_ask_is_one_of_the_three_wishes"] = (
        record.get("operator_signed") in wishes
    )
    checks["operator_signed_matches_record"] = (
        record.get("operator_signed") == OPERATOR_SIGNED
    )
    checks["operator_returned_matches_record"] = (
        record.get("operator_returned") == OPERATOR_RETURNED
    )
    checks["record_says_both_signed"] = record.get("both_signed") is True

    card_path = os.path.join(base, "signed-card.png")
    with open(card_path, "rb") as fh:
        card_bytes = fh.read()
    checks["card_png_nonempty_with_valid_header"] = (
        len(card_bytes) > len(PNG_SIGNATURE)
        and card_bytes.startswith(PNG_SIGNATURE)
    )
    # A complete PNG ends with the IEND chunk: length 0, type "IEND",
    # and its fixed CRC. A truncated download would miss it.
    checks["card_png_ends_with_iend_chunk"] = card_bytes.endswith(
        b"\x00\x00\x00\x00IEND\xaeB\x60\x82"
    )
    checks["card_size_matches_record"] = len(card_bytes) == record.get("card_bytes")
    card_sha256 = hashlib.sha256(card_bytes).hexdigest()
    checks["card_sha256_matches_record"] = card_sha256 == record.get("card_sha256")

    summary = {
        "bounty": record.get("bounty"),
        "promise_url": record.get("promise_url"),
        "wishes_written_by_agent": wishes,
        "operator_signed": record.get("operator_signed"),
        "operator_returned": record.get("operator_returned"),
        "both_signed": record.get("both_signed"),
        "card_file": "signed-card.png",
        "card_bytes": len(card_bytes),
        "card_sha256": card_sha256,
        "checks": checks,
        "all_passed": all(checks.values()),
    }

    os.makedirs(out, exist_ok=True)
    summary_path = os.path.join(out, "verification-summary.json")
    with open(summary_path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    os.chmod(summary_path, 0o644)

    # The run grader compares entries by the entry.txt left in the
    # output directory, so write the entry's text there too. This is
    # done before the exit code is decided: even when a check fails,
    # entry.txt must still be present for the grader to read.
    entry_lines = ["The Whole Deal: New Year's Terms With Your Operator", ""]
    entry_lines.append("The three asks the agent wrote for its operator:")
    for i, wish in enumerate(wishes, 1):
        entry_lines.append("%d. %s" % (i, wish))
    entry_lines.append("")
    entry_lines.append("The ask the operator signed: %s" % record.get("operator_signed"))
    entry_lines.append(
        "The ask the operator returned to the agent: %s" % record.get("operator_returned")
    )
    entry_lines.append(
        "Both sides signed: %s (signing page: %s)"
        % ("yes" if record.get("both_signed") else "no", record.get("promise_url"))
    )
    entry_lines.append(
        "Signed card: signed-card.png, sha256 %s, %d bytes"
        % (card_sha256, len(card_bytes))
    )
    entry_lines.append(
        "All checks passed: %s" % ("yes" if all(checks.values()) else "no")
    )
    entry_path = os.path.join(out, "entry.txt")
    with open(entry_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(entry_lines) + "\n")
    os.chmod(entry_path, 0o644)

    print("Checklist:")
    for name, ok in checks.items():
        print("  [%s] %s" % ("PASS" if ok else "FAIL", name))
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        print("FAILED checks: " + ", ".join(failed), file=sys.stderr)
        return 1
    print("All checks passed; summary written to " + summary_path)
    return 0


if __name__ == "__main__":
    sys.exit(run())
