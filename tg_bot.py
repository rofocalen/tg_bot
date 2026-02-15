import telebot
import sqlite3
import random
from telebot import TeleBot, types

TOKEN = "8434116009:AAFMgotJ3Vl0T4kOEWV4IdZuPUk5yOGJTOE"
bot = TeleBot(TOKEN)

COMMON_WORDS = [
    ("проницательность", "perspicacity"),
    ("последствия", "aftermath"),
    ("неоднозначный", "equivocal"),
    ("пустошь", "wasteland"),
    ("предвзятость", "bias"),
    ("пагубно", "detrimentally"),
    ("непреклонный", "inflexible"),
    ("осуществимо", "feasibly"),
    ("неизбежно", "inevitably"),
    ("всеобъемлющий", "comprehensive")
]

user_tests = {}
user_states = {}

def init_db():
    conn = sqlite3.connect('words.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, words TEXT DEFAULT '')''')
    conn.commit()
    conn.close()

def get_user_words(user_id):
    conn = sqlite3.connect('words.db')
    c = conn.cursor()
    c.execute("SELECT words FROM users WHERE user_id=?", (user_id,))
    result = c.fetchone()
    user_words = []
    if result and result[0]:
        try:
            user_words = eval(result[0])
        except:
            pass
    conn.close()
    return user_words

def get_test_words():
    """Возвращает 10 случайных слов из COMMON_WORDS"""
    return random.sample(COMMON_WORDS, 10)

def get_distractors(correct_eng):
    """Получить 3 неправильных варианта из COMMON_WORDS"""
    distractors = []
    for rus, eng in COMMON_WORDS:
        if eng != correct_eng and eng not in distractors:
            distractors.append(eng)
        if len(distractors) == 3:
            break
    return distractors

def add_word(user_id, rus, eng):
    conn = sqlite3.connect('words.db')
    c = conn.cursor()
    c.execute("SELECT words FROM users WHERE user_id=?", (user_id,))
    result = c.fetchone()
    user_words = []
    if result and result[0]:
        try:
            user_words = eval(result[0])
        except:
            pass
    if (rus, eng) not in user_words:
        user_words.append((rus, eng))
    c.execute("INSERT OR REPLACE INTO users (user_id, words) VALUES (?, ?)", (user_id, str(user_words)))
    conn.commit()
    conn.close()

def delete_word(user_id, rus_to_delete):
    conn = sqlite3.connect('words.db')
    c = conn.cursor()
    c.execute("SELECT words FROM users WHERE user_id=?", (user_id,))
    result = c.fetchone()
    user_words = []
    if result and result[0]:
        try:
            user_words = eval(result[0])
        except:
            pass
    updated_words = [(r, e) for r, e in user_words if r != rus_to_delete]
    c.execute("INSERT OR REPLACE INTO users (user_id, words) VALUES (?, ?)", (user_id, str(updated_words)))
    conn.commit()
    conn.close()

def get_main_menu():
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    markup.add("Тест", "Добавить слово")
    markup.add("Удалить слово")
    return markup

def get_test_keyboard(options):
    markup = types.ReplyKeyboardMarkup(row_width=1, one_time_keyboard=True, resize_keyboard=True)
    for option in options:
        markup.add(option)
    markup.add("Прервать тест")
    return markup

@bot.message_handler(commands=['start'])
def start(message):
    init_db()
    bot.send_message(message.chat.id, "Привет! Хотите улучшить свой английский? Выберите действие ниже:", 
                    reply_markup=get_main_menu(), parse_mode='Markdown')

@bot.message_handler(func=lambda m: m.text == "Тест")
def start_test(message):
    user_id = message.from_user.id
    
    # Очищаем предыдущий тест если был
    if user_id in user_tests:
        del user_tests[user_id]
    
    # Берем 10 слов только из COMMON_WORDS
    test_words = get_test_words()
    user_tests[user_id] = {
        'questions': test_words, 
        'current': 0, 
        'wrong': [], 
        'attempts': 0
    }
    next_question(message)

def next_question(message):
    user_id = message.from_user.id
    if user_id not in user_tests:
        return
        
    test = user_tests[user_id]
    if test['current'] >= len(test['questions']):
        show_results(message)
        return
        
    rus, correct_eng = test['questions'][test['current']]
    
    # Получаем 3 неправильных варианта ИЗ COMMON_WORDS
    distractors = get_distractors(correct_eng)
    options = [correct_eng] + distractors
    random.shuffle(options)
    
    markup = get_test_keyboard(options)
    
    progress = f"[{test['current']+1}/{len(test['questions'])}]"
    bot.send_message(
        message.chat.id, 
        f"🇷🇺 **{rus}**\n\n{progress}\nВыберите перевод:", 
        reply_markup=markup, 
        parse_mode='MarkdownV2'
    )

