"""
The AI services the assistant talks to: Groq (free plan) and Claude, whichever keys are set (docs/ASISTENT.md). When the
day's limit of one is used up, the next one in `services()` answers.

Both give the same small interface: `ask` returns a Step, `add_results` hands back what the tools found. The rest of the
assistant does not know which one is used.
"""

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from decimal import Decimal

import anthropic
from django.conf import settings

BAD_KEY = "Клучот за асистентот не важи. Администраторот нека го провери на серверот: sudo bppz-assistant check"
BUSY = "Премногу прашања во моментов. Обидете се за една минута."
SLOW = "Асистентот не одговори навреме. Обидете се повторно."
NO_LINK = "Нема врска со асистентот. Проверете го интернетот. Сè друго во системот работи."
DOWN = "Услугата на асистентот е преоптоварена. Обидете се за неколку минути."
FAILED = "Асистентот не можеше да одговори. Обидете се повторно."
TOO_LONG = "Одговорот е предолг. Поставете потесно прашање, на пр. за еден месец или една смена."


class AssistantError(Exception):
    """Shown to the user."""


@dataclass
class Call:
    id: str
    name: str
    input: object  # a dict, or what the service sent when it was not one


@dataclass
class Step:
    text: str = ""
    calls: list = field(default_factory=list)
    cost: Decimal = Decimal(0)
    problem: str = ""  # why there is no answer, for the user


class Claude:
    """Anthropic's API, paid per use."""

    shown_as = "Claude (Anthropic, САД)"
    free = False
    model = "claude-opus-5-6"
    max_sent = 60_000  # characters of one table
    # USD per million tokens: input, cache write, cache read, output. Another model (a fallback): the second line.
    prices, other_prices = (4, 5, 0.2, 20), (5, 6.25, 0.5, 25)

    def __init__(self):
        self.api = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, base_url=settings.ASISTENT_API_BASE or None,
                                       timeout=90, max_retries=1)

    def begin(self, rules, about, tools, history, deadline):
        self.system = [{"type": "text", "text": rules, "cache_control": {"type": "ephemeral"}}, {"type": "text", "text": about}]
        self.tools = [{"name": t["name"], "description": t["description"], "input_schema": t["schema"]} for t in tools]
        self.messages = history

    def ask(self, last):
        r = self.api.beta.messages.create(
            model=self.model, max_tokens=12000, system=self.system, tools=self.tools, messages=self.messages,
            tool_choice={"type": "none"} if last else {"type": "auto"}, output_config={"effort": "medium"},
            cache_control={"type": "ephemeral"}, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        step = Step(cost=self.cost(r))
        if r.stop_reason == "tool_use" and not last:
            step.calls = [Call(b.id, b.name, b.input) for b in r.content if b.type == "tool_use"]
            self.messages.append({"role": "assistant", "content": r.content})
        elif r.stop_reason == "refusal":
            step.problem = "Асистентот не може да одговори на ова прашање. Поставете го поинаку."
        elif r.stop_reason == "max_tokens":
            step.problem = TOO_LONG
        else:
            step.text = "\n\n".join(b.text for b in r.content if b.type == "text").strip()
        return step

    def add_results(self, results):
        self.messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": call.id, "content": content, **({} if ok else {"is_error": True})}
            for call, ok, content in results]})

    def send_back(self, answer, note, must_look=True):
        """The answer is not accepted; say why and let it try again."""
        self.messages += [{"role": "assistant", "content": answer}, {"role": "user", "content": note}]

    def cost(self, response):
        """USD for one answer. With a fallback the declined attempt is listed too: every attempt is counted."""
        usage, total = response.usage, Decimal(0)
        for u in usage.iterations or [usage]:
            price = self.prices if (getattr(u, "model", None) or response.model) == self.model else self.other_prices
            counts = (u.input_tokens, u.cache_creation_input_tokens, u.cache_read_input_tokens, u.output_tokens)
            total += sum(Decimal(str(p)) * (n or 0) for p, n in zip(price, counts)) / 1_000_000
        return total

    def check(self):
        self.api.models.retrieve(self.model)  # free: no question is asked

    @staticmethod
    def explain(err):
        if isinstance(err, anthropic.AuthenticationError | anthropic.PermissionDeniedError):
            return BAD_KEY
        if isinstance(err, anthropic.PaymentRequiredError) or "credit balance" in str(err).lower():
            return "Нема средства на сметката за асистентот (Claude Console). Јавете се на администраторот."
        if isinstance(err, anthropic.RateLimitError):
            return BUSY
        if isinstance(err, anthropic.APITimeoutError):
            return SLOW
        if isinstance(err, anthropic.APIConnectionError):
            return NO_LINK
        if isinstance(err, anthropic.APIStatusError) and err.status_code >= 500:
            return DOWN
        return FAILED


