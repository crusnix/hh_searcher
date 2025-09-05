import requests
import streamlit as st
from bs4 import BeautifulSoup
import os
import openai
import json
from dotenv import load_dotenv
import time
from urllib.parse import urlencode, unquote_plus
import re
import string
from urllib.parse import quote_plus

load_dotenv()
CERT_PATH = "/etc/ssl/certs/fortebank_full_chain.pem"

"""
proxy_url = "http://@headproxy03.fortebank.com:8080"
proxies = {
   'http': proxy_url,
   'https': proxy_url,
}
"""

PROXY_HOST = "headproxy03.fortebank.com"
PROXY_PORT = "8080"
proxy_url = f"http://{PROXY_HOST}:{PROXY_PORT}"

# 2. Create a single dictionary for all request arguments
REQUEST_ARGS = {
    "proxies": {
        "http": proxy_url,
        "https": proxy_url,
    },
    "verify": CERT_PATH,  # The crucial part to prevent SSLError
    "timeout": (10, 30) # Good practice to have timeouts
}
print(f"DEBUG: Using request arguments: {REQUEST_ARGS}")

# --- Эти функции можно оставить без изменений ---
def get_access_token():
    #token = os.getenv("ACCESS_TOKEN")
    CHARS_TO_STRIP = string.whitespace + "\"' "
    
    # Get the raw value from the environment
    raw_token = os.getenv("ACCESS_TOKEN")
    print(f"DEBUG: Access token retrieved: {raw_token})")
    if not raw_token:
        st.error("Токен доступа ACCESS_TOKEN не найден в .env файле.")
        return None
    token = raw_token.strip(CHARS_TO_STRIP)
    token = "USERLJM7M3Q0GHJPT50680H1KQ71N202HRTJD52DGDVUJSN8JOBJG10D541PRIG0"
    print(f"DEBUG: Access token retrieved: {token})")

    return token

def get_current_user_info():
    access_token = get_access_token()
    if not access_token: return None
    headers = {"Authorization": f"Bearer {access_token}", "User-Agent": "ForteTalent/1.3 (ddemeubay@fortebank.com)"}
    url = "https://api.hh.ru/me"
    
    print("DEBUG: Calling get_current_user_info...")
    response = requests.get(url, headers=headers, **REQUEST_ARGS)
    print(f"DEBUG: get_current_user_info response status: {response.status_code}")
    if response.status_code != 200:
        print(f"DEBUG: get_current_user_info error response: {response.text}")
    if response.status_code == 200:
        return response.json()
    return None

# hh_api_integration_v2.py

@st.cache_data(show_spinner="Загрузка справочника регионов Казахстана...")
def get_area_dictionary():
    """
    Загружает и кэширует справочник регионов ТОЛЬКО для Казахстана.
    Преобразует древовидную структуру в плоский словарь для selectbox.
    """
    try:
        
        print(f"DEBUG: Calling get_area_dictionary ...")
        response = requests.get("https://api.hh.ru/areas", **REQUEST_ARGS)
        print(f"DEBUG: get_area_dictionary response status: {response.status_code}")
        response.raise_for_status()
        all_countries = response.json()
        
        # 1. Находим объект "Казахстан" в общем списке
        kazakhstan_node = next((country for country in all_countries if country['id'] == '40'), None)

        if not kazakhstan_node:
            st.error("Не удалось найти Казахстан в справочнике регионов HH.ru.")
            return {"Астана": "160", "Алматы": "159"} # Fallback

        area_dict = {}

        def parse_kz_area_node(node):
            """Рекурсивная функция для парсинга регионов внутри Казахстана."""
            # Добавляем в словарь и города, и области
            area_dict[node['name']] = node['id']
            if 'areas' in node and node['areas']:
                for sub_area in node['areas']:
                    parse_kz_area_node(sub_area)

        # 2. Запускаем рекурсивный парсинг только для дочерних регионов Казахстана
        for region in kazakhstan_node['areas']:
            parse_kz_area_node(region)
            
        # 3. Добавляем сам "Казахстан" как опцию для поиска по всей стране
        area_dict[kazakhstan_node['name']] = kazakhstan_node['id']

        # Сортируем словарь по ключам (названиям) для удобства
        return dict(sorted(area_dict.items()))
    
    except requests.exceptions.RequestException as e:
        st.error(f"Не удалось загрузить список регионов: {e}")
        # Возвращаем базовый словарь в случае ошибки
        return {
            "Астана": "160",
            "Алматы": "159",
            "Казахстан": "40"
        }
    
