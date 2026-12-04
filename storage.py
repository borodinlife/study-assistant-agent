import json
import shutil
from pathlib import Path

DEFAULT_STORAGE_PATH = Path("tasks.json")
REQUIRED_FIELDS = ("id", "subject", "title", "deadline", "status")


class StorageError(Exception):
    """Ошибка при чтении или записи файла хранилища."""


def _validate_tasks(data: object) -> list[dict]:
    """Проверяет, что данные — список корректных записей о заданиях."""
    if not isinstance(data, list):
        raise StorageError("Некорректный формат данных в файле хранилища.")

    for item in data:
        if not isinstance(item, dict):
            raise StorageError("Каждая запись в хранилище должна быть словарём.")
        for field in REQUIRED_FIELDS:
            if field not in item:
                raise StorageError(f"В записи отсутствует обязательное поле '{field}'.")
        if not isinstance(item["id"], int) or isinstance(item["id"], bool):
            raise StorageError("Поле 'id' должно быть целым числом.")
        for field in ("subject", "title", "deadline", "status"):
            if not isinstance(item[field], str):
                raise StorageError(f"Поле '{field}' должно быть строкой.")

    return data


def load_storage(path: Path = DEFAULT_STORAGE_PATH) -> list[dict]:
    """Загружает список заданий из JSON-файла."""
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (json.JSONDecodeError, OSError) as error:
        raise StorageError(f"Не удалось прочитать файл хранилища: {error}") from error

    return _validate_tasks(data)


def backup_storage(path: Path = DEFAULT_STORAGE_PATH) -> Path | None:
    """Сохраняет резервную копию повреждённого файла перед перезаписью."""
    if not path.exists():
        return None
    backup_path = path.with_name(f"{path.name}.bak")
    try:
        shutil.copy2(path, backup_path)
    except OSError as error:
        raise StorageError(f"Не удалось создать резервную копию: {error}") from error
    return backup_path


def save_storage(data: list[dict], path: Path = DEFAULT_STORAGE_PATH) -> None:
    """Сохраняет список заданий в JSON-файл."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
    except OSError as error:
        raise StorageError(f"Не удалось сохранить файл хранилища: {error}") from error
