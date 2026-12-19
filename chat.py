import os

import httpx

SYSTEM_PROMPT = (
    "Ты помощник студента по учёбе. Помогай планировать подготовку к зачётам, "
    "разбирать учебные темы и делить лабораторные работы на шаги. "
    "Отвечай кратко и по-русски. Ты не видишь и не меняешь список заданий."
)


class ChatError(Exception):
    """Ошибка настройки чата или обращения к модели."""


def _setting(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ChatError(f"Задайте переменную окружения {name}.")
    return value


class ChatSession:
    """Один диалог с моделью. История хранится только в памяти."""

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        base_url = _setting("LLM_BASE_URL").rstrip("/")
        try:
            url = httpx.URL(base_url)
        except httpx.InvalidURL as error:
            raise ChatError("Некорректный адрес LLM_BASE_URL.") from error
        if url.scheme != "https" or not url.host or url.query or url.fragment:
            raise ChatError("В LLM_BASE_URL нужен базовый HTTPS-адрес API.")
        self._url = base_url + "/chat/completions"
        self._model = _setting("LLM_MODEL")
        self._key = _setting("LLM_API_KEY")
        if not self._key.isascii() or not self._key.isprintable():
            raise ChatError("Проверьте значение LLM_API_KEY.")
        self._transport = transport
        self._history: list[dict[str, str]] = []

    def clear(self) -> None:
        self._history.clear()

    def ask(self, prompt: str) -> str:
        """Добавляет пару реплик в историю только после успешного ответа."""
        prompt = prompt.strip()
        if not prompt:
            raise ChatError("Введите непустую реплику.")
        question = {"role": "user", "content": prompt}
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            *self._history,
            question,
        ]
        answer = self._request(messages)
        self._history.append(question)
        self._history.append({"role": "assistant", "content": answer})
        return answer

    def _request(self, messages: list[dict[str, str]]) -> str:
        try:
            with httpx.Client(timeout=30.0, transport=self._transport) as client:
                response = client.post(
                    self._url,
                    headers={"Authorization": f"Bearer {self._key}"},
                    json={"model": self._model, "messages": messages},
                )
                response.raise_for_status()
                data = response.json()
        except httpx.TimeoutException as error:
            raise ChatError("Превышено время ожидания ответа модели.") from error
        except httpx.HTTPStatusError as error:
            raise ChatError(f"Ошибка HTTP {error.response.status_code}.") from error
        except httpx.RequestError as error:
            raise ChatError("Сетевая ошибка при обращении к модели.") from error
        except ValueError as error:
            raise ChatError("Ответ модели не удалось разобрать как JSON.") from error

        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise ChatError("Некорректная структура ответа модели.") from error
        if not isinstance(text, str) or not text.strip():
            raise ChatError("В ответе модели нет текста.")
        return text.strip()
