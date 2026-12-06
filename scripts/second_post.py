#!/usr/bin/env python3
"""Check topics and prepare compare-and-swap updates to the history."""
import argparse
import json
import re
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
HISTORY = Path(__file__).resolve().parents[1] / "content-history.json"
MORNING_QUESTION = "Bugünün sabah gönderisinin konusu ne?"


def normalize(text):
    text = unicodedata.normalize("NFKD", text.casefold().replace("ı", "i"))
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", "".join(
        char for char in text if not unicodedata.combining(char)
    )).split())


def topic_families(history, topic):
    normalized = f" {normalize(topic)} "
    return {
        family for family, aliases in history["families"].items()
        if any(
            re.search(r"(?<!\w)BU(?!\w)", topic) if alias == "bu"
            else f" {normalize(alias)} " in normalized
            for alias in aliases
        )
    }


def similar(first, second):
    left, right = normalize(first), normalize(second)
    if left == right:
        return bool(left)
    left_words, right_words = set(left.split()), set(right.split())
    common = left_words & right_words
    return len(common) >= 3 and len(common) / len(left_words | right_words) >= 0.7


def preflight(history, day, morning_topic, topic, extra_families, post_format):
    recorded_morning = [entry["topic"] for entry in history["entries"]
                        if entry["date"] == day.isoformat() and entry["slot"] == "sabah"]
    if morning_topic and morning_topic.strip():
        recorded_morning.append(morning_topic.strip())
    if not recorded_morning:
        return "missing-morning", MORNING_QUESTION, set()
    if any(entry["date"] == day.isoformat() and entry["slot"] == "ikinci"
           and entry["status"] == "teslim" for entry in history["entries"]):
        return "delivered", "Bu tarihin ikinci gönderisi teslim edilmiş.", set()
    if day.isoformat() in history["delivery_reservations"]:
        return "reserved", "Bu tarih için teslim kaydı açık. Sonucu doğrula; tekrar teslim etme.", set()

    families = topic_families(history, topic) | set(extra_families)
    if post_format == "weekly-news" or "weekly-france-news" in families:
        return "evening-format", "Haftalık haber özeti akşam serisine ayrılmış.", families
    denied = families.intersection(history["always_exclude"])
    if denied:
        return "excluded", "Tekrar edilmeyecek konu: " + ", ".join(sorted(denied)), families
    for morning in recorded_morning:
        if similar(morning, topic) or families.intersection(topic_families(history, morning)):
            return "morning-overlap", "Konu sabah gönderisiyle örtüşüyor.", families
    for entry in history["entries"]:
        age = (day - date.fromisoformat(entry["date"])).days if entry["date"] else None
        if age is not None and not 0 <= age < history["repeat_window_days"]:
            continue
        if similar(entry["topic"], topic) or families.intersection(entry["families"]):
            return "history-overlap", f"Arşivle örtüşüyor: {entry['id']} ({entry['topic']}).", families
    return "ready", "", families


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, default=HISTORY)
    parser.add_argument("--date", type=date.fromisoformat, default=datetime.now(PARIS).date())
    actions = parser.add_subparsers(dest="action", required=True)
    for action in ("check", "reserve"):
        command = actions.add_parser(action)
        command.add_argument("--morning-topic", default="")
        command.add_argument("--topic", default="", required=action == "reserve")
        command.add_argument("--family", action="append", default=[])
        command.add_argument("--format", choices=("carousel", "weekly-news"), default="carousel")
        if action == "reserve":
            command.add_argument("--token", required=True)
    complete = actions.add_parser("complete")
    complete.add_argument("--token", required=True)
    complete.add_argument("--evidence", required=True)
    return parser.parse_args()


def main():
    args = parse_args()
    history = json.loads(args.history.read_text(encoding="utf-8"))
    day = args.date.isoformat()
    if history["schema_version"] != 1 or history["timezone"] != "Europe/Paris":
        raise SystemExit("Arşiv şeması veya saat dilimi desteklenmiyor.")
    reservations = history["delivery_reservations"]
    if args.action == "complete":
        reservation = reservations.get(day)
        if not reservation or not args.token or reservation["token"] != args.token or not args.evidence.strip():
            raise SystemExit("Geçerli rezervasyon ve teslim kanıtı gerekiyor.")
        history["entries"].append({
            "id": f"{day}-second-delivered",
            "date": day,
            "slot": "ikinci",
            "status": "teslim",
            "topic": reservation["topic"],
            "families": reservation["families"],
            "format": "carousel",
            "evidence": args.evidence.strip(),
        })
        del reservations[day]
    else:
        status, message, families = preflight(
            history, args.date, args.morning_topic, args.topic, args.family, args.format
        )
        if status != "ready":
            print(message)
            return 2
        if args.action == "check":
            print(json.dumps({"status": status, "families": sorted(families)}))
            return 0
        if set(args.family) - history["families"].keys():
            raise SystemExit("Arşivde tanımlı konu aileleri kullanılmalı.")
        if not args.topic.strip() or not args.token.strip():
            raise SystemExit("Konu ve rezervasyon kimliği gerekiyor.")
        if args.morning_topic.strip() and not any(
            entry["date"] == day and entry["slot"] == "sabah"
            and similar(entry["topic"], args.morning_topic) for entry in history["entries"]
        ):
            history["entries"].append({
                "id": f"{day}-morning-{args.token}",
                "date": day,
                "slot": "sabah",
                "status": None,
                "topic": args.morning_topic.strip(),
                "families": sorted(topic_families(history, args.morning_topic)),
                "evidence": "Bugünün konusu kullanıcı tarafından açıkça bildirildi.",
            })
        reservations[day] = {
            "token": args.token, "topic": args.topic.strip(), "families": sorted(families),
        }
    # The caller writes this full JSON with GitHub's last-read blob SHA.
    print(json.dumps(history, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
