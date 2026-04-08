import json
import os
import random
import re
import uuid
import time
import urllib.parse
import urllib.request
from pathlib import Path

from facts_data import FACTS
from flags_data import get_country_flag


API_URL = "https://api.telegram.org/bot{token}/{method}"
OFFSET_FILE = Path("bot_state.json")
USED_FACTS_FILE = Path("used_facts.json")
DEBUG_LOG_FILE = Path("debug.log")


COUNTRY_ALIASES = {
    "оаэ": "ОАЭ",
    "юар": "ЮАР",
    "сша": "США",
    "южная корея": "Южная Корея",
    "корея": "Южная Корея",
    "новая зеландия": "Новая Зеландия",
    "шри ланка": "Шри-Ланка",
    "британия": "Великобритания",
    "англия": "Великобритания",
}


def load_json(path: Path, default):
    if not path.exists():
        return default

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def save_json(path: Path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def log_debug(message: str):
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    DEBUG_LOG_FILE.write_text(
        (DEBUG_LOG_FILE.read_text(encoding="utf-8") if DEBUG_LOG_FILE.exists() else "")
        + f"[{timestamp}] {message}\n",
        encoding="utf-8",
    )


def api_call(token: str, method: str, params=None):
    params = params or {}
    query = urllib.parse.urlencode(params)
    url = API_URL.format(token=token, method=method)
    if query:
        url = f"{url}?{query}"

    with urllib.request.urlopen(url, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def normalize_country_name(value: str) -> str:
    return " ".join(value.lower().replace("ё", "е").split())


def normalize_command_token(token: str) -> str:
    return token.split("@", 1)[0].lower()


def build_country_index():
    index = {}
    for country in FACTS:
        index[normalize_country_name(country)] = country

    for alias, country in COUNTRY_ALIASES.items():
        index[normalize_country_name(alias)] = country

    return index


COUNTRY_INDEX = build_country_index()


def format_country_name(country: str) -> str:
    return f"{get_country_flag(country)} {country}"


def build_bot_usernames(token: str):
    usernames = set()
    configured = os.getenv("TELEGRAM_BOT_USERNAME")
    if configured:
        usernames.add(configured.lower().lstrip("@"))

    try:
        response = api_call(token, "getMe")
        username = response.get("result", {}).get("username")
        if username:
            usernames.add(username.lower())
    except Exception:
        pass

    return usernames


def parse_country_argument(text: str):
    parts = text.strip().split(maxsplit=1)
    if len(parts) < 2:
        return None

    candidate = normalize_country_name(parts[1])
    return COUNTRY_INDEX.get(candidate)


def parse_mentioned_country(text: str, bot_usernames: set[str]):
    lowered = text.lower()
    for username in bot_usernames:
        mention = f"@{username}"
        if mention not in lowered:
            continue

        cleaned = re.sub(rf"@{re.escape(username)}", " ", lowered, flags=re.IGNORECASE)
        cleaned = cleaned.replace("факт", " ")
        cleaned = cleaned.replace("fact", " ")
        candidate = normalize_country_name(cleaned)
        if not candidate:
            return None
        return COUNTRY_INDEX.get(candidate)

    return None


def get_unused_fact(country: str, used_facts: dict):
    facts = FACTS[country]
    used = set(used_facts.get(country, []))
    available_indexes = [index for index in range(len(facts)) if index not in used]

    if not available_indexes:
        return None

    selected_index = random.choice(available_indexes)
    used_facts.setdefault(country, []).append(selected_index)
    return facts[selected_index]


def get_random_country_with_facts(used_facts: dict):
    countries = list(FACTS.keys())
    random.shuffle(countries)

    for country in countries:
        used = set(used_facts.get(country, []))
        if len(used) < len(FACTS[country]):
            return country

    return None


def build_help_message():
    return (
        "Я присылаю интересные факты о странах на русском.\n\n"
        "Команды:\n"
        "/start - краткая инструкция\n"
        "/fact - случайная страна и новый факт\n"
        "/fact страна - факт о конкретной стране\n"
        "/countries - список стран\n\n"
        "В группе можно вызывать меня так:\n"
        "@FactAtlas_bot\n"
        "@FactAtlas_bot Япония\n"
        "/fact@FactAtlas_bot Исландия"
    )


def build_fact_message(country: str, fact: str):
    return f"Страна: {format_country_name(country)}\n\nИнтересный факт:\n{fact}"


def send_message(token: str, chat_id: int, text: str):
    api_call(
        token,
        "sendMessage",
        {
            "chat_id": chat_id,
            "text": text,
        },
    )


def answer_inline_query(token: str, inline_query_id: str, results: list[dict]):
    api_call(
        token,
        "answerInlineQuery",
        {
            "inline_query_id": inline_query_id,
            "results": json.dumps(results, ensure_ascii=False),
            "cache_time": 0,
            "is_personal": True,
        },
    )


def send_random_or_country_fact(token: str, chat_id: int, country: str | None, used_facts: dict):
    if country is None:
        country = get_random_country_with_facts(used_facts)
        if country is None:
            send_message(
                token,
                chat_id,
                "Я уже выдал все сохраненные факты. Добавь новые факты в базу, и я продолжу.",
            )
            return False

    fact = get_unused_fact(country, used_facts)
    if fact is None:
        send_message(
            token,
            chat_id,
            f"По стране {format_country_name(country)} факты закончились. Добавь новые, чтобы я мог продолжить.",
        )
        return False

    send_message(token, chat_id, build_fact_message(country, fact))
    return True


def get_inline_fact(country: str | None, used_facts: dict):
    if country is None:
        country = get_random_country_with_facts(used_facts)
        if country is None:
            return None, None

    fact = get_unused_fact(country, used_facts)
    if fact is None:
        return None, None

    return country, fact


def build_inline_results(query_text: str, used_facts: dict):
    query_text = query_text.strip()
    country = COUNTRY_INDEX.get(normalize_country_name(query_text)) if query_text else None
    selected_country, fact = get_inline_fact(country, used_facts)

    if selected_country is None or fact is None:
        return [
            {
                "type": "article",
                "id": str(uuid.uuid4()),
                "title": "Факты временно закончились",
                "description": "Добавь новые факты в базу бота",
                "input_message_content": {
                    "message_text": "Факты временно закончились. Добавь новые в базу бота."
                },
            }
        ], False

    title = format_country_name(selected_country)
    message_text = build_fact_message(selected_country, fact)
    description = fact[:100]
    if len(fact) > 100:
        description += "..."

    results = [
        {
            "type": "article",
            "id": str(uuid.uuid4()),
            "title": f"Интересный факт: {title}",
            "description": "Факт появится после отправки в чат",
            "input_message_content": {
                "message_text": message_text,
            },
        }
    ]
    return results, True


def handle_message(token: str, message: dict, used_facts: dict, bot_usernames: set[str]):
    chat_id = message["chat"]["id"]
    text = message.get("text", "").strip()
    chat_type = message.get("chat", {}).get("type", "unknown")
    log_debug(f"message chat_type={chat_type} chat_id={chat_id} text={text!r}")

    if not text:
        log_debug("skip: empty text")
        return False

    parts = text.split(maxsplit=1)
    command_token = normalize_command_token(parts[0])

    if command_token == "/start":
        log_debug("action: /start")
        send_message(token, chat_id, build_help_message())
        return False

    if command_token == "/countries":
        log_debug("action: /countries")
        countries = "\n".join(
            f"- {format_country_name(country)}" for country in sorted(FACTS.keys())
        )
        send_message(token, chat_id, f"Доступные страны:\n{countries}")
        return False

    if command_token == "/fact":
        country = parse_country_argument(text)
        if country is None and len(parts) > 1:
            log_debug(f"action: /fact unknown country text={text!r}")
            send_message(
                token,
                chat_id,
                "Не смог распознать страну. Используй /countries, чтобы посмотреть доступные варианты.",
            )
            return False

        log_debug(f"action: /fact country={country!r}")
        return send_random_or_country_fact(token, chat_id, country, used_facts)

    if bot_usernames and any(f"@{username}" in text.lower() for username in bot_usernames):
        country = parse_mentioned_country(text, bot_usernames)
        log_debug(f"action: mention country={country!r}")
        return send_random_or_country_fact(token, chat_id, country, used_facts)

    log_debug("skip: no matching command")
    return False


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("Не задана переменная окружения TELEGRAM_BOT_TOKEN")

    state = load_json(OFFSET_FILE, {"offset": 0})
    used_facts = load_json(USED_FACTS_FILE, {})
    bot_usernames = build_bot_usernames(token)

    while True:
        try:
            response = api_call(
                token,
                "getUpdates",
                {
                    "timeout": 30,
                    "offset": state["offset"],
                },
            )

            for update in response.get("result", []):
                update_keys = ",".join(sorted(k for k in update.keys() if k != "update_id"))
                log_debug(f"update_id={update.get('update_id')} keys={update_keys}")
                state["offset"] = update["update_id"] + 1
                message = update.get("message")
                if not message:
                    if "inline_query" in update:
                        inline_query = update["inline_query"]
                        log_debug(
                            f"inline_query id={inline_query.get('id')} query={inline_query.get('query', '')!r}"
                        )
                        results, changed = build_inline_results(
                            inline_query.get("query", ""),
                            used_facts,
                        )
                        answer_inline_query(token, inline_query["id"], results)
                        if changed:
                            save_json(USED_FACTS_FILE, used_facts)
                    if "edited_message" in update:
                        edited = update["edited_message"]
                        log_debug(f"edited_message text={edited.get('text', '')!r}")
                    if "channel_post" in update:
                        post = update["channel_post"]
                        log_debug(f"channel_post text={post.get('text', '')!r}")
                    if "my_chat_member" in update:
                        member = update["my_chat_member"]
                        chat = member.get("chat", {})
                        log_debug(
                            f"my_chat_member chat_id={chat.get('id')} title={chat.get('title', '')!r}"
                        )
                    log_debug("skip: update without message")
                    continue

                changed = handle_message(token, message, used_facts, bot_usernames)
                if changed:
                    save_json(USED_FACTS_FILE, used_facts)

            save_json(OFFSET_FILE, state)
        except Exception as error:
            log_debug(f"error: {error}")
            print(f"Ошибка: {error}")
            time.sleep(5)


if __name__ == "__main__":
    main()
