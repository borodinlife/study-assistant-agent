import pytest

from storage import StorageError, backup_storage, load_storage, save_storage


def test_load_storage_first_run_returns_empty_list(tmp_path):
    """При первом запуске (файла нет) возвращается пустой список."""
    storage_file = tmp_path / "tasks.json"
    assert not storage_file.exists()
    assert load_storage(storage_file) == []


def test_save_and_load_storage(tmp_path):
    """Сохранённые задания корректно восстанавливаются после чтения с диска."""
    storage_file = tmp_path / "data" / "tasks.json"
    sample_data = [
        {
            "id": 1,
            "subject": "Информационные технологии",
            "title": "Лабораторная работа № 3",
            "deadline": "20.11",
            "status": "активно",
        }
    ]

    save_storage(sample_data, storage_file)
    assert storage_file.exists()

    loaded_data = load_storage(storage_file)
    assert loaded_data == sample_data


def test_load_storage_corrupted_json_raises_error(tmp_path):
    """Повреждённый JSON вызывает StorageError."""
    storage_file = tmp_path / "broken.json"
    storage_file.write_text("{некорректный json", encoding="utf-8")

    with pytest.raises(StorageError):
        load_storage(storage_file)


@pytest.mark.parametrize(
    "content",
    [
        '{"id": 1}',
        '["не словарь"]',
        "[{}]",
        '[{"id": "1", "subject": "ОС", "title": "ЛР", "deadline": "01.12", "status": "активно"}]',
        '[{"id": 1, "subject": 123, "title": "ЛР", "deadline": "01.12", "status": "активно"}]',
    ],
)
def test_load_storage_invalid_structure_raises_error(tmp_path, content):
    """Некорректная структура файла или записи вызывает StorageError."""
    storage_file = tmp_path / "invalid.json"
    storage_file.write_text(content, encoding="utf-8")

    with pytest.raises(StorageError):
        load_storage(storage_file)


def test_backup_storage_creates_copy(tmp_path):
    """Резервная копия сохраняет исходное содержимое файла."""
    storage_file = tmp_path / "tasks.json"
    storage_file.write_text("{broken", encoding="utf-8")

    backup_file = backup_storage(storage_file)
    assert backup_file == tmp_path / "tasks.json.bak"
    assert backup_file.read_text(encoding="utf-8") == "{broken"


def test_backup_storage_missing_file_returns_none(tmp_path):
    """Если файла нет, резервная копия не создаётся."""
    assert backup_storage(tmp_path / "missing.json") is None


def test_save_storage_os_error_raises_storage_error(tmp_path):
    """Попытка записать данные в путь-каталог вызывает StorageError."""
    with pytest.raises(StorageError):
        save_storage([], tmp_path)
