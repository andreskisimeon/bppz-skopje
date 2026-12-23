# Telegram bot: new fires to the squad on duty

When a fire is entered in Активни пожари, the bot sends it to the Telegram group of the fire's shift (the form
fills in the squad on duty at the "Пријавен" time): type, address, municipality, time, shift, who leads,
firefighters, vehicles, description, a navigation link, a link to the fire in the system, and a map pin.
Only new fires are sent, not later edits or status changes (decided 13.12.2026). The fire's page shows whether it
was sent, with a button to send it again.

The message goes through Telegram's servers (outside the PC): see docs/QUESTIONS.md 30. Without a token the
program sends nothing and shows nothing about Telegram.

The server needs internet (api.telegram.org); nothing has to be opened in the router.

## Set up (once, about 10 minutes)

1. **Make the bot.** In Telegram, open **@BotFather** → `/newbot` → a name (e.g. `БППЗ Скопје пожари`) and a
   username ending in `bot` (e.g. `bppz_skopje_bot`). BotFather answers with a **token** (`12345678:AA...`).
   The token is a password: do not send it in chats or e-mail (not to Claude either).
2. **Add the bot to each squad's group** (4 groups, one per shift): group name → Add members → the bot's
   username. Then write in each group: `/start@<bot username>`.
3. **Run the guided setup on the server:**
   ```bash
   sudo bppz-telegram setup
   ```
   - It asks for the token (not shown while typing; paste with a right click, then Enter).
   - It lists the groups the bot is in and asks, for each, which shift it is (1–4; Enter skips it).
   - It sends a test message to the group of the shift on duty right now.
   Run it again any time to add a group or change which shift a group is (Enter keeps the token).
4. **Try it:** enter a test fire in the system and delete it afterwards.

The separate commands still exist: `token`, `groups`, `set <shift> <id>`, `test <shift>`, `check`, `off`.

## Good to know

- Who sees the messages: everyone in the group. Keep the groups closed (only the shift's members) and remove
  people who leave the shift.
- A group that becomes a "supergroup" in Telegram gets a new id: the bot follows it by itself.
- Bot removed from a group, or no internet: the fire is saved anyway; its page says "Не е испратено" and why.
  Fix it, then press "Испрати сега" on the fire.
- "Можеби е испратено": Telegram got the message but its answer did not come back in time. Look in the group before
  sending again. Two clicks on the button send once.
- Stop sending: `sudo bppz-telegram off`. A new token (e.g. if it leaked: @BotFather → `/revoke`): run
  `sudo bppz-telegram token` again.
- The group of a shift can also be changed in Администрација → Смени.
- The "Пожарот во системот" link opens only on the brigade network or through Tailscale (`sudo bppz-tailscale`);
  the text, the navigation link and the pin work anywhere.
- A description longer than 3000 characters is cut in the message (Telegram's limit); the full text is in the
  system. If the message went out but the pin did not, the fire's page says "Испратено без пин".
