"""
Проверяет наличие .env в корне проекта.
Если файла нет — создаёт с пустыми значениями нужных ключей.
Если файл есть — не перезаписывает существующие значения.
"""

from pathlib import Path

# Ключи, которые ДОЛЖНЫ быть в .env для работы проекта
REQUIRED_KEYS = [
    'ROOT_DIR', 'INPUT_', 'OUTPUT_',
    'MYSQL_HOST', 'MYSQL_PORT', 'MYSQL_USER', 'MYSQL_PASSWORD',
    'CLICKHOUSE_HOST', 'CLICKHOUSE_PORT', 'CLICKHOUSE_USER', 'CLICKHOUSE_PASSWORD',
]


def find_project_root(marker: str = '.git') -> Path:
    """
    Ищет корень проекта, поднимаясь вверх от текущего файла,
    пока не найдёт маркер (по умолчанию — папку .git).
    """
    current = Path(__file__).resolve().parent
    for parent in [current, *current.parents]:
        if (parent / marker).exists():
            return parent
    # если маркер не найден — считаем корнем папку, где лежит этот скрипт
    return current

def _check_missing_keys(env_path: Path, required_keys: list[str]) -> None:
    """Если .env уже есть, но каких-то ключей не хватает — дописывает их пустыми."""
    existing_content = env_path.read_text(encoding='utf-8')
    existing_keys = {
        line.split('=')[0].strip()
        for line in existing_content.splitlines()
        if '=' in line and not line.strip().startswith('#')
    }

    missing = [k for k in required_keys if k not in existing_keys]
    if not missing:
        print("Все необходимые ключи присутствуют.")
        return

    print(f"Не хватает ключей: {missing} — дописываю пустыми значениями")
    addition = "\n".join(f"{key}=" for key in missing) + "\n"
    with env_path.open('a', encoding='utf-8') as f:
        f.write(addition)

def ensure_env_file(root: Path, keys: list[str]) -> None:
    env_path = root / '.env'

    if env_path.exists():
        print(f".env уже существует: {env_path}")
        _check_missing_keys(env_path, keys)
        return

    print(f".env не найден — создаю новый: {env_path}")
    content = "\n".join(f"{key}=" for key in keys) + "\n"
    env_path.write_text(content, encoding='utf-8')
    print(f"Создан .env с пустыми значениями для: {', '.join(keys)}")
    print("Заполни значения вручную перед запуском проекта!")





if __name__ == '__main__':
    root = find_project_root()
    print(f"Корень проекта определён как: {root}")
    ensure_env_file(root, REQUIRED_KEYS)