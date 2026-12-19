from main import handle_add, handle_delete, handle_done, load_state, save_state
from storage import load_storage


def test_load_state_first_run(tmp_path):
    storage_file = tmp_path / "tasks.json"
    tasks, need_backup = load_state(storage_file)

    assert tasks == []
    assert need_backup is False


def test_load_state_corrupted_file_keeps_original(tmp_path):
    storage_file = tmp_path / "tasks.json"
    storage_file.write_text("[{}]", encoding="utf-8")

    tasks, need_backup = load_state(storage_file)

    assert tasks == []
    assert need_backup is True
    assert storage_file.read_text(encoding="utf-8") == "[{}]"


def test_commands_persist_changes_to_storage(tmp_path):
    storage_file = tmp_path / "tasks.json"
    tasks, need_backup = load_state(storage_file)

    need_backup = handle_add(tasks, "ОС; ЛР 4; 28.11", storage_file, need_backup)
    need_backup = handle_add(tasks, "Физика; ЛР 1; 30.11", storage_file, need_backup)
    assert len(load_storage(storage_file)) == 2

    need_backup = handle_done(tasks, "1", storage_file, need_backup)
    saved = load_storage(storage_file)
    assert saved[0]["status"] == "выполнено"
    assert saved[1]["status"] == "активно"

    need_backup = handle_delete(tasks, "2", storage_file, need_backup)
    saved = load_storage(storage_file)
    assert len(saved) == 1
    assert saved[0]["id"] == 1


def test_corrupted_file_backed_up_before_overwrite(tmp_path):
    storage_file = tmp_path / "tasks.json"
    storage_file.write_text("{broken", encoding="utf-8")

    tasks, need_backup = load_state(storage_file)
    need_backup = handle_add(tasks, "ОС; ЛР 4; 28.11", storage_file, need_backup)

    backup_file = tmp_path / "tasks.json.bak"
    assert need_backup is False
    assert backup_file.exists()
    assert backup_file.read_text(encoding="utf-8") == "{broken"

    saved = load_storage(storage_file)
    assert len(saved) == 1
    assert saved[0]["subject"] == "ОС"


def test_failed_backup_prevents_overwrite(tmp_path, monkeypatch, capsys):
    def fail_copy(source, destination):
        raise PermissionError

    monkeypatch.setattr("storage.shutil.copy2", fail_copy)
    storage_file = tmp_path / "tasks.json"
    storage_file.write_text("{broken", encoding="utf-8")

    need_backup = save_state([], storage_file, need_backup=True)

    assert need_backup is True
    assert "Не удалось создать резервную копию" in capsys.readouterr().out
    assert storage_file.read_text(encoding="utf-8") == "{broken"


def test_save_state_handles_storage_error(tmp_path):
    need_backup = save_state([], tmp_path, need_backup=False)
    assert need_backup is False
