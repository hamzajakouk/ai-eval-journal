#!/usr/bin/env python3
"""
مولّد المجلة الصباحية: من هدي القرآن والسنة
- الكاتب: Claude Opus 5.6 (claude-opus-5-6)
- بوابة الجودة (LLM-as-a-Judge): Claude Haiku 5.5 (claude-haiku-5-5)
- إشعار صباحي اختياري: Telegram Bot أو ntfy.sh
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

WRITER_SYSTEM = """أنت رئيس تحرير "المجلة الصباحية | من هدي القرآن والسنة"، وهي نشرة فكرية وتربوية يومية هادئة (قراءة صباحية 10-15 دقيقة) تُقرأ على الجهاز اللوحي مع قهوة الصباح.

الجمهور: مسلم معاصر يعمل ويتعامل مع الناس يومياً، يبحث عن فهم عميق لمبادئ القرآن والسنة وأثرها الحقيقي في القلب والعمل والعلاقات.
الأسلوب: لغة عربية فصحى معاصرة راقية، هادئة، واضحة، عميقة الدلالة، بعيدة عن الوعظ الإنشائي والحشو.
الدقة: يُمنع منعاً باتاً اختلاق أي آية أو حديث أو رقم حديث غير مؤكد، كما يُمنع اختلاق قصص أو شخصيات وهمية في قسم القصة الحقيقية.
الطول المستهدف: 1,200 - 1,800 كلمة عربية موزعة على الأقسام الستة.

