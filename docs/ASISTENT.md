# The assistant (Асистент)

People ask in their own words; it answers in Macedonian from the system's records and makes Excel files on request
(hours for pay of all shifts, hours of the vehicles, any statistics report). It also explains how to use the system,
from `docs/UPATSTVO.md`. It replaces building a separate export for every wish.

It only reads. It has three tools: look at a table, prepare an Excel file, read a section of the user guide. The database refuses changes while it looks
(`SET TRANSACTION READ ONLY`). Without a key it is off: nothing is sent, and the menu does not show it.

## Turn it on (once)

It works with **Groq** (free, chosen because the budget is very low), with **Claude** (paid per use, stronger), or with both; the
command recognises which key it is. When the day's limit is used up, the next one answers by itself:

1. Groq, openai/gpt-oss-120b
2. Groq, openai/gpt-oss-20b: the same key; Groq counts each model's limit separately. Free.
3. Claude, only if you also put in a Claude key: run `setup` a second time. Paid, up to the monthly limit.

Under the answer, "Погледнати податоци" says when a backup answered. More Groq keys do not help: the limit is for the whole
account, and Groq's rules forbid several accounts for more limits (console.groq.com/docs/legal/ai-policy).

1. Groq: at **console.groq.com** make an account for the brigade. Do not add a card: then nothing can be charged.
   - Data Controls → turn on **Zero Data Retention**.
   - Settings → Limits (console.groq.com/settings/limits): the models **openai/gpt-oss-120b** and **openai/gpt-oss-20b** must be allowed.
   - API Keys → Create API Key (`gsk_...`).

   Claude, instead or as the last backup: platform.claude.com, credit under Billing (at least $5), key (`sk-ant-...`), a spending limit there too.

   The key is a password: do not send it in chats or e-mail (not to Claude either).
2. On the server:
   ```bash
   sudo bppz-assistant setup
   ```
   It asks for the key (not shown while typing), restarts the system and checks that the model answers.
3. The round button in the corner of every page (or menu → **Асистент** for the full page).

Other commands: `check` (says which ones work), `off` (`off groq`, `off claude`: only that key), and only for Claude `limit 20` (dollars per month, default 20).
The server needs internet (api.groq.com or api.anthropic.com); nothing has to be opened in the router.

## What leaves the PC

The questions go to Groq (USA). By its own documentation it does not keep them, except up to 30 days for abuse and fault checks;
Zero Data Retention turns that off too. (Claude: Anthropic, USA, keeps them 30 days.) See QUESTIONS.md 33.

| Sent | Stays on the PC |
|---|---|
| The question as typed; names of employees become codes, `[V12]`; long numbers (phone, ЕМБГ) become `[број]` | Names of employees. They are put back on the screen and in the Excel files |
| Tables: fires by time, municipality, cause, damage; hours; vehicles and trips; who is on duty (as codes) | Addresses and locations of fires, descriptions, who leads, drivers, notes, service numbers |
| Absences as one number of hours per code; annual and paid leave by date | That someone is on sick leave: only how many such absences there are |
| The user's role and shift | The user's name, religion and community, scans, passwords |

Limits of this: a name typed in small letters, in Latin letters, misspelled, or only a first name is not recognised and
is sent as typed. So is anything about citizens. The page says so next to the button. With the codes, hours per
person are still personal data in the legal sense (pseudonymised).

Everyone gets only what their own role shows on the pages: a shift commander their own shift. Checked in our code
(`asistent/podatoci.py`), not by the assistant, and again when an Excel file is downloaded.
Used by: administrators, the Commandant, shift commanders (`accounts/roles.py`, `ASSISTANT`).

## Good to know

- Numbers come from the same calculations as the pages. The assistant can still misread a question: under each answer
  "Погледнати податоци" lists the tables and periods it used. Check important numbers on the page itself.
- What is not recorded (fuel, for example) it cannot answer.
- Measured on 23.12.2026 with the real Groq (free plan) on invented data, 21 prepared questions with known
  answers, openai/gpt-oss-120b: 19 were answered, 18 of them right when last asked. Wrong: the number of sick leaves (3 instead of 1); corrected
  afterwards, **not asked again**. Not asked, because the day's limit was used up: kilometres of a vehicle, active fires. Several
  right answers came only after corrections in our code (weekday, "the most", the guide, fires per month). Its Macedonian is
  understandable, with small mistakes. qwen/qwen3.8-27b was tried as the backup and not taken: it gave kilometres and sick leaves
  without looking at any data, and repeated the same wrong call.
- The backup, openai/gpt-oss-20b, was asked all 21 questions the same day: 18 right the first time. "Add October to the Excel",
  "who is on duty on Saturday" and "who has the most night hours" (a wrong count) came right only after corrections in our code, and
  they were asked again with the same words, so new questions can still go wrong. Its Macedonian is weaker and its how-to answers
  less exact. After these corrections openai/gpt-oss-120b was **not asked again** (its day was used up); the automatic tests pass.
- An answer with numbers for which no data was looked at is sent back once and, if it happens again, not shown.
- Limits seen that day: 8,000 tokens per minute, 100 requests and 200,000 tokens per day. That is about 30 questions a day for the
  whole brigade. Half of the answers came within 24 s, the slowest in 107 s; nearly all of it is waiting for the minute's limit.
- Groq's free limits are per minute and per day for the whole brigade. When a minute is used up the assistant waits by itself; when
  the day is used up the backup answers; when that is used up too, it says so. A long table is sent only in part (totals are always of all rows; the Excel file is always complete).
  Groq can change or end the free plan at any time: then only the assistant stops.
- Claude: $4 per million tokens in, $20 out, by estimate a few US cents per question. The Commandant and administrators see the
  month's total under the questions. Above the monthly limit no new questions are taken until the 1st.
- Conversations are kept 90 days, each visible only to the person who asked. Questions and Excel files are in the activity log
  (which tables, not the text).
- No internet, no credit or a used-up limit: the page says so; everything else in the system works.

## The pop-up, and why it looks like this

Wide screen (from 1280 px): docked on the right, the page makes room, and it stays open from page to page. Laptop: a window
in the corner. Phone: the whole screen. The last two close when another page opens. The conversation goes on in all of them.

- GitLab made its assistant a side panel on every page so that it can "follow the user around":
  https://handbook.gitlab.com/handbook/engineering/architecture/design-documents/ai_panel
- W3C: an open chat window can hide the field someone is in; one way out is that it "displaces existing content":
  https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html
- SAP prefers docked, because floating elements can cover important ones (read only as a search extract):
  https://www.sap.com/design-system/btp/patterns/generative-ai/ai-placement/usage

## For the developer

The pop-up (`static/js/asistent-prozorec.js`) asks for the same addresses as the full page with the header `X-Prozorec`
and gets only the content (`templates/asistent/_prozorec_sodrzina.html`).

`asistent/podatoci.py` the tables, what may be sent (SEND / STAFF / HERE) · `maska.py` names ↔ codes · `usluga.py` Groq and Claude ·
`razgovor.py` the conversation, rules, limits · `views.py` pages and Excel. A new table is one entry in `SOURCES`; mark every column with personal data
HERE. Tests use a fake server (`ASISTENT_API_BASE`), never the real one.

The conversation runs on this PC, so the records and queries stay here. With Claude: if the model
declines a question, Anthropic may answer it with another of its models (`fallbacks`); this costs a little more.
