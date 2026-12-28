# The AI Eval Morning Journal (PWA + Claude Opus 5.6)

A self-updating, tablet-first café reading app that publishes a 15–20 minute AI Evaluation briefing every morning at 6:00 AM EST using **Claude Code GitHub Actions** (`claude-opus-5-6`).

## 5-Minute Setup

1. **Create a GitHub repo** (private or public) and push all files in this folder.
2. **Add your Anthropic credential** in GitHub → **Settings → Secrets and variables → Actions**:
   - **API billing (~$2/month):** Add `ANTHROPIC_API_KEY` (starts with `sk-ant-...`).
   - **OR Claude Pro/Max subscription ($0 extra):** Run `claude setup-token` locally, add `CLAUDE_CODE_OAUTH_TOKEN`, and uncomment the OAuth line in `.github/workflows/morning_edition_claude_code.yml`.
3. **Deploy as a free Tablet App (Cloudflare Pages):**
   - Go to Cloudflare Pages → **Connect to Git** → select this repo → Build command: *(leave empty)*, Output directory: `.` → **Deploy**.
4. **Install on your Tablet:**
   - **iPad (Safari):** Open your `.pages.dev` URL → Share → **Add to Home Screen**.
   - **Android Tablet (Chrome):** Open URL → `⋮` menu → **Install App**.
5. **Test Day 2 immediately:**
   - Go to GitHub → **Actions** → **Morning Edition (Claude Code + Opus 5.6)** → **Run workflow**.

## Optional: Python SDK + Haiku 5.5 LLM-as-a-Judge Pipeline
If you prefer a deterministic Python script (Opus 5.6 writer + Haiku 5.5 binary quality gate + `ntfy.sh` push ping), uncomment the `schedule` trigger in `.github/workflows/morning_edition_python_sdk.yml` and disable `morning_edition_claude_code.yml`.
