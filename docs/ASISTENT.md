# The assistant (Асистент)

People ask in their own words; it answers in Macedonian from the system's records and makes Excel files on request
(hours for pay of all shifts, hours of the vehicles, any statistics report). It also explains how to use the system,
from `docs/UPATSTVO.md`. It replaces building a separate export for every wish.

It only reads. It has two tools: look at a table, prepare an Excel file. The database refuses changes while it looks
(`SET TRANSACTION READ ONLY`). Without a key it is off: nothing is sent, and the menu does not show it.

## Turn it on (once)

1. At **platform.claude.com** (Claude Console) make an account for the brigade, add credit (Billing) and make a key
   (API keys). This is billed per use and is separate from a Claude subscription. Set a spending limit there too.
   The key is a password: do not send it in chats or e-mail (not to Claude either).
2. On the server:
   ```bash
   sudo bppz-assistant setup
   ```
   It asks for the key (not shown while typing), restarts the system and checks the key. The check is free.
3. The round button in the corner of every page (or menu → **Асистент** for the full page).

Other commands: `check` (key, spent this month), `limit 20` (dollars per month, default 20), `off`.
The server needs internet (api.anthropic.com); nothing has to be opened in the router.

## What leaves the PC

The questions go to Anthropic (USA), which keeps them for a limited time (30 days for this model). See QUESTIONS.md 33.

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
- Price: $4 per million tokens in, $20 out. An estimate, not yet measured: a few US cents per question. The Commandant and administrators see the
  month's total under the questions. Above the monthly limit no new questions are taken until the 1st.
- Conversations are kept 90 days, each visible only to the person who asked. Questions and Excel files are in the activity log
  (which tables, not the text).
- No internet or no credit: the page says so; everything else in the system works.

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

`asistent/podatoci.py` the tables, what may be sent (SEND / STAFF / HERE) · `maska.py` names ↔ codes · `razgovor.py` the
conversation, rules, price, limits · `views.py` pages and Excel. A new table is one entry in `SOURCES`; mark every column with personal data
HERE. Tests use a fake server (`ASISTENT_API_BASE`), never the real one.

The conversation runs on this PC with the Messages API, so the records and queries stay here. If the model
declines a question, Anthropic may answer it with another of its models (`fallbacks`); this costs a little more.
