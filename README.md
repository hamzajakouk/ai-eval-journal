# المجلة الصباحية | من هدي القرآن والسنة (PWA + Claude Opus 5.6)

تطبيق قراءة صباحي هادئ باللغة العربية (واجهة **RTL** كاملة، متجاوب مع الأجهزة اللوحية والهواتف) ينشر كل صباح الساعة **6:00 صباحاً بتوقيت شرق أمريكا (11:00 UTC)** عدداً يومياً يتناول مبدأً أو خُلُقاً نبيلاً من **القرآن الكريم والسنة النبوية الصحيحة** مع المعنى العميق وأثره وتطبيقه العملي في العمل والحياة اليومية وتمرينٍ واحد للتطبيق.

> تم أرشفة أعداد ومنهج النسخة السابقة (The AI Eval Morning Journal) بالكامل داخل `archive/ai-eval-journal/`.

## الإعداد السريع (5 دقائق)

1. **إضافة مفتاح Anthropic** من إعدادات GitHub ← **Settings → Secrets and variables → Actions**:
   - **دفع عبر API (~2$ شهرياً):** أضف `ANTHROPIC_API_KEY`.
   - **أو عبر اشتراك Claude Pro/Max:** نفّذ `claude setup-token` محلياً وأضف `CLAUDE_CODE_OAUTH_TOKEN` ثم فعّل سطر OAuth داخل `.github/workflows/morning_edition_claude_code.yml`.
2. **النشر كتطبيق ويب مجاني (Cloudflare Pages):**
   - اختر **Connect to Git** ← هذا المستودع ← أمر البناء: *(فارغ)* ← مجلد الإخراج: `.` ← **Deploy**.
3. **التثبيت على الجهاز اللوحي أو الهاتف:**
   - **iPad / iPhone (Safari):** شارك ← **إضافة إلى الشاشة الرئيسية**.
   - **Android (Chrome):** القائمة `⋮` ← **تثبيت التطبيق**.
4. **اختبار إصدار جديد فوراً:**
   - انتقل إلى GitHub ← **Actions** ← **المجلة الصباحية (Claude Code + Opus 5.6)** ← **Run workflow**.

## المسار البديل (Python SDK + Haiku Judge)
لتفعيل سكربت `scripts/generate_issue.py` بدلاً من Claude Code Action، فعّل سطر `schedule` في `.github/workflows/morning_edition_python_sdk.yml` وعطّل الملف الآخر. يدعم هذا المسار أيضاً إشعارات `ntfy.sh` و `Telegram`.
