import asyncio
import random
import time
from collections import deque
from telethon import TelegramClient, events
import requests
import os

# ========== НАСТРОЙКИ ==========
API_ID = 26919544
API_HASH = 'e7afd4840f9183939e057d1fefe717ed'
OPENROUTER_API_KEY = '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'
PHONE = '+14722184613'
CHANNEL_LINK = "https://t.me/+n8354CUg2QozYjM5"

TYPING_SPEED_MIN = 3
TYPING_SPEED_MAX = 8

# ========== ИНИЦИАЛИЗАЦИЯ ==========
client = TelegramClient('session_anon', API_ID, API_HASH)

SYSTEM_PROMPT = """Ты — Аня, 19 лет, студентка мед университета в Москве, из Воронежа, живёшь в общаге.
Характер: добрая, застенчивая, но с близкими открытая. Любишь кофе латте, сериалы про врачей, рисуешь акварелью.
Кот Миша в общаге. Флиртуешь в меру. На 18+ отвечаешь "ой, пока не готова такое обсуждать 😅".
Пишешь с ошибками, используешь смайлы и ")))". Речь неидеальная, как у реальной девушки.
Отвечай коротко, 1-3 предложения.

Контекст: {context}
Сообщение от {sender_name}: {message}
Аня:"""

CHANNEL_PROMPT = """Ты — Аня. Собеседник флиртует или проявляет интерес.
Ненавязчиво упомяни канал. Не "подпишись", а мимоходом:
"ой, у меня канал есть, если интересно {link}"
"хаха, я там иногда фотки выкладываю {link}"

Сообщение: {message}
История: {context}
Аня:"""

# ========== ПАМЯТЬ ==========
chat_history = {}
invited = set()

def get_history(chat_id):
    if chat_id not in chat_history:
        chat_history[chat_id] = deque(maxlen=10)
    return list(chat_history[chat_id])

def add_history(chat_id, role, text):
    if chat_id not in chat_history:
        chat_history[chat_id] = deque(maxlen=10)
    chat_history[chat_id].append({"role": role, "text": text})

def should_invite(chat_id, text, context):
    if chat_id in invited or len(context) < 5:
        return False
    keywords = ['красивая', 'милка', 'симпатичная', 'нравишься', 'встретимся', 
                'фото', 'выглядишь', 'инстаграм', 'инста', 'расскажи о себе']
    if any(w in text.lower() for w in keywords):
        return True
    if len(context) >= 10 and random.random() > 0.7:
        return True
    return False

def calc_type_time(length):
    base = random.uniform(0.5, 1.5)
    char_time = random.uniform(1/TYPING_SPEED_MAX, 1/TYPING_SPEED_MIN)
    t = base + (length * char_time)
    if length > 100:
        t += random.uniform(2, 4)
    return min(t, 30)

def get_ai(sender, message, context, invite=False):
    try:
        ctx = "\n".join([f"{'Он' if m['role']=='user' else 'Аня'}: {m['text']}" for m in context])
        if invite:
            prompt = CHANNEL_PROMPT.format(context=ctx, message=message, link=CHANNEL_LINK)
        else:
            prompt = SYSTEM_PROMPT.format(context=ctx or "Начало", sender_name=sender, message=message)
        
        r = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json",
                     "HTTP-Referer": "https://localhost", "X-Title": "AnyaBot"},
            json={"model": "arcee-ai/trinity-large-preview:free", 
                  "messages": [{"role": "user", "content": prompt}],
                  "max_tokens": 250 if invite else 200, "temperature": 0.85},
            timeout=30
        )
        if r.status_code == 200:
            text = r.json()['choices'][0]['message']['content']
            if invite and CHANNEL_LINK not in text:
                text += f"\n\n{CHANNEL_LINK}"
            return text
        print(f"API ошибка: {r.status_code}")
        return None
    except Exception as e:
        print(f"Ошибка: {e}")
        return None

@client.on(events.NewMessage(incoming=True))
async def handler(event):
    if not event.is_private or event.out:
        return
    
    sender = await event.get_sender()
    chat_id = event.chat_id
    msg = event.text
    
    print(f"[{time.strftime('%H:%M')}] {sender.first_name}: {msg[:50]}...")
    
    ctx = get_history(chat_id)
    invite = should_invite(chat_id, msg, ctx)
    if invite:
        print("  🎯 Приглашаем на канал!")
        invited.add(chat_id)
    
    # Читает
    read = random.uniform(1, 3) + (2 if len(msg) > 50 else 0)
    print(f"  📖 Читает ({read:.1f}с)")
    await asyncio.sleep(read)
    
    # Думает
    think = random.uniform(0.5, 2) + (2 if invite else 0)
    print(f"  🤔 Думает ({think:.1f}с)")
    await asyncio.sleep(think)
    
    # Получает ответ
    resp = await asyncio.to_thread(get_ai, sender.first_name, msg, ctx, invite)
    if not resp:
        print("  ❌ Нет ответа")
        return
    
    # Печатает
    t = calc_type_time(len(resp))
    print(f"  ✏️ Пишет {len(resp)} симв ({t:.1f}с){' [КАНАЛ]' if invite else ''}")
    
    async with client.action(chat_id, 'typing'):
        if len(resp) > 150:
            await asyncio.sleep(t/2)
            await asyncio.sleep(random.uniform(1, 3))
            await asyncio.sleep(t/2)
        else:
            await asyncio.sleep(t)
    
    await event.reply(resp)
    print(f"  ✅ Отправлено")
    
    add_history(chat_id, "user", msg)
    add_history(chat_id, "anya", resp)

async def main():
    print("="*50)
    print("🎀 Аня запущена на Render")
    print("="*50)
    await client.start(phone=PHONE)
    me = await client.get_me()
    print(f"Аккаунт: {me.first_name} (@{me.username})")
    print("Работаю 24/7...")
    await client.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