def get_managers(employer_id="24761"):
    access_token = get_access_token()
    if not access_token: return []
    headers = {"Authorization": f"Bearer {access_token}", "User-Agent": "ForteTalent/1.3 (ddemeubay@fortebank.com)"}
    url = f"https://api.hh.ru/employers/{employer_id}/managers"
    print(f"DEBUG: Calling get_managers for employer_id {employer_id}...")
    response = requests.get(url, headers=headers, **REQUEST_ARGS)
    print(f"DEBUG: get_managers response status: {response.status_code}")
    if response.status_code == 200:
        data = response.json().get('items', [])
        print(f"DEBUG: Found {len(data)} managers.")
        return data
    else:
        print(f"DEBUG: get_managers error response: {response.text}")
        return []

def get_active_vacancies(manager_ids, employer_id="24761"):
    access_token = get_access_token()
    if not access_token: return []
    headers = {"Authorization": f"Bearer {access_token}", "User-Agent": "ForteTalent/1.3 (ddemeubay@fortebank.com)"}
    all_vacancies = []
    print(f"DEBUG: Calling get_active_vacancies for manager_ids: {manager_ids}")
    for manager_id in manager_ids:
        url = f"https://api.hh.ru/employers/{employer_id}/vacancies/active"
        params = {"page": 0, "per_page": 50, "manager_id": manager_id}

        response = requests.get(url, headers=headers, params=params, **REQUEST_ARGS)
        print(f"DEBUG: get_active_vacancies for manager {manager_id} status: {response.status_code}")
        if response.status_code == 200:
            vacancies = response.json().get('items', [])
            print(f"DEBUG: Found {len(vacancies)} vacancies for manager {manager_id}.")
            all_vacancies.extend(vacancies)
        else:
            print(f"DEBUG: get_active_vacancies for manager {manager_id} error: {response.text}")
    print(f"DEBUG: Total active vacancies found: {len(all_vacancies)}")
    return all_vacancies

def get_vacancy_details(vacancy_id):
    url = f"https://api.hh.ru/vacancies/{vacancy_id}"
    headers = {"User-Agent": "ForteTalent/1.3 (ddemeubay@fortebank.com)"}
    for attempt in range(3):
        try:
            response = requests.get(url, headers=headers, **REQUEST_ARGS)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            if attempt < 2: time.sleep(2)
            else: st.error(f"Не удалось получить детали вакансии: {e}")
    return None