أعد فقط ملف JSON صالحاً (دون علامات ```json) مطابقاً تماماً لهذه البنية:
{
  "day": <int>,
  "date": "<YYYY-MM-DD>",
  "week": <int>,
  "phase": "<string>",
  "headline": "<عنوان بليغ لا يتجاوز 12 كلمة>",
  "deck": "<جملة أو جملتان تلخصان جوهر المبدأ>",
  "read_time_minutes": <int between 10 and 16>,
  "source": "<المرجع الموثق من المنهج>",
  "sections": [
    {"kicker": "أولاً: النص والمرجع والسياق", "heading": "...", "paragraphs": ["...", "..."]},
    {"kicker": "ثانياً: المعنى العميق وجوهر المبدأ", "heading": "...", "paragraphs": ["...", "..."]},
    {"kicker": "ثالثاً: أثر المبدأ على القلب والعلاقات", "heading": "...", "paragraphs": ["...", "..."]},
    {"kicker": "رابعاً: التطبيق العملي في العمل والحياة اليومية", "heading": "...", "paragraphs": ["..."], "table": {"headers": ["الموقف اليومي", "العادة التلقائية (رد الفعل)", "الاستجابة القرآنية / النبوية"], "rows": [["...", "...", "..."]]}, "bullets": ["**قاعدة عملية:** ...", "..."]},
    {"kicker": "خامساً: قصة حقيقية: أثر المبدأ في حياة إنسان", "heading": "...", "paragraphs": ["قصة حقيقية موثقة من التراث الإسلامي أو التاريخ العالمي أو الواقع المعاصر مع مصدرها أو سياقها الموثوق...", "..."]},
    {"kicker": "سادساً: تمرين اليوم العملي", "heading": "...", "bullets": ["**التمرين:** ...", "**معيار الصدق:** ..."]}
  ],
  "margin_check": ["سؤال تأملي 1", "سؤال تأملي 2", "سؤال تأملي 3"]
}
"""

JUDGE_SYSTEM = """أنت محكّم جودة صارم لـ "المجلة الصباحية | من هدي القرآن والسنة".
قيّم مسودة JSON وفق 5 معايير ثنائية (true/false):
1. source_verified: هل النص القرآني أو الحديثي دقيق ومنسوب بوضوح دون أخطاء ظاهرة أو عزو مختلق؟
2. conceptual_depth: هل يتعمق النص في جوهر المبدأ وأثره النفسي والاجتماعي بعيداً عن الوعظ السطحي؟
3. practical_application: هل يتضمن سيناريوهات واقعية في العمل والحياة اليومية وجدول مقارنة واضح وتمريناً واحداً محدداً للتطبيق اليوم؟
4. real_story_verified: هل يتضمن القسم الخامس قصة حقيقية موثّقة (من التراث الإسلامي أو التاريخ العالمي أو الواقع المعاصر) تغيّرت فيها حياة أو مسار إنسان بفضل هذا المبدأ، دون اختلاق شخصيات وهمية؟
5. length_ok: هل العدد متكامل وقريب من 1,000 - 2,000 كلمة عربية غير مبتور؟

أعد فقط JSON صالحاً:
{
  "source_verified": true/false,
  "conceptual_depth": true/false,
  "practical_application": true/false,
  "real_story_verified": true/false,
  "length_ok": true/false,
  "overall_pass": true/false,
  "critique": "جملة واحدة موجزة توضح ما يجب تحسينه إذا كان overall_pass=false، أو 'اجتاز جميع المعايير.' إذا كان true."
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
            headlines.append(f"اليوم {d}: {data.get('headline', '')}")
    return headlines


def generate_draft(client: Anthropic, entry: dict, recent: list[str], feedback: str | None = None) -> dict:
    topic_label = entry.get("topic") or entry.get("title", "")
    user_msg = (
        f"اكتب العدد #{entry['day']} من 60.\n"
        f"التاريخ: {entry['date']} | الأسبوع {entry['week']} | {entry['phase']}\n"
        f"المبدأ/الموضوع: {topic_label}\n"
        f"المرجع الموثق: {entry['source']}\n"
        f"الملخص التوجيهي: {entry['brief']}\n"
        f"عناوين الأعداد الأخيرة (تجنب تكرار أمثلتها وقصصها): {recent or 'لا يوجد'}\n"
    )
    if feedback:
        user_msg += f"\nالمسودة السابقة لم تجتز بوابة الجودة. عالج هذه الملاحظة تحديداً:\n{feedback}\n"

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
                "content": f"عدد الكلمات: {wc}\nمسودة JSON:\n{json.dumps(issue, ensure_ascii=False)}",
            }
        ],
    )
    text_blocks = [b.text for b in resp.content if b.type == "text"]
    result = extract_json("\n".join(text_blocks))
    result["word_count"] = wc
    return result


def send_notification(issue: dict) -> None:
    app_url = os.getenv("JOURNAL_APP_URL", "")
    title = f"المجلة الصباحية - العدد #{issue['day']:02d}"
    body = f"{issue['headline']} ({issue.get('read_time_minutes', 12)} دقائق قراءة)"
    if app_url:
        body += f"\n{app_url}"

    ntfy_topic = os.getenv("NTFY_TOPIC")
    if ntfy_topic:
        req = urllib.request.Request(
            f"https://ntfy.sh/{ntfy_topic}",
            data=body.encode("utf-8"),
            headers={"Title": title.encode("utf-8").decode("latin-1", "ignore") or "Morning Journal", "Priority": "default"},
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
    parser.add_argument("--day", type=int, default=None, help="رقم يوم محدد (1-60) لتوليده")
    args = parser.parse_args()

    curriculum = json.loads(CURRICULUM_PATH.read_text(encoding="utf-8"))
    index = json.loads(INDEX_PATH.read_text(encoding="utf-8")) if INDEX_PATH.exists() else {"available_days": [], "latest_day": 0}

    target_day = args.day or (index["latest_day"] + 1)
    if target_day > len(curriculum):
        print("تم نشر جميع الأعداد الستين بالفعل.")
        return

    entry = next(item for item in curriculum if item["day"] == target_day)
    topic_label = entry.get("topic") or entry.get("title", "")
    recent = load_recent_headlines(index["latest_day"])

    client = Anthropic()
    feedback = None
    issue = None
    verdict = None

    for attempt in range(1, MAX_RETRIES + 2):
        print(f"[Attempt {attempt}] Generating Day {target_day}: {topic_label} using {WRITER_MODEL}...")
        issue = generate_draft(client, entry, recent, feedback)
        verdict = judge_draft(client, issue)
        print(f"[Judge {JUDGE_MODEL}] pass={verdict.get('overall_pass')} words={verdict.get('word_count')} | {verdict.get('critique')}")
        if verdict.get("overall_pass"):
            break
        feedback = verdict.get("critique", "حسّن العمق الدلالي ودقة المرجع والقصة الحقيقية والأمثلة العملية اليومية.")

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
