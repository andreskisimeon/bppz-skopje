# Telegram bot: new fires to the squad on duty

When a fire is entered in Активни пожари, the bot sends it to the Telegram group of the fire's shift (the form
fills in the squad on duty at the "Пријавен" time): type, address, municipality, time, shift, who leads,
firefighters, vehicles, description, a navigation link, a link to the fire in the system, and a map pin.
Only new fires are sent, not later edits or status changes (decided 13.12.2026). The fire's page shows whether it
was sent, with a button to send it again.

The message goes through Telegram's servers (outside the PC): see docs/QUESTIONS.md 30. Without a token the
program sends nothing and shows nothing about Telegram.

The server needs internet (api.telegram.org); nothing has to be opened in the router.

## Set up (once, about 15 minutes)

1. **Make the bot.** In Telegram, open **@BotFather** → `/newbot` → a name (e.g. `БППЗ Скопје пожари`) and a
   username ending in `bot` (e.g. `bppz_skopje_bot`). BotFather answers with a **token** (`12345678:AA...`).
   The token is a password: do not send it in chats or e-mail.
2. **Put the token on the server** (it is not shown while typing; paste with a right click):
   ```bash
   sudo bppz-telegram token
   ```
   It ends with `Token OK: bot @...`.
3. **Add the bot to each squad's group** (4 groups, one per shift; make them if they do not exist). In the group:
   name → Add members → the bot's username. Then write in the group: `/start@<bot username>`.
4. **Find the groups' ids:**
   ```bash
   sudo bppz-telegram groups
   ```
   Prints e.g. `-1001234567890   Смена 1`.
5. **Give each shift its group:**
   ```bash
   sudo bppz-telegram set 1 -1001234567890
   ```
   (same for 2, 3, 4). `sudo bppz-telegram check` shows all four.
6. **Test:**
   ```bash
   sudo bppz-telegram test 1
   ```
   The group gets a test message. Then enter a test fire in the system with shift 1 and delete it afterwards.

## Good to know

- Who sees the messages: everyone in the group. Keep the groups closed (only the shift's members) and remove
  people who leave the shift.
- A group that becomes a "supergroup" in Telegram gets a new id: the bot follows it by itself.
- Bot removed from a group, or no internet: the fire is saved anyway; its page says "Не е испратено" and why.
  Fix it, then press "Испрати сега" on the fire.
- Stop sending: `sudo bppz-telegram off`. A new token (e.g. if it leaked: @BotFather → `/revoke`): run
  `sudo bppz-telegram token` again.
- The group of a shift can also be changed in Администрација → Смени.
- The "Пожарот во системот" link opens only on the brigade network or through Tailscale (`sudo bppz-tailscale`);
  the text, the navigation link and the pin work anywhere.
- A description longer than 3000 characters is cut in the message (Telegram's limit); the full text is in the
  system. If the message went out but the pin did not, the fire's page says "Испратено без пин".
