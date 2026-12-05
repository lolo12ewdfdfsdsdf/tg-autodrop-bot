import json
import sqlite3
import time
import urllib.request
import urllib.parse

# === НАСТРОЙКИ ===
BOT_TOKEN = "ВСТАВЬ_СЮДА_ТОКЕН_ОТ_BOTFATHER"
ADMIN_ID = 123456789  # Вставь сюда свой числовой Telegram ID (узнать можно у @userinfobot)
API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"


def init_db():
    conn = sqlite3.connect("keys.db")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS codes (
            code TEXT PRIMARY KEY,
            content TEXT NOT NULL,
            used_by INTEGER DEFAULT NULL
        )
    """)
    conn.commit()
    conn.close()


def tg_request(method: str, params: dict = None):
    url = f"{API_URL}/{method}"
    data = urllib.parse.urlencode(params).encode("utf-8") if params else None
    req = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def send_message(chat_id: int, text: str):
    tg_request("sendMessage", {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML"
    })


def handle_message(msg: dict):
    chat_id = msg["chat"]["id"]
    user = msg.get("from", {})
    username = f"@{user['username']}" if user.get("username") else str(chat_id)
    text = msg.get("text", "").strip()

    if not text:
        return

    # Команда старта
    if text.startswith("/start"):
        send_message(
            chat_id,
            "👋 <b>Привет! Это бот автовыдачи цифровых товаров.</b>\n\n"
            "Отправь мне <b>код получения</b>, который ты получил после покупки, "
            "и я сразу пришлю твою инструкцию или ключ."
        )
        return

    # Админ-команда: добавить новый код (/add КОД | Текст выдачи)
    if text.startswith("/add ") and chat_id == ADMIN_ID:
        try:
            payload = text[5:].split("|", 1)
            code = payload[0].strip()
            content = payload[1].strip()
            conn = sqlite3.connect("keys.db")
            conn.execute("INSERT OR REPLACE INTO codes (code, content, used_by) VALUES (?, ?, NULL)", (code, content))
            conn.commit()
            conn.close()
            send_message(chat_id, f"✅ Код <code>{code}</code> успешно добавлен в базу!")
        except Exception:
            send_message(chat_id, "❌ Формат: <code>/add КОД | Текст инструкции или ключа</code>")
        return

    # Проверка кода покупателем
    conn = sqlite3.connect("keys.db")
    cur = conn.cursor()
    cur.execute("SELECT content, used_by FROM codes WHERE code = ?", (text,))
    row = cur.fetchone()

    if not row:
        send_message(chat_id, "❌ Неверный или несуществующий код. Проверь правильность ввода и попробуй снова.")
        conn.close()
        return

    content, used_by = row
    if used_by is not None and used_by != chat_id:
        send_message(chat_id, "⚠️ Этот код уже был активирован другим пользователем.")
        conn.close()
        return

    # Выдача товара и пометка кода использованным
    cur.execute("UPDATE codes SET used_by = ? WHERE code = ?", (chat_id, text))
    conn.commit()
    conn.close()

    send_message(chat_id, f"🎉 <b>Спасибо за покупку! Вот твой заказ:</b>\n\n{content}")

    # Уведомление продавцу
    if ADMIN_ID:
        send_message(ADMIN_ID, f"💰 Выдан заказ по коду <code>{text}</code> покупателю {username}!")


def main():
    init_db()
    print("🤖 Бот автовыдачи запущен...")
    offset = 0
    while True:
        try:
            updates = tg_request("getUpdates", {"offset": offset, "timeout": 20})
            for item in updates.get("result", []):
                offset = item["update_id"] + 1
                if "message" in item:
                    handle_message(item["message"])
        except Exception as e:
            print(f"Ошибка соединения: {e}")
            time.sleep(3)


if __name__ == "__main__":
    main()