def clean_vacancy_description(html_description):
    """
    Очищает описание: изолирует русский блок, удаляет шаблоны и форматирует.
    """
    if not html_description: return "", ""
    soup = BeautifulSoup(html_description, 'html.parser')
    text_content = soup.get_text(separator='\n', strip=True)

    # 1. Найти начало русского блока
    russian_start_keywords = ['Обязанности', 'Требования']
    start_pos = -1
    for keyword in russian_start_keywords:
        match = re.search(r'\b' + re.escape(keyword) + r'\b', text_content, re.IGNORECASE)
        if match:
            pos = match.start()
            if start_pos == -1 or pos < start_pos: start_pos = pos
    
    if start_pos != -1: text_content = text_content[start_pos:]

    # 2. Найти конец русского блока (начало казахского дубля)
    kazakh_start_keywords = ['Міндеттері', 'Талаптар']
    end_pos = -1
    for keyword in kazakh_start_keywords:
        match = re.search(r'\b' + re.escape(keyword) + r'\b', text_content, re.IGNORECASE)
        if match:
            pos = match.start()
            if end_pos == -1 or pos < end_pos: end_pos = pos

    if end_pos != -1: text_content = text_content[:end_pos]

    # 3. Удалить рекламные блоки
    pattern_about = re.compile(r"(Что такое ForteBank\?).*?(?=(Обязанности|Требования))", re.DOTALL | re.IGNORECASE)
    pattern_perks = re.compile(r"(Став частью команды Forte).*$", re.DOTALL | re.IGNORECASE)
    cleaned_text = re.sub(pattern_about, '', text_content)
    cleaned_text = re.sub(pattern_perks, '', cleaned_text)
    
    cleaned_text = re.sub(r'\n\s*\n', '\n', cleaned_text).strip()
    
    # 4. Форматирование
    html_version = cleaned_text
    headers_to_format = ['Обязанности', 'Требования', 'Что мы предлагаем', 'Условия', 'Наш стэк']
    for header in headers_to_format:
        pattern = re.compile(f'({re.escape(header)})\s*:', re.IGNORECASE)
        replacement = f'<br><strong>{header}:</strong>'
        html_version = pattern.sub(replacement, html_version)

    html_version = html_version.replace('\n', '<br>')
    html_version = re.sub(r'(<br>\s*){2,}', '<br>', html_version)
    
    return cleaned_text, html_version

