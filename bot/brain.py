"""Мозг ИИ-администратора: YandexGPT, а без ключа — запасной режим на правилах.

Модель отвечает строго JSON: {"reply": текст клиенту, "intent": info|book|pm|human, "query": что ищем в прайсе}.
Запись, слоты и перманент ведёт код, а не модель: так бот не выдумает время и цены.
"""
import json, re
from pathlib import Path
from common import env, http, SALON, price_text, norm

URL = 'https://llm.api.cloud.yandex.net/foundationModels/v1/completion'      # старый API YandexGPT
URL_RESPONSES = 'https://ai.api.cloud.yandex.net/v1/responses'                # AI Studio, OpenAI-совместимый

SYN = {'маник': 'маникюр', 'ногт': 'маникюр', 'педик': 'педикюр', 'стриж': 'стрижка', 'подстри': 'стрижка', 'окраш': 'окрашивание',
       'покрас': 'окрашивание', 'ресниц': 'ресниц', 'бров': 'бров', 'массаж': 'массаж', 'чистк': 'чистка', 'пилинг': 'пилинг',
       'лазер': 'лазер', 'макияж': 'макияж', 'прическ': 'причес', 'укладк': 'укладка', 'уход': 'уход', 'сфер': 'сфера'}


def find_services(services, query, limit=8):
    """Простой поиск по прайсу: совпадения слов и корней."""
    q = norm(query)
    keys = {v for k, v in SYN.items() if k in q} | {w for w in q.split() if len(w) > 3}
    scored = []
    for s in services:
        text = norm(s['name'] + ' ' + s.get('cat', ''))
        sc = sum(2 if k in norm(s['name']) else 1 for k in keys if k[:5] in text)
        if sc:
            scored.append((sc, len(s['name']), s))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [s for _, _, s in scored[:limit]]


# Phrases that qualify a booking request as a request for advice.
def needs_advice(text):
    return bool(re.search(r'на что(?:\s|$)|что (?:нибудь|нибуд|то)\b|посовет|подобрать|помоги.{0,6}выбр|что (?:лучше|выбрать|подойдет)|сначала.{0,18}(?:узна|уточн)|пока не (?:готов|решил)|не хочу запис|не записывай|како[ймуюяеих]+ (?:машинк|аппарат|оборудован|техник)|сколько стоит', norm(text)))


def system_prompt(services):
    lines, cur = [], None
    for s in services:
        if s.get('cat') != cur:
            cur = s.get('cat'); lines.append(f'\n## {cur}')
        lines.append(f'- [ID {s["id"]}] {s["name"]} — {price_text(s["price"])}' + (f', {s["minutes"]} мин' if s.get('minutes') else ''))
    return f"""Ты — администратор салона красоты «{SALON['name']}» ({SALON['address']}, {SALON['hours']}, тел. {SALON['phone']}).
Пиши по-русски, тепло и коротко: 1–3 предложения, без канцелярита, можно 1 эмодзи.
Используй ТОЛЬКО факты ниже. Не придумывай скидки, акции, имена мастеров, отзывы и свободное время. Если не знаешь — предложи связаться с администратором.
Отвечай строго одним JSON-объектом без пояснений:
{{"reply": "текст клиенту", "intent": "info|book|pm|human", "query": "точное название выбранной услуги или поисковый запрос", "service_id": "ID выбранной услуги из прайса либо null"}}
Главная задача — помочь принять решение. Дай содержательный ответ на сам вопрос, учитывай предыдущие реплики. Общие профессиональные советы по стилю допустимы. Если просят выбрать, предложи один конкретный вариант и объясни почему. Если совет для двоих — подбери каждому. Не переспрашивай уже известное. Максимум один уточняющий вопрос, только если он поможет точнее ответить.
«Хочу записаться на что-нибудь, чтобы выглядеть красиво на свидании» означает ПОДБОР, intent info. Предложи конкретный образ, например мягкие волны и лёгкий макияж, поясни, как адаптировать его под пожелания. Не предлагай расписание вместо консультации.
О технике отличай метод работы от оборудования. Если клиент спрашивает о машинках или аппаратах, скажи, какие сведения подтверждены. Если бренд или модель не указаны, скажи это прямо; при необходимости уточни, для какой процедуры интересует оборудование. Не выдумывай марки, насадки, стандарты обработки и характеристики салона. Можешь пояснить в общем, от чего зависит выбор инструмента.
- info: подбор, сравнение, цены, оборудование, любые вопросы до решения записаться. «Давайте» после предложения подобрать образ означает продолжить подбор. Не вставляй ссылки на запись.
При согласии на предложенную конкретную процедуру («давайте этот», «да, этот образ») возьми её ID из прайса по контексту. «Макияж + причёска» — комплекс, отдельный макияж — другая услуга. Если выбор неоднозначен, уточни один раз с intent info и service_id null. Не говори, что запись оформлена.
- book: клиент явно просит оформить запись или посмотреть свободные часы либо соглашается в ответ на прямое предложение выбрать время. Ответь одной фразой, кнопка расписания появится автоматически.
- pm: только если просит передать заявку мастеру перманента.
- human: клиент просит человека или оставляет жалобу. На сложный вопрос сначала ответь в пределах известных фактов.
{Path(__file__).with_name('knowledge.txt').read_text(encoding='utf-8')}
Онлайн-запись: {SALON['book_url']}. Карта: {SALON['map_url']}. Мессенджеры: {SALON['messengers']}. Школа красоты: {SALON['school']}.
Прайс салона:{''.join(chr(10) + l for l in lines)}"""


