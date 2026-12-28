#!/usr/bin/env python3
"""
Daily AI Eval Morning Journal Generator
- Writer: Claude Opus 5.6 (claude-opus-5-6)
- Quality Gate (LLM-as-a-Judge): Claude Haiku 5.5 (claude-haiku-5-5)
- Optional Morning Ping: Telegram Bot or ntfy.sh
"""

import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

from anthropic import Anthropic

ROOT = Path(__file__).resolve().parent.parent
CURRICULUM_PATH = ROOT / "data" / "curriculum.json"
ISSUES_DIR = ROOT / "data" / "issues"
INDEX_PATH = ISSUES_DIR / "index.json"

WRITER_MODEL = os.getenv("WRITER_MODEL", "claude-opus-5-6")
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "claude-haiku-5-5")
MAX_RETRIES = 2

WRITER_SYSTEM = """You are the Editor-in-Chief of "The AI Eval Morning Journal," a crisp 15-20 minute daily conceptual briefing read on a tablet with morning coffee.

AUDIENCE: A Data Scientist / AI Engineer mastering AI Evaluation conceptually and architecturally over 60 days.
STYLE: The Economist meets a senior staff engineering field guide. Sharp, concrete, zero fluff, zero boilerplate code dumps. Focus 100% on mental models, statistical intuition, trade-offs, failure modes, and system design.
LENGTH: Target 1,500-2,000 words total across all sections.

Return ONLY valid JSON (no markdown fences) matching this exact structure:
{
  "day": <int>,
  "date": "<YYYY-MM-DD>",
  "week": <int>,
  "phase": "<string>",
  "headline": "<punchy headline, max 12 words>",
  "deck": "<1-2 sentence editorial subhead>",
  "read_time_minutes": <int between 14 and 20>,
  "source": "<source string>",
  "sections": [
    {"kicker": "I. THE CORE IDEA", "heading": "...", "paragraphs": ["...", "..."]},
    {"kicker": "II. MENTAL MODEL & TRADE-OFFS", "heading": "...", "paragraphs": ["..."], "table": {"headers": ["...", "...", "..."], "rows": [["...", "...", "..."]]}},
    {"kicker": "III. FAILURE AUTOPSY", "heading": "...", "paragraphs": ["...", "..."]},
    {"kicker": "IV. THE ARCHITECT'S PLAYBOOK", "heading": "...", "bullets": ["**Rule:** ...", "..."]},
    {"kicker": "V. APPLY IT TO YOUR WORK TODAY", "heading": "...", "bullets": ["...", "..."]}
  ],
  "margin_check": ["Question 1", "Question 2", "Question 3"]
}
"""

JUDGE_SYSTEM = """You are a strict binary LLM-as-a-Judge for "The AI Eval Morning Journal."
Evaluate the draft JSON against these 4 binary criteria:
1. conceptual_depth: Explains first principles, trade-offs, and mental models deeply without generic fluff or boilerplate code dumps.
2. realistic_autopsy: Contains a concrete, realistic production failure autopsy (RAG, document extraction, or agents) with specific failure mechanics.
3. length_ok: Substantive 15-20 min read (at least ~1,200 words, not padded or cut short).
4. actionable_questions: Contains sharp reflection prompts in sections V and margin_check.

Return ONLY valid JSON:
{
  "conceptual_depth": true/false,
  "realistic_autopsy": true/false,
  "length_ok": true/false,
  "actionable_questions": true/false,
  "overall_pass": true/false,
  "critique": "One concise sentence explaining what to fix if overall_pass is false, or 'Passed all gates.' if true."
}
"""


def count_words(issue: dict) -> int:
    chunks = [issue.get("headline", ""), issue.get("deck", "")]
    for sec in issue.get("sections", []):
        chunks.append(sec.get("heading", ""))
        chunks.extend(sec.get("paragraphs", []))
        chunks.extend(sec.get("bullets", []))
        if "table" in sec:
            for row in sec["table"].get("rows", []):
                chunks.extend(row)
    chunks.extend(issue.get("margin_check", []))
    return len(" ".join(chunks).split())