class GroqError(Exception):
    """status 0: no connection, -1: no answer in time."""

    def __init__(self, status, message="", code="", wait=None):
        super().__init__(f"{status} {code} {message}".strip())
        self.status, self.message, self.code, self.wait = status, message, code, wait
        self.day_used_up = status == 429 and bool(re.search(r"per day|\b[RT]PD\b", message))
        self.blocked = code.startswith("model_permission")  # switched off in the Groq account
        sizes = re.search(r"Limit (\d+),.*Requested (\d+)", message)
        self.too_large = status == 413 or bool(status == 429 and sizes and int(sizes[2]) > int(sizes[1]))


class Groq:
    """
    Groq's free plan. The limits are small (tokens per minute and per day, for the whole key), so one table is sent only
    in part (the totals are always for all of it) and a full minute is waited out instead of giving up.
    """

    shown_as = "Groq (САД)"
    free = True
    model = "openai/gpt-oss-120b"
    effort = "medium"  # how much it thinks
    max_sent = 4_500
    max_answer = 2_500  # tokens, with the thinking; counted in the limit per minute

    def begin(self, rules, about, tools, history, deadline):
        self.messages = [{"role": "system", "content": f"{rules}\n\n{about}"}, *history]
        self.tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                        "parameters": _loose(t["schema"])}} for t in tools]
        self.deadline = deadline
        self.must_look = False

    def ask(self, last):
        body = {"model": self.model, "messages": self.messages, "tools": self.tools, "tool_choice": "none" if last else "required" if self.must_look else "auto",
                "max_completion_tokens": self.max_answer, "reasoning_effort": self.effort, "temperature": 0.2}
        choice = self.patiently(body)["choices"][0]
        self.must_look = False
        message, calls = choice["message"], []
        for c in message.get("tool_calls") or [] if not last else []:
            try:
                given = json.loads(c["function"]["arguments"] or "{}")
            except ValueError:
                given = None
            calls.append(Call(c["id"], c["function"]["name"], given))
        if calls:
            keep = {k: message[k] for k in ("content", "reasoning", "tool_calls") if message.get(k)}
            self.messages.append({"role": "assistant", **keep})
            return Step(calls=calls)
        if choice.get("finish_reason") == "length":
            return Step(problem=TOO_LONG)
        return Step(text=(message.get("content") or "").strip())

    def add_results(self, results):
        self.messages += [{"role": "tool", "tool_call_id": call.id, "content": content if ok else f"ERROR: {content}"}
                          for call, ok, content in results]

    def send_back(self, answer, note, must_look=True):
        self.messages += [{"role": "assistant", "content": answer}, {"role": "user", "content": note}]
        self.must_look = must_look
        while not must_look and self.shrink():  # it was too long: the totals are enough
            pass

    def patiently(self, body):
        """Wait when the minute's limit is used up; once more when the service stumbles."""
        again = 2
        while True:
            try:
                return self.request("chat/completions", body)
            except GroqError as err:
                left = self.deadline - time.monotonic()
                if err.too_large:  # more than a whole minute's limit: waiting never helps
                    if not self.shrink():
                        raise
                    continue
                if err.status == 429 and not err.day_used_up and err.wait is not None and err.wait < min(left, 90):
                    time.sleep(err.wait + 0.5)
                    continue
                if again and left > 0 and (err.code == "tool_use_failed" or err.status >= 500):
                    again -= 1
                    time.sleep(1)
                    if err.code == "tool_use_failed":  # the same mistake again otherwise
                        self.messages.append({"role": "user", "content": f"[System note: your tool call was refused: {err.message[:500]}]"})
                    continue
                raise

    def shrink(self):
        """Drop the rows of the oldest table that still has them; its totals stay. Without any left: its earlier thinking."""
        for m in self.messages:
            if m["role"] == "tool" and '"redovi": [' in m["content"]:
                data = json.loads(m["content"])
                del data["redovi"]
                m["content"] = json.dumps({**data, "napomena": "Редовите се тргнати за да има место."}, ensure_ascii=False)
                return True
        thoughts = [m.pop("reasoning") for m in self.messages if m.get("reasoning")]  # its own, only to save it work
        return bool(thoughts)

    def request(self, path, body=None):
        request = urllib.request.Request(
            f"{settings.ASISTENT_API_BASE or 'https://api.groq.com'}/openai/v1/{path}",
            json.dumps(body, ensure_ascii=False).encode() if body else None,
            {"Authorization": f"Bearer {settings.GROQ_API_KEY}", "Content-Type": "application/json", "User-Agent": "bppz"})
        try:
            with urllib.request.urlopen(request, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8", "replace")
            try:
                error = json.loads(raw)["error"]
                message, code = str(error.get("message", "")), str(error.get("code", ""))
            except (ValueError, KeyError, TypeError, AttributeError):
                message, code = raw[:300], ""
            raise GroqError(err.code, message, code, _seconds(err.headers.get("retry-after"))) from None
        except TimeoutError:
            raise GroqError(-1) from None
        except (urllib.error.URLError, OSError, ValueError) as err:
            raise GroqError(-1 if isinstance(getattr(err, "reason", None), TimeoutError) else 0, str(err)) from None

    def check(self):
        """The model answers at all: an account can have the key right and the model switched off. Uses a few tokens."""
        self.request("chat/completions", {"model": self.model, "max_completion_tokens": 50, "reasoning_effort": "low",
                                          "messages": [{"role": "user", "content": "1"}]})

    @staticmethod
    def explain(err):
        if not isinstance(err, GroqError):
            return FAILED
        if err.blocked:
            return "Моделот не е дозволен во сметката на Groq. Администраторот нека провери на серверот: sudo bppz-assistant check"
        if err.status in (401, 403):
            return BAD_KEY
        if err.too_large:
            return "Прашањето бара премногу податоци одеднаш. Прашајте за пократок период или една смена, или побарајте Excel."
        if err.day_used_up:
            return "Бесплатниот дневен лимит на асистентот е потрошен. Обидете се подоцна или утре. Сè друго во системот работи."
        return {429: BUSY, -1: SLOW, 0: NO_LINK}.get(err.status, DOWN if err.status >= 500 else FAILED)


class GroqBackup(Groq):
    """
    A smaller model with the same key: Groq counts the limits of each model separately. (More accounts for more limits
    are against Groq's rules.) Not qwen/qwen3.8-27b: it made numbers up and repeated the same wrong call, docs/ASISTENT.md.
    """

    model = "openai/gpt-oss-20b"
    max_sent = 3_000  # it gets lost in long tables


def _loose(schema):
    """
    Groq refuses a call that does not fit the schema, and the assistant never learns why. So the rules go into the
    descriptions, and our own checks (podatoci.py), which explain what is wrong, decide.
    """
    out = {k: v for k, v in schema.items() if k not in ("enum", "additionalProperties", "required")}
    if "enum" in schema:
        out["description"] = " ".join(filter(None, [schema.get("description"), "One of: " + ", ".join(map(str, schema["enum"])) + "."]))
    if schema.get("type") == "integer":
        out["type"] = ["integer", "string"]
    if "properties" in schema:
        out["properties"] = {k: _loose(v) for k, v in schema["properties"].items()}
    if "items" in schema:
        out["items"] = _loose(schema["items"])
    return out


def _seconds(value):
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return None


def services():
    """In the order they are tried. Empty: the assistant is off."""
    return ([Groq, GroqBackup] if settings.GROQ_API_KEY else []) + ([Claude] if settings.ANTHROPIC_API_KEY else [])


def shown_as():
    """Everyone the text may be sent to."""
    return " или ".join(dict.fromkeys(s.shown_as for s in services()))


def use_next(err):
    """This service can't answer today, another one may. Other failures are shown: they need repair or a second try."""
    return isinstance(err, GroqError) and (err.day_used_up or err.blocked)


def explain(err):
    return (Groq if isinstance(err, GroqError) else Claude).explain(err)