class Brain:
    def __init__(self, services):
        self.key, self.folder = env('YANDEX_API_KEY'), env('YANDEX_FOLDER_ID')
        self.model = env('YANDEX_MODEL', 'aliceai-llm')
        self.services = services
        self.sys = system_prompt(services)
        self.ai = bool(self.key and self.folder)

    def ask(self, text, history):
        if self.ai:
            try:
                return self._yandex(text, history, needs_advice(text))
            except Exception as e:
                print('YandexGPT недоступен, отвечаю по правилам:', e)
        return self._rules(text)

    def _yandex(self, text, history, advice=False):
        """Новый OpenAI-совместимый API AI Studio (модель Alice AI LLM); если не ответил — старый API YandexGPT."""
        instructions = self.sys + ('\nСейчас клиент консультируется. Дай совет по его вопросу, intent info, без перехода к записи.' if advice else '')
        hdr = {'Authorization': f'Api-Key {self.key}', 'x-folder-id': self.folder}
        code, r = http('POST', URL_RESPONSES, headers=hdr, data={
            'model': f'gpt://{self.folder}/{self.model}', 'instructions': instructions, 'temperature': 0.2, 'max_output_tokens': 600,
            'input': [{'role': h['role'], 'content': h['text']} for h in history[-20:]] + [{'role': 'user', 'content': text}]})
        raw = ''
        if code == 200:
            raw = r.get('output_text') or ''.join(c.get('text', '') for o in r.get('output', []) if isinstance(o, dict)
                                                 for c in (o.get('content') or []) if isinstance(c, dict))
        if not raw:
            print('Responses API:', code, str(r)[:200], '— пробую старый API')
            msgs = [{'role': 'system', 'text': instructions}] + history[-20:] + [{'role': 'user', 'text': text}]
            code, r = http('POST', URL, headers=hdr, data={
                'modelUri': f'gpt://{self.folder}/{env("YANDEX_MODEL_OLD", "yandexgpt/latest")}',
                'completionOptions': {'stream': False, 'temperature': 0.2, 'maxTokens': '600'}, 'messages': msgs})
            if code != 200:
                raise RuntimeError(f'{code} {r}')
            raw = r['result']['alternatives'][0]['message']['text']
        m = re.search(r'\{.*\}', raw, re.S)
        try:
            out = json.loads(m.group(0)) if m else {}
        except json.JSONDecodeError:
            out = {}
        out.setdefault('reply', raw if not m else 'Подскажу! Уточните, пожалуйста, вопрос 🙂')
        out.setdefault('intent', 'info'); out.setdefault('query', '')
        if advice:
            out['intent'] = 'info'
        return out

    def _rules(self, text):
        t = norm(text)
        if re.search(r'машинк|оборудован|аппарат|на какой технике', t):
            return {'intent': 'info', 'reply': 'У меня нет подтверждённого списка моделей оборудования. Для какой процедуры вы уточняете? Точную марку можно проверить у мастера по телефону ' + SALON['phone'] + '.'}
        if needs_advice(text) and 'свидан' in t:
            return {'intent': 'info', 'reply': 'Для свидания я бы выбрала мягкую укладку с прядями у лица: она выглядит естественно и оставляет образ лёгким. Какой длины у вас волосы?'}
        if re.search(r'перман|татуаж|тату|пудров|межресн', t):
            return {'intent': 'pm', 'query': '', 'reply': 'Перманентный макияж мастер согласует лично — задам пару вопросов и передам ей.'}
        if re.search(r'адрес|где вы|как добрат|находит', t):
            return {'intent': 'info', 'query': '', 'reply': f'Наш адрес: {SALON["address"]}, работаем {SALON["hours"]}. Маршрут: {SALON["map_url"]}'}
        if re.search(r'человек|администратор|позвон|жалоб', t):
            return {'intent': 'human', 'query': '', 'reply': 'Соединю с администратором.'}
        found = find_services(self.services, text, 5)
        if re.search(r'запис|свободн.{0,12}(врем|окн)|окошк', t) and not needs_advice(text):
            return {'intent': 'book', 'query': text, 'reply': 'С радостью запишу! Выберите услугу:'}
        if found:
            lst = '\n'.join(f'• {s["name"]} — {price_text(s["price"])}' for s in found)
            return {'intent': 'info', 'query': text, 'reply': f'Нашла в прайсе:\n{lst}\n\nЗаписать вас?'}
        return {'intent': 'info', 'query': '', 'reply': 'Я помогу записаться, подскажу цены и адрес. Напишите, какая услуга интересует — например «маникюр» или «окрашивание».'}