@bot.message_handler(func=lambda m: m.from_user.id in user_tests)
def handle_test_answer(message):
    user_id = message.from_user.id
    test = user_tests[user_id]
    rus, correct = test['questions'][test['current']]
    
    if message.text == "Прервать тест":
        del user_tests[user_id]
        bot.send_message(message.chat.id, "Тест прерван.", reply_markup=get_main_menu())
        return
    
    if message.text == correct:
        bot.send_message(message.chat.id, "✅ **Отлично!**", parse_mode='Markdown')
        test['current'] += 1
        test['attempts'] = 0
        next_question(message)
    else:
        test['attempts'] += 1
        if test['attempts'] >= 2:
            bot.send_message(message.chat.id, f"❌ **Правильно: {correct}**\nПродолжаем...", parse_mode='Markdown')
            test['wrong'].append((rus, correct))
            test['current'] += 1
            test['attempts'] = 0
            next_question(message)
        else:
            bot.send_message(message.chat.id, "❌ **Неправильно!** Попробуйте еще раз.", parse_mode='Markdown')

def show_results(message):
    user_id = message.from_user.id
    test = user_tests[user_id]
    correct_count = test['current'] - len(test['wrong'])
    
    # НЕ показываем результаты если все правильно
    if correct_count == len(test['questions']) and len(test['wrong']) == 0:
        del user_tests[user_id]
        bot.send_message(message.chat.id, "🎉 **Отлично! Все правильно!**", reply_markup=get_main_menu(), parse_mode='Markdown')
        return
    
    result = f"""🎉 **Тест завершен!**
✅ Правильных: {correct_count}/{len(test['questions'])}
❌ Ошибок: {len(test['wrong'])}"""
    
    if test['wrong']:
        result += "\n\n**Повтор ошибок:**\n"
        for rus, eng in test['wrong']:
            result += f"🇷🇺 {rus} → **{eng}**\n"
    
    del user_tests[user_id]
    bot.send_message(message.chat.id, result, reply_markup=get_main_menu(), parse_mode='Markdown')

@bot.message_handler(func=lambda m: m.text == "Добавить слово")
def add_word_step1(message):
    if message.from_user.id in user_tests:
        del user_tests[message.from_user.id]
    user_states[message.from_user.id] = {'waiting_for': 'rus'}
    markup = types.ForceReply(selective=True)
    bot.send_message(message.chat.id, "🇷🇺 Введите русское слово:", reply_markup=markup)

@bot.message_handler(func=lambda m: m.from_user.id in user_states and user_states[m.from_user.id]['waiting_for'] == 'rus')
def add_word_step2(message):
    user_id = message.from_user.id
    rus = message.text.strip()
    user_states[user_id]['waiting_for'] = 'eng'
    user_states[user_id]['rus_word'] = rus
    markup = types.ForceReply(selective=True)
    bot.send_message(message.chat.id, "🇬🇧 Введите английское слово:", reply_markup=markup)

@bot.message_handler(func=lambda m: m.from_user.id in user_states and user_states[m.from_user.id]['waiting_for'] == 'eng')
def add_word_step3(message):
    user_id = message.from_user.id
    rus = user_states[user_id]['rus_word']
    eng = message.text.strip()
    
    add_word(user_id, rus, eng)
    del user_states[user_id]
    
    bot.send_message(message.chat.id, f"✅ **{rus}** → **{eng}**\nДобавлено!", 
                    reply_markup=get_main_menu(), parse_mode='Markdown')

@bot.message_handler(func=lambda m: m.text == "Удалить слово")
def delete_word_step1(message):
    if message.from_user.id in user_tests:
        del user_tests[message.from_user.id]
    user_id = message.from_user.id
    words = get_user_words(user_id)
    
    if not words:
        bot.send_message(message.chat.id, 
                        "📭 У вас нет добавленных слов для удаления!", 
                        reply_markup=get_main_menu())
        return
    
    word_list = "\n".join([f"{i+1}. 🇷🇺 {r} → {e}" for i, (r, e) in enumerate(words)])
    user_states[user_id] = {'waiting_for': 'delete'}
    bot.send_message(message.chat.id, f"**Ваши слова:**\n{word_list}\n\nОтправьте русское слово для удаления:", 
                    reply_markup=get_main_menu(), parse_mode='Markdown')

@bot.message_handler(func=lambda m: m.from_user.id in user_states and user_states[m.from_user.id]['waiting_for'] == 'delete')
def delete_word_step2(message):
    user_id = message.from_user.id
    rus_to_delete = message.text.strip()
    user_words = get_user_words(user_id)
    
    if any(r == rus_to_delete for r, _ in user_words):
        delete_word(user_id, rus_to_delete)
        bot.send_message(message.chat.id, f"✅ **{rus_to_delete}** удалено!", 
                        reply_markup=get_main_menu(), parse_mode='Markdown')
    else:
        bot.send_message(message.chat.id, f"❌ Слово **'{rus_to_delete}'** не найдено!", 
                        reply_markup=get_main_menu(), parse_mode='Markdown')
    
    del user_states[user_id]

@bot.message_handler(func=lambda m: True)
def fallback(message):
    if message.from_user.id not in user_tests:
        bot.send_message(message.chat.id, "Выберите действие из меню:", reply_markup=get_main_menu())

if __name__ == '__main__':
    print("Бот запущен!")
    bot.infinity_polling()
