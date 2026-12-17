from pathlib import Path

from chat import ChatError, ChatSession
from groups import GroupApiError, get_group_info
from storage import (
    DEFAULT_STORAGE_PATH,
    StorageError,
    backup_storage,
    load_storage,
    save_storage,
)
from tasks import add_task, complete_task, delete_task, get_tasks


def print_help() -> None:
    """Выводит справку по доступным командам приложения."""
    print("\nДоступные команды:")
    print("  add <предмет>; <название>; <срок> — добавить новое задание")
    print(
        "  list [предмет]                    — показать все задания (или по предмету)"
    )
    print("  done <id>                         — отметить задание выполненным")
    print("  delete <id>                       — удалить задание по его номеру")
    print("  group <название>                  — проверить группу в расписании МАИ")
    print("  chat                              — начать диалог с моделью")
    print("    /clear — очистить историю чата, /exit — вернуться к командам")
    print("  help                              — показать список команд")
    print("  exit                              — завершить работу программы\n")


def print_tasks(tasks: list[dict]) -> None:
    """Выводит отформатированный список заданий в консоль."""
    if not tasks:
        print("Список заданий пуст.")
        return
    print("\nСписок заданий:")
    for task in tasks:
        print(
            f"  [{task['id']}] {task['subject']} | {task['title']} "
            f"(срок: {task['deadline']}) — статус: {task['status']}"
        )
    print()


def load_state(path: Path = DEFAULT_STORAGE_PATH) -> tuple[list[dict], bool]:
    """Загружает задания при старте. Возвращает (список_заданий, нужен_ли_бэкап)."""
    try:
        return load_storage(path), False
    except StorageError as error:
        print(f"Ошибка загрузки данных: {error}")
        print("Приложение запущено с пустым списком заданий.")
        return [], True


def save_state(
    tasks: list[dict],
    path: Path = DEFAULT_STORAGE_PATH,
    need_backup: bool = False,
) -> bool:
    """Сохраняет текущее состояние; при необходимости сохраняет копию старого файла."""
    try:
        if need_backup:
            backup_path = backup_storage(path)
            if backup_path is not None:
                print(
                    f"Исходный повреждённый файл сохранён для восстановления: {backup_path}"
                )
            need_backup = False
        save_storage(tasks, path)
    except StorageError as error:
        print(f"Предупреждение: {error}")
    return need_backup


def handle_add(
    tasks: list[dict],
    args_text: str,
    path: Path = DEFAULT_STORAGE_PATH,
    need_backup: bool = False,
) -> bool:
    """Обрабатывает команду добавления задания."""
    parts = [part.strip() for part in args_text.split(";")]
    if len(parts) != 3 or not all(parts):
        print(
            "Ошибка: укажите предмет, название и срок через точку с запятой.\n"
            "Пример: add Информационные технологии; Лабораторная работа № 3; 20.11"
        )
        return need_backup
    subject, title, deadline = parts
    task = add_task(tasks, subject, title, deadline)
    need_backup = save_state(tasks, path, need_backup)
    print(f"Задание добавлено с ID {task['id']}.")
    return need_backup


def handle_done(
    tasks: list[dict],
    args_text: str,
    path: Path = DEFAULT_STORAGE_PATH,
    need_backup: bool = False,
) -> bool:
    """Обрабатывает команду отметки задания как выполненного."""
    if not args_text:
        print("Ошибка: укажите числовой ID задания. Пример: done 1")
        return need_backup
    try:
        task_id = int(args_text)
    except ValueError:
        print("Ошибка: ID задания должен быть целым числом.")
        return need_backup

    if complete_task(tasks, task_id):
        need_backup = save_state(tasks, path, need_backup)
        print(f"Задание с ID {task_id} отмечено как выполненное.")
    else:
        print(f"Ошибка: задание с ID {task_id} не найдено.")
    return need_backup


def handle_delete(
    tasks: list[dict],
    args_text: str,
    path: Path = DEFAULT_STORAGE_PATH,
    need_backup: bool = False,
) -> bool:
    """Обрабатывает команду удаления задания."""
    if not args_text:
        print("Ошибка: укажите числовой ID задания. Пример: delete 1")
        return need_backup
    try:
        task_id = int(args_text)
    except ValueError:
        print("Ошибка: ID задания должен быть целым числом.")
        return need_backup

    if delete_task(tasks, task_id):
        need_backup = save_state(tasks, path, need_backup)
        print(f"Задание с ID {task_id} удалено.")
    else:
        print(f"Ошибка: задание с ID {task_id} не найдено.")
    return need_backup


def handle_group(args_text: str) -> None:
    """Обрабатывает команду поиска информации об учебной группе."""
    if not args_text:
        print("Ошибка: укажите название группы. Пример: group М3О-327БВ-24")
        return
    try:
        info = get_group_info(args_text)
    except GroupApiError as error:
        print(f"Ошибка: {error}")
        return

    print(
        f"Группа: {info['name']} | Факультет: {info['fac']} | "
        f"Курс: {info['course']} | Уровень: {info['level']}"
    )


def handle_chat() -> None:
    """Запускает отдельный режим чата до ввода /exit."""
    try:
        chat = ChatSession()
    except ChatError as error:
        print(f"Ошибка: {error}")
        return

    print("Чат запущен. /clear — очистить историю, /exit — выйти из чата.")
    while True:
        try:
            prompt = input("чат> ").strip()
            if not prompt:
                continue
            if prompt.lower() == "/exit":
                return
            if prompt.lower() == "/clear":
                chat.clear()
                print("История чата очищена.")
            elif prompt.startswith("/"):
                print("Ошибка: используйте /clear или /exit без аргументов.")
            else:
                print(chat.ask(prompt))
        except ChatError as error:
            print(f"Ошибка: {error}")
        except (KeyboardInterrupt, EOFError):
            print("\nЧат завершён.")
            return


def main(path: Path = DEFAULT_STORAGE_PATH) -> None:
    """Точка входа: загружает состояние и запускает цикл обработки команд."""
    tasks, need_backup = load_state(path)
    print("Помощник по учёбе запущен. Введите 'help' для просмотра команд.")

    while True:
        try:
            user_input = input("> ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nРабота программы завершена.")
            break

        if not user_input:
            continue

        parts = user_input.split(maxsplit=1)
        command = parts[0].lower()
        args_text = parts[1].strip() if len(parts) > 1 else ""

        if command in ("chat", "help", "exit") and args_text:
            print(f"Ошибка: команда '{command}' не принимает аргументы.")
            continue

        if command == "exit":
            print("Работа программы завершена.")
            break
        elif command == "help":
            print_help()
        elif command == "add":
            need_backup = handle_add(tasks, args_text, path, need_backup)
        elif command == "list":
            subject_filter = args_text if args_text else None
            filtered_tasks = get_tasks(tasks, subject_filter)
            print_tasks(filtered_tasks)
        elif command == "done":
            need_backup = handle_done(tasks, args_text, path, need_backup)
        elif command == "delete":
            need_backup = handle_delete(tasks, args_text, path, need_backup)
        elif command == "group":
            handle_group(args_text)
        elif command == "chat":
            handle_chat()
        else:
            print(
                f"Неизвестная команда: '{command}'. "
                "Введите 'help' для списка доступных команд."
            )


if __name__ == "__main__":
    main()
