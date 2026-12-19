# -*- coding: utf-8 -*-
"""Avito -> Telegram monitor для GitHub Actions."""
import json, os, re, time, random
import requests

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHATS = [c.strip() for c in os.environ.get("CHATS", "").split(",") if c.strip()]
CONFIG = "config.json"
STATE = "state.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

def load_config():
    with open(CONFIG, encoding="utf-8") as f:
        return json.load(f)["monitors"]

def load_state():
    if os.path.exists(STATE):
        try:
            with open(STATE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_state(st):
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)

def send(text):
    for chat in CHATS:
        try:
            requests.post(
                "https://api.telegram.org/bot" + BOT_TOKEN + "/sendMessage",
                json={"chat_id": chat, "text": text,
                      "disable_web_page_preview": False},
                timeout=20,
            )
        except Exception as e:
            print("Telegram error:", e)

def get_items(url):
    r = requests.get(url, headers=HEADERS, timeout=20)
    if r.status_code == 429:
        raise RuntimeError("Avito: 429, слишком часто")
    r.raise_for_status()
    html = r.text
    items = {}
    id_re = re.compile(r'"id":(\d{8,}),"urlPath":"([^"]*)"[^}]*?"title":"((?:[^"\\]|\\.)*)"')
    for m in id_re.finditer(html):
        iid, path, title = m.group(1), m.group(2), m.group(3)
        try:
            title = json.loads('"' + title + '"')
        except Exception:
            pass
        price = ""
        seg = html[m.end():m.end() + 2000]
        pm = re.search(r'"price":"?([\d ]+)', seg)
        if pm:
            price = pm.group(1).replace(" ", "") + " руб."
        items[iid] = {"title": title, "url": "https://www.avito.ru" + path,
                      "price": price}
    return items

def main():
    monitors = load_config()
    state = load_state()
    first_run = not state
    for mon in monitors:
        url = mon["url"]
        if "avito.ru" not in url:
            print("Пропущен не-Avito URL:", url)
            continue
        try:
            items = get_items(url)
        except Exception as e:
            print("Ошибка парсинга", url, e)
            time.sleep(30 + random.uniform(0, 15))
            continue
        seen = set(state.get(url, []))
        for iid, it in items.items():
            if iid in seen:
                continue
            if not first_run:
                send("🆕 <b>" + it["title"] + "</b>\n💰 " + it["price"] + "\n" + it["url"])
            seen.add(iid)
        state[url] = sorted(seen)[-500:]
        time.sleep(5 + random.uniform(0, 10))
    save_state(state)
    print("Готово. Отслеживается:", len(state), "мониторов")

if __name__ == "__main__":
    main()