@st.cache_data(show_spinner="Анализ вакансии с помощью AI...")
def generate_keywords_with_openai(vacancy_name, cleaned_vacancy_text):
    """
    Вызывает кастомный DMZ-эндпоинт для анализа вакансии и генерации ключевых слов.
    Использует прямые 'requests' вызовы, а не библиотеку OpenAI.
    """
    #dmz_url = os.getenv("OPENAI_DMZ_URL")
    dmz_url = "https://dl-ai-dev-app01-uv01.fortebank.com/openai/v1"
    # This model name should likely be set in your .env file as well
    model_name = os.getenv("OPENAI_MODEL", "gpt-4.1-mini") 

    if not dmz_url:
        st.error("URL для DMZ (OPENAI_DMZ_URL) не найден в .env файле.")
        return None

    full_text_for_ai = f"Название: {vacancy_name}\n\nОписание:\n{cleaned_vacancy_text}"
    
    system_prompt = """
    Ты — эксперт-рекрутер. Проанализируй вакансию и верни JSON-объект.
    ЗАДАЧА: Максимально полно и точно заполни два поля: must_have и optional, фокусируясь ТОЛЬКО на профессиональных навыках и технологиях.

    ИНСТРУКЦИИ:
    - Используй короткие, атомарные термины (1-2 слова). Например, 'Python', а не 'Опыт работы с Python'.
    - Используй английские термины, только если они есть в вакансии, иначе — использую только русский язык.
    - Не используй синонимы или альтернативные формулировки, только точные термины из вакансии.
    - Не добавляй ничего, что не указано в вакансии.
    - 'must_have': ТОЛЬКО самые критичные, ключевые технологии и навыки. Без них невозможно выполнять работу.
    - 'optional': Вспомогательные, желательные или второстепенные навыки. Полезны, но не обязательны.

    ЗАПРЕЩЕНО:
    - НЕ включай требования к образованию, опыту (годы) или знанию языков.
    - НЕ включай отрасли или альтернативные названия должности.
    - НЕ добавляй описания или пояснения.

    Формат вывода:
    {
    "must_have": [],
    "optional": []
    }

    ВЕРНИ ТОЛЬКО JSON.
    """
    # Combine the system prompt and user content into a single prompt,
    # as the custom endpoint seems to take a single "Content" field.
    final_prompt = f"{system_prompt}\n\nВакансия:\n{full_text_for_ai}"

    response_format = json.dumps({
    "type": "json_schema",
    "json_schema": {
        "name": "chatbot_response",
        "strict": True,
        "schema": {
        "type": "object",
        "properties": {
            "response": {"type": "string"},
            "category": {"type": "integer"}
        },
        "required": ["response", "category"],
        "additionalProperties": False
        }
    }
    })

    # Construct the payload exactly like in the example file.
    payload = {
        "Model": model_name,
        "Content": final_prompt,
        "Temperature": 0.1,  # Keep temperature low for predictable JSON output
        "MaxTokens": 2048,   # Give it enough tokens to generate the JSON
        "ResponseFormat": response_format
        # We don't need the complex "ResponseFormat" from the example,
        # as we are asking for a simple JSON object in the prompt itself.
    }

    headers = {
      'Content-Type': 'application/json'
    }

    # The full URL for the request
    request_url = f"{dmz_url}/completions"
    
    try:
        # Use _get_proxies() for this call as well, in case the DMZ is also behind the proxy.
        # Set verify=False to handle potential self-signed SSL certificates on the internal network.
        response = requests.post(
            request_url,
            headers=headers,
            json=payload,
            #**_get_request_args(),
            proxies={"https": None},
            verify=False, # IMPORTANT: Based on your example's logic
            timeout=90 # Give the model ample time to respond
        )
        response.raise_for_status() # This will raise an error for 4xx or 5xx status codes

        # The example code suggests the actual content might be wrapped.
        # Let's try to parse it directly first, and fall back to the example's complex parsing if needed.
        try:
            # First, assume the response body is pure JSON from the AI
            #response_data = response.json()
            raw_text = response.text
        
        # Find the starting point of the actual OpenAI JSON response
            json_start_index = raw_text.find('{"choices":')
            
            if json_start_index == -1:
                print("ОШИБКА: Не удалось найти начало JSON-ответа ('{\"choices\":') от OpenAI.")
                print("Полный ответ сервера:", raw_text)
                return None
                
            # Extract the valid JSON part of the string
            json_text = raw_text[json_start_index:]
            
            # Parse the extracted, valid JSON
            response_data = json.loads(json_text)
            # The custom endpoint wraps the model's output in its own structure
            content_str = response_data.get("choices", [{}])[0].get("message", {}).get("content", "")
            if not content_str:
                st.error("Модель вернула пустой ответ в поле 'content'.")
                print("Полный ответ сервера:", raw_text)
                return None

            # 5. Clean the Markdown fences from the content string
            if content_str.startswith("```"):
                start = content_str.find('{')
                end = content_str.rfind('}')
                if start != -1 and end != -1:
                    content_str = content_str[start:end+1]

            # 6. Turn the cleaned string into the final Python dictionary
            keywords = json.loads(content_str)
            return keywords
        
        except (json.JSONDecodeError, ValueError, KeyError) as e:
            # If direct parsing fails, log the issue and try the complex extraction from the example
            st.warning(f"Прямой парсинг JSON не удался ({e}), пробую альтернативный метод.")
            raw_text = response.text
            start_index = raw_text.find('{')
            end_index = raw_text.rfind('}') + 1
            if start_index != -1 and end_index != 0:
                json_str = raw_text[start_index:end_index]
                return json.loads(json_str)
            else:
                st.error(f"Не удалось извлечь JSON из ответа: {raw_text}")
                return None

    except requests.exceptions.RequestException as e:
        st.error(f"Ошибка при обращении к DMZ API ({request_url}): {e}")
        return None
    except Exception as e:
        st.error(f"Произошла непредвиденная ошибка при обработке ответа от AI: {e}")
        return None

