import httpx
import pytest

from groups import GROUPS_URL, GroupApiError, get_group_info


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
    with pytest.raises(GroupApiError):
        get_group_info("М3О-327БВ-24", transport=transport)


@pytest.mark.parametrize("status_code", [404, 500, 503])
def test_get_group_info_http_error(status_code: int):
    """Ошибочный HTTP-статус вызывает GroupApiError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=[])

    transport = httpx.MockTransport(handler)
    with pytest.raises(GroupApiError):
        get_group_info("М3О-327БВ-24", transport=transport)


def test_get_group_info_invalid_json():
    """Некорректный JSON вызывает GroupApiError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="{не json")

    transport = httpx.MockTransport(handler)
    with pytest.raises(GroupApiError):
        get_group_info("М3О-327БВ-24", transport=transport)


def test_get_group_info_missing_fields():
    """Ответ без обязательных полей вызывает GroupApiError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"name": "М3О-327БВ-24"}])

    transport = httpx.MockTransport(handler)
    with pytest.raises(GroupApiError):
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
    with pytest.raises(GroupApiError):
        get_group_info("М3О-327БВ-24", transport=transport)