def extract_json(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            text = text[start : end + 1]
    return json.loads(text)


def load_recent_headlines(latest_day: int, n: int = 3) -> list[str]:
    headlines = []
    for d in range(max(1, latest_day - n + 1), latest_day + 1):
        p = ISSUES_DIR / f"day-{d:02d}.json"
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            headlines.append(f"Day {d}: {data.get('headline', '')}")
    return headlines


def generate_draft(client: Anthropic, entry: dict, recent: list[str], feedback: str | None = None) -> dict:
    user_msg = (
        f"Write Issue #{entry['day']} of 60.\n"
        f"Date: {entry['date']} | Week {entry['week']} | {entry['phase']}\n"
        f"Topic: {entry['title']}\n"
        f"Primary Reference: {entry['source']}\n"
        f"Brief: {entry['brief']}\n"
        f"Recent headlines (avoid repeating their examples): {recent or 'None'}\n"
    )
    if feedback:
        user_msg += f"\nPREVIOUS DRAFT FAILED QUALITY GATE. Fix this specific critique:\n{feedback}\n"

    resp = client.messages.create(
        model=WRITER_MODEL,
        max_tokens=8192,
        system=WRITER_SYSTEM,
        messages=[{"role": "user", "content": user_msg}],
    )
    text_blocks = [b.text for b in resp.content if b.type == "text"]
    return extract_json("\n".join(text_blocks))


def judge_draft(client: Anthropic, issue: dict) -> dict:
    wc = count_words(issue)
    resp = client.messages.create(
        model=JUDGE_MODEL,
        max_tokens=1024,
        system=JUDGE_SYSTEM,
        messages=[
            {
                "role": "user",
                "content": f"Word count: {wc}\nDraft JSON:\n{json.dumps(issue, ensure_ascii=False)}",
            }
        ],
    )
    text_blocks = [b.text for b in resp.content if b.type == "text"]
    result = extract_json("\n".join(text_blocks))
    result["word_count"] = wc
    return result


def send_notification(issue: dict) -> None:
    app_url = os.getenv("JOURNAL_APP_URL", "")
    title = f"AI Eval Journal - Issue #{issue['day']:02d}"
    body = f"{issue['headline']} ({issue.get('read_time_minutes', 16)} min read)"
    if app_url:
        body += f"\n{app_url}"

    ntfy_topic = os.getenv("NTFY_TOPIC")
    if ntfy_topic:
        req = urllib.request.Request(
            f"https://ntfy.sh/{ntfy_topic}",
            data=body.encode("utf-8"),
            headers={"Title": title, "Priority": "default"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=10)

    tg_token = os.getenv("TELEGRAM_BOT_TOKEN")
    tg_chat = os.getenv("TELEGRAM_CHAT_ID")
    if tg_token and tg_chat:
        payload = json.dumps({"chat_id": tg_chat, "text": f"{title}\n{body}"}).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{tg_token}/sendMessage",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=10)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--day", type=int, default=None, help="Specific day (1-60) to generate")
    args = parser.parse_args()

    curriculum = json.loads(CURRICULUM_PATH.read_text(encoding="utf-8"))
    index = json.loads(INDEX_PATH.read_text(encoding="utf-8")) if INDEX_PATH.exists() else {"available_days": [], "latest_day": 0}

    target_day = args.day or (index["latest_day"] + 1)
    if target_day > len(curriculum):
        print("All 60 issues have already been published.")
        return

    entry = next(item for item in curriculum if item["day"] == target_day)
    recent = load_recent_headlines(index["latest_day"])

    client = Anthropic()
    feedback = None
    issue = None
    verdict = None

    for attempt in range(1, MAX_RETRIES + 2):
        print(f"[Attempt {attempt}] Generating Day {target_day}: {entry['title']} using {WRITER_MODEL}...")
        issue = generate_draft(client, entry, recent, feedback)
        verdict = judge_draft(client, issue)
        print(f"[Judge {JUDGE_MODEL}] pass={verdict.get('overall_pass')} words={verdict.get('word_count')} | {verdict.get('critique')}")
        if verdict.get("overall_pass"):
            break
        feedback = verdict.get("critique", "Improve depth and concrete production failure mechanics.")

    issue["eval_metadata"] = {
        "writer_model": WRITER_MODEL,
        "judge_model": JUDGE_MODEL,
        "judge_passed": bool(verdict.get("overall_pass")),
        "judge_critique": verdict.get("critique", ""),
        "word_count": verdict.get("word_count", count_words(issue)),
    }

    out_path = ISSUES_DIR / f"day-{target_day:02d}.json"
    out_path.write_text(json.dumps(issue, indent=2, ensure_ascii=False), encoding="utf-8")

    available = sorted(set(index.get("available_days", []) + [target_day]))
    INDEX_PATH.write_text(
        json.dumps({"available_days": available, "latest_day": max(available)}, indent=2),
        encoding="utf-8",
    )
    print(f"Published {out_path}")

    try:
        send_notification(issue)
    except Exception as exc:
        print(f"Notification skipped/failed: {exc}", file=sys.stderr)


if __name__ == "__main__":
    main()