def advanced_search_resumes(search_params, search_filters):
    """
    Выполняет двухступенчатый поиск: сначала с обязательными и дополнительными
    критериями, а в случае неудачи — только с обязательными.
    """
    access_token = get_access_token()
    if not access_token:
        st.error("Отсутствует токен доступа для поиска.")
        return {"found": 0, "items": []}
    
    headers = {"Authorization": f"Bearer {access_token}", "User-Agent": "ForteTalent/1.6 (ddemeubay@fortebank.com)"}
    base_url = "https://api.hh.ru/resumes"

    def format_keyword(kw):
        """Обрабатывает ключевое слово: убирает пробелы, оборачивает фразы в кавычки."""
        kw = kw.strip()
        if not kw: return None
        if '/' in kw: return f"({' AND '.join(kw.split('/'))})"
        if ' ' in kw: return f'"{kw}"'
        return kw

    def build_query_text(must_have_list, should_have_list):
        """Строит текстовую часть запроса."""
        query_parts = []
        
        # Обязательные критерии всегда соединяются через AND
        must_parts = [formatted for kw in must_have_list if (formatted := format_keyword(kw))]
        if must_parts:
            query_parts.append(f"({' AND '.join(must_parts)})")

        # Дополнительные критерии соединяются через OR
        should_parts = [formatted for kw in should_have_list if (formatted := format_keyword(kw))]
        if should_parts:
            query_parts.append(f"({' OR '.join(should_parts)})")
            
        return " AND ".join(query_parts)

    def execute_search(text_query, page_num=0):
        """Выполняет один API-запрос и возвращает результат."""
        if not text_query:
            st.warning("Не заданы обязательные критерии для поиска.")
            return None # Не делаем пустой запрос

        # Добавляем номер страницы в фильтры
        current_filters = {**search_filters, "page": page_num}
        current_params = {**current_filters, "text": text_query}

        query_string = urlencode(current_params, doseq=True)
        human_readable_url = unquote_plus(f"{base_url}?{query_string}")
        print(f"[*] Выполняется запрос:\n    {human_readable_url}\n")
        
        try:
            response = requests.get(base_url, headers=headers, params=current_params, **REQUEST_ARGS)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            st.warning(f"Ошибка при поиске: {e}")
            return None

    # --- Шаг 1: "Идеальный" поиск (с дополнительными критериями) ---
    st.info("Этап 1: Поиск по всем заданным критериям...")
    ideal_query = build_query_text(search_params['must_have'], search_params['optional'])
    
    # Получаем номер страницы из фильтров. Если его нет, по умолчанию 0.
    page_number = search_filters.get('page', 0)
    
    results = execute_search(ideal_query, page_number)

    if results is None: # Если произошла ошибка или пустой запрос
        return {"found": 0, "items": []}
    
    # --- Шаг 2: Проверка и "Запасной" (Fallback) поиск ---
    # Мы переходим ко второму этапу ТОЛЬКО если это первая страница и ничего не найдено
    if results.get("found", 0) == 0 and page_number == 0:
        st.warning("По всем критериям кандидаты не найдены. Выполняется поиск только по обязательным...")
        time.sleep(1) # Небольшая пауза для UX
        
        main_query = build_query_text(search_params['must_have'], []) # Дополнительные поля пустые
        fallback_results = execute_search(main_query, page_number)

        if fallback_results:
             if fallback_results.get("found", 0) > 0:
                st.success(f"Найдено {fallback_results.get('found', 0)} кандидатов по обязательным критериям.")
             else:
                st.error("Кандидаты не найдены даже по обязательным критериям.")
             return fallback_results
        else: # Если и второй поиск вернул ошибку
             return {"found": 0, "items": []}
    else:
        # Если найдены результаты на первой или любой другой странице, просто возвращаем их
        st.success(f"Найдено {results.get('found', 0)} кандидатов.")
        # Приводим к единому формату с "score", чтобы не ломать интерфейс
        # (хотя скоринг теперь не используется, это для обратной совместимости)
        items_with_score = [{"data": item, "score": 10} for item in results.get("items", [])]
        results["items"] = items_with_score
        return results