import httpx

GROUPS_URL = "https://public.mai.ru/schedule/data/groups.json"
REQUIRED_FIELDS = ("name", "fac", "level", "course")


class GroupApiError(Exception):
    """Ошибка при получении или разборе данных о группе."""


def get_group_info(
    group_name: str,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, str]:
    """Возвращает сведения об учебной группе по её названию."""
    query = group_name.strip()
    if not query:
        raise GroupApiError("Укажите название группы.")

    try:
        with httpx.Client(timeout=5.0, transport=transport) as client:
            response = client.get(GROUPS_URL)
            response.raise_for_status()
            data = response.json()
    except httpx.TimeoutException as error:
        raise GroupApiError("Превышено время ожидания ответа от сервера.") from error
    except httpx.HTTPStatusError as error:
        raise GroupApiError(
            f"Ошибка HTTP при запросе данных: {error.response.status_code}."
        ) from error
    except httpx.RequestError as error:
        raise GroupApiError(f"Сетевая ошибка при запросе данных: {error}.") from error
    except ValueError as error:
        raise GroupApiError("Ответ сервера не удалось разобрать как JSON.") from error

    if not isinstance(data, list):
        raise GroupApiError("Некорректная структура ответа: ожидался список.")

    for item in data:
        if not isinstance(item, dict) or not all(
            field in item for field in REQUIRED_FIELDS
        ):
            raise GroupApiError("В ответе отсутствуют обязательные поля группы.")

        if not isinstance(item["name"], str):
            raise GroupApiError("Поле 'name' должно быть строкой.")

        cleaned: dict[str, str] = {}
        for field in REQUIRED_FIELDS:
            value = item[field]
            if value is None or not str(value).strip():
                raise GroupApiError(f"В ответе пустое обязательное поле '{field}'.")
            cleaned[field] = str(value).strip()

        if cleaned["name"].lower() == query.lower():
            return cleaned

    raise GroupApiError(f"Группа '{query}' не найдена.")
