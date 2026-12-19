import httpx
import pytest

from groups import GROUPS_URL, GroupApiError, get_group_info


def test_empty_group_name():
    with pytest.raises(GroupApiError, match="Укажите название группы"):
        get_group_info("  ")


def test_group_connection_error():
    def handler(request):
        raise httpx.ConnectError("offline", request=request)

    with pytest.raises(GroupApiError, match="Сетевая ошибка"):
        get_group_info("М3О-327БВ-24", transport=httpx.MockTransport(handler))


def test_group_response_must_be_list():
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={}))
    with pytest.raises(GroupApiError, match="ожидался список"):
        get_group_info("М3О-327БВ-24", transport=transport)


def test_get_group_info_success():
    """Проверяет запрос и разбор успешного ответа через MockTransport."""
    sample_groups = [
        {
            "name": "М3О-327БВ-24",
            "fac": "Институт № 3",
            "level": "Бакалавриат",
            "course": "3",
        }
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url == httpx.URL(GROUPS_URL)
        return httpx.Response(200, json=sample_groups)

    transport = httpx.MockTransport(handler)
    info = get_group_info("м3о-327бв-24", transport=transport)

    assert info == {
        "name": "М3О-327БВ-24",
        "fac": "Институт № 3",
        "level": "Бакалавриат",
        "course": "3",
    }


def test_get_group_info_timeout():
    """Таймаут запроса преобразуется в GroupApiError."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Время ожидания истекло", request=request)

    transport = httpx.MockTransport(handler)
    with pytest.raises(GroupApiError, match="Превышено время ожидания"):
        get_group_info("М3О-327БВ-24", transport=transport)


@pytest.mark.parametrize("status_code", [404, 500, 503])
def test_get_group_info_http_error(status_code: int):
    """Ошибочный HTTP-статус вызывает GroupApiError с кодом ответа."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=[])

    transport = httpx.MockTransport(handler)
    with pytest.raises(GroupApiError, match=f"Ошибка HTTP.*{status_code}"):
        get_group_info("М3О-327БВ-24", transport=transport)


def test_get_group_info_invalid_json():
    """Некорректный JSON вызывает GroupApiError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="{не json")

    transport = httpx.MockTransport(handler)
    with pytest.raises(GroupApiError, match="JSON"):
        get_group_info("М3О-327БВ-24", transport=transport)


def test_get_group_info_missing_fields():
    """Ответ без обязательных полей вызывает GroupApiError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"name": "М3О-327БВ-24"}])

    transport = httpx.MockTransport(handler)
    with pytest.raises(GroupApiError, match="обязательные поля"):
        get_group_info("М3О-327БВ-24", transport=transport)


@pytest.mark.parametrize("empty_value", [None, "", "   "])
def test_get_group_info_empty_required_field(empty_value):
    """Пустое или null значение обязательного поля вызывает GroupApiError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {
                    "name": "М3О-327БВ-24",
                    "fac": empty_value,
                    "level": "Бакалавриат",
                    "course": "3",
                }
            ],
        )

    transport = httpx.MockTransport(handler)
    with pytest.raises(GroupApiError, match="пустое обязательное поле 'fac'"):
        get_group_info("М3О-327БВ-24", transport=transport)


def test_get_group_info_not_found():
    """Если группа не найдена в списке, выбрасывается GroupApiError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {
                    "name": "М3О-101БВ-24",
                    "fac": "Институт № 3",
                    "level": "Бакалавриат",
                    "course": "1",
                }
            ],
        )

    transport = httpx.MockTransport(handler)
    with pytest.raises(GroupApiError, match="не найдена"):
        get_group_info("М3О-327БВ-24", transport=transport)


def test_get_group_info_non_string_name():
    """Нестроковое поле name вызывает GroupApiError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {
                    "name": 42,
                    "fac": "Институт № 3",
                    "level": "Бакалавриат",
                    "course": "3",
                }
            ],
        )

    transport = httpx.MockTransport(handler)
    with pytest.raises(GroupApiError, match="Поле 'name' должно быть строкой"):
        get_group_info("42", transport=transport)
