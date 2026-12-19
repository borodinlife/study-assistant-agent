import json

import httpx
import pytest

from chat import SYSTEM_PROMPT, ChatError, ChatSession
from main import main


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://example.com/v1/")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("LLM_API_KEY", "test-key")


def reply(text):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


@pytest.mark.parametrize("name", ["LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"])
def test_missing_setting(name, monkeypatch):
    monkeypatch.delenv(name)
    with pytest.raises(ChatError, match=name):
        ChatSession()
    monkeypatch.setenv(name, "  ")
    with pytest.raises(ChatError, match=name):
        ChatSession()


@pytest.mark.parametrize(
    "name, value",
    [
        ("LLM_BASE_URL", "example.com"),
        ("LLM_BASE_URL", "https://example.com:abc"),
        ("LLM_API_KEY", "ключ"),
    ],
)
def test_invalid_setting(name, value, monkeypatch):
    monkeypatch.setenv(name, value)
    with pytest.raises(ChatError, match=name):
        ChatSession()


def test_chat_request_history_and_clear():
    requests = []

    def handler(request):
        assert request.method == "POST"
        assert request.url == "https://example.com/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-key"
        assert request.extensions["timeout"]["read"] == 30.0
        body = json.loads(request.content)
        assert body["model"] == "test-model"
        requests.append(body["messages"])
        return reply(f" Ответ {len(requests)} ")

    chat = ChatSession(httpx.MockTransport(handler))
    with pytest.raises(ChatError, match="непустую"):
        chat.ask("   ")
    assert chat.ask(" Первый ") == "Ответ 1"
    assert chat.ask("Второй") == "Ответ 2"
    chat.ask("Третий")
    chat.clear()
    chat.ask("Новый вопрос")

    first = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Первый"},
    ]
    second = first + [
        {"role": "assistant", "content": "Ответ 1"},
        {"role": "user", "content": "Второй"},
    ]
    assert requests == [
        first,
        second,
        second
        + [
            {"role": "assistant", "content": "Ответ 2"},
            {"role": "user", "content": "Третий"},
        ],
        [first[0], {"role": "user", "content": "Новый вопрос"}],
    ]


@pytest.mark.parametrize(
    "failure, message",
    [
        (httpx.ReadTimeout("timeout"), "время ожидания"),
        (httpx.ConnectError("offline"), "Сетевая ошибка"),
        (httpx.Response(401, text="unauthorized"), "HTTP 401"),
        (httpx.Response(503, json={"choices": []}), "HTTP 503"),
        (httpx.Response(200, text="{broken"), "JSON"),
        (httpx.Response(200, json={"choices": []}), "структура"),
        (httpx.Response(200, json={"choices": [None]}), "структура"),
        (httpx.Response(200, json={"choices": [{"message": {}}]}), "структура"),
        (reply(None), "нет текста"),
        (reply(42), "нет текста"),
        (reply([]), "нет текста"),
        (reply(""), "нет текста"),
        (reply("  \n"), "нет текста"),
    ],
)
def test_failed_exchange_is_not_saved(failure, message):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content)["messages"])
        if len(requests) == 2:
            if isinstance(failure, Exception):
                raise failure
            return failure
        return reply("План")

    chat = ChatSession(httpx.MockTransport(handler))
    chat.ask("С чего начать?")
    with pytest.raises(ChatError, match=message):
        chat.ask("Неудачная попытка")
    chat.ask("Продолжи")
    assert requests[2] == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "С чего начать?"},
        {"role": "assistant", "content": "План"},
        {"role": "user", "content": "Продолжи"},
    ]


def test_chat_commands_and_recovery(monkeypatch, tmp_path, capsys):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content)["messages"])
        if len(requests) == 1:
            return httpx.Response(429)
        return reply("Повтори теорию.")

    monkeypatch.setattr(
        "main.ChatSession", lambda: ChatSession(httpx.MockTransport(handler))
    )
    commands = iter(
        [
            "help",
            "chat",
            "   ",
            "/unknown",
            "/exit 1",
            "Вопрос",
            "Повтор",
            "/clear",
            "Новая тема",
            "/exit",
            "chat",
            "Ещё вопрос",
            "/exit",
            "list",
            "exit",
        ]
    )
    monkeypatch.setattr("builtins.input", lambda _: next(commands))
    main(tmp_path / "tasks.json")

    output = capsys.readouterr().out
    assert "chat" in output
    assert output.count("без аргументов") == 2
    assert "HTTP 429" in output
    assert output.count("Повтори теорию.") == 3
    assert "История чата очищена." in output
    assert "Список заданий пуст." in output
    assert [messages[-1]["content"] for messages in requests] == [
        "Вопрос",
        "Повтор",
        "Новая тема",
        "Ещё вопрос",
    ]
    assert all(len(messages) == 2 for messages in requests)


def test_command_errors_do_not_stop_agent(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("LLM_API_KEY")
    commands = iter(["bad", "chat 1", "help 1", "exit 1", "chat", "list", "exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(commands))
    main(tmp_path / "tasks.json")

    output = capsys.readouterr().out
    assert "Неизвестная команда" in output
    assert output.count("не принимает аргументы") == 3
    assert "LLM_API_KEY" in output
    assert "Список заданий пуст." in output
