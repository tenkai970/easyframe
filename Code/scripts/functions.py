from   Code.scripts.logger   import create_logger
from   Code.scripts.load_env import load_env
from   datetime import datetime
from   typing  import Literal
import send2trash
import subprocess
import sys
import pandas  as pd
import os



load_env()
logger = create_logger()

def open_folder(path: str) -> None:
    """
    Открывает каталог в файловом менеджере.

    Args:
        path:
            Путь к каталогу.
    """
    try:
        if sys.platform == 'win32':
            os.startfile(path)
        elif sys.platform == 'darwin':
            subprocess.run(['open', path], check=True)
        else:  # linux и прочие unix-подобные
            subprocess.run(['xdg-open', path], check=True)
    except Exception as ex:
        logger.warning("Не удалось открыть папку '%s': %s", path, ex)

def export(
    data: pd.DataFrame,
    index: bool = False,
    ex_type: Literal['xlsx', 'csv'] = 'xlsx',
    sep: str = ',',
    name: str = None,
    ex_path: str = None
) -> None:
    """
    Экспортирует DataFrame в файл.

    Имя файла формируется из ``data.name``.
    Если имя не задано, используется ``data`` с timestamp.

    Args:
        data:
            DataFrame для экспорта.
        index:
            Сохранять индекс DataFrame.
        ex_type:
            Формат экспорта: ``"xlsx"`` или ``"csv"``.
        sep:
            Разделитель для CSV.
        ex_path:
            Путь для сохранения.
        name:
            имя файла при экспорте

    Returns:
        None
    """
    if not isinstance(data, pd.DataFrame):
        logger.error(
            "Для экспорта ожидается pandas.DataFrame, получен %s",
            type(data).__name__
        )
        return

    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    name =  name or f'data_{timestamp}'

    if ex_path:
        os.makedirs(ex_path, exist_ok=True)
        export_path = ex_path
    else:
        export_path = os.getenv('OUTPUT_')

    if not export_path:
        logger.error("Не указан путь для экспорта")
        return

    file_path = os.path.join(
        export_path,
        f'{name}.{ex_type}'
    )

    if ex_type == 'xlsx':
        data.to_excel(file_path, index=index)

    elif ex_type == 'csv':
        data.to_csv(
            file_path,
            sep=sep,
            index=index,
            encoding='utf-8-sig'
        )

    else:
        logger.warning(
            "Неизвестный формат экспорта: '%s' — экспорт не выполнен",
            ex_type
        )
        return

    logger.info("Данные экспортированы: %s", file_path)
    open_folder(export_path)


def clear_folder(*paths: str) -> None:
    for path in paths:
        for item in os.listdir(path):
            item_path = os.path.join(path, item)
            if os.path.isfile(item_path) and item != '.gitkeep':
                try:
                    send2trash.send2trash(item_path)
                except Exception as ex:
                    print(f'Ошибка при удалении: {item_path} - {ex}\n')