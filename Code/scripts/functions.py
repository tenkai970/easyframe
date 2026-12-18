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

def read_file(filepath: str, sep: str = ',', s_name: int | str = 0,
              ipath: str | None = None) -> pd.DataFrame:
    """Загружает CSV, TXT или лист XLSX в DataFrame.

    Относительный путь ищется в ipath или каталоге INPUT_ из окружения.
    При ошибке чтения возбуждается исключение.
    """
    full_path = os.path.join(ipath or os.getenv('INPUT_') or '', filepath)
    ext = os.path.splitext(filepath)[1].lower()
    try:
        if ext == '.xlsx':
            return pd.read_excel(full_path, sheet_name=s_name, engine='openpyxl')
        if ext in ('.csv', '.txt'):
            return pd.read_csv(full_path, sep=sep)
        raise ValueError(f'Неподдерживаемое расширение файла: {ext} ({filepath})')
    except Exception as ex:
        logger.error('Ошибка при чтении %s: %s', filepath, ex)
        raise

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
) -> pd.DataFrame:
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
        pd.DataFrame: Исходный DataFrame после экспорта.
    """
    if not isinstance(data, pd.DataFrame):
        logger.error(
            "Для экспорта ожидается pandas.DataFrame, получен %s",
            type(data).__name__
        )
        raise TypeError('Для экспорта ожидается pandas.DataFrame')

    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    name =  name or f'data_{timestamp}'

    if ex_path:
        os.makedirs(ex_path, exist_ok=True)
        export_path = ex_path
    else:
        export_path = os.getenv('OUTPUT_')

    if not export_path:
        logger.error("Не указан путь для экспорта")
        return data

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
        return data

    logger.info("Данные экспортированы: %s", file_path)
    open_folder(export_path)
    return data


def clear_folder(*paths: str) -> None:
    for path in paths:
        for item in os.listdir(path):
            item_path = os.path.join(path, item)
            if os.path.isfile(item_path) and item != '.gitkeep':
                try:
                    send2trash.send2trash(item_path)
                except Exception as ex:
                    print(f'Ошибка при удалении: {item_path} - {ex}\n')

def cast(data: pd.DataFrame, column: str | list[str], dtype: str | type | list,
         mode: Literal['soft', 'clear', 'hard'] = 'soft') -> pd.DataFrame:
    """Приводит типы столбцов; clear заменяет ошибки, hard удаляет строки с ошибками.

    Возвращает новый DataFrame. Имеющиеся пропуски в режиме hard сохраняются.
    """
    result = data.copy()
    columns = column if isinstance(column, list) else [column]
    dtypes = dtype if isinstance(dtype, list) else [dtype]
    if len(dtypes) == 1:
        dtypes = dtypes * len(columns)
    if len(columns) != len(dtypes):
        logger.error('Количество колонок и типов не совпадает — приведение отменено')
        return result
    if mode not in ('soft', 'clear', 'hard'):
        logger.error('Неизвестный режим приведения: %s', mode)
        return result
    for col, target in zip(columns, dtypes):
        if col not in result.columns:
            logger.warning("Колонка '%s' не найдена — приведение пропущено", col)
            continue
        try:
            pd.api.types.pandas_dtype(target)
        except (TypeError, ValueError):
            logger.warning("Неподдерживаемый тип '%s' для колонки '%s'", target, col)
            continue
        try:
            if mode == 'soft':
                result[col] = result[col].astype(target)
                continue
            def safe_cast(value):
                try:
                    return pd.Series([value]).astype(target).iloc[0]
                except Exception:
                    return None
            casted = result[col].apply(safe_cast)
            failed = casted.isna() & result[col].notna()
            if mode == 'clear':
                result[col] = casted
            else:
                result = result.loc[~failed].copy()
                # Поведение hard соответствует Object.cast: строки фильтруются,
                # но оставшиеся значения не преобразуются.
            if failed.any():
                logger.warning("Ошибок приведения колонки '%s': %s", col, failed.sum())
        except ValueError as ex:
            logger.error('Невозможно преобразовать колонку %s в %s: %s', col, target, ex)
    return result


def rename_cols(data: pd.DataFrame, col: str | list[str],
                new_name: str | list[str]) -> pd.DataFrame:
    """Переименовывает существующие столбцы попарно и возвращает DataFrame."""
    result = data.copy()
    columns = col if isinstance(col, list) else [col]
    names = new_name if isinstance(new_name, list) else [new_name]
    if len(columns) != len(names):
        logger.warning('Разное количество столбцов и имён: %s, %s', columns, names)
    for old, new in zip(columns, names):
        if old not in result.columns:
            logger.warning("Колонка '%s' не найдена", old)
            continue
        result = result.rename(columns={old: new})
    return result


def drop_cols(data: pd.DataFrame, column: str | list[str],
              exclude: bool = False) -> pd.DataFrame:
    """Удаляет указанные столбцы; при exclude=True оставляет только их."""
    columns = [column] if isinstance(column, str) else column
    missing = [c for c in columns if c not in data.columns]
    existing = [c for c in columns if c in data.columns]
    if missing:
        logger.warning('Колонки не найдены и будут проигнорированы: %s', missing)
    if exclude:
        if not existing:
            logger.warning('Не найдено ни одной указанной колонки')
            return data.copy()
        return data[existing].copy()
    return data.drop(columns=existing, errors='ignore')


def fill_missing(data: pd.DataFrame, column: str | list[str],
                 symbol: str | list[str]) -> pd.DataFrame:
    """Заполняет пропуски одним или несколькими значениями по столбцам."""
    columns = column if isinstance(column, list) else [column]
    symbols = symbol if isinstance(symbol, list) else [symbol]
    if len(symbols) == 1:
        symbols = symbols * len(columns)
    elif len(symbols) != len(columns):
        logger.warning('Количество колонок и значений не совпадает — заполнение отменено')
        return data.copy()
    missing = [c for c in columns if c not in data.columns]
    if missing:
        logger.warning('Колонки не найдены и будут пропущены: %s', missing)
    return data.fillna({c: s for c, s in zip(columns, symbols) if c not in missing})


def replace_values(data: pd.DataFrame, column: str | list[str],
                   symbol: str | list[str | list[str]],
                   replace: str | list[str | list[str]]) -> pd.DataFrame:
    """Заменяет значения в выбранных столбцах, как Object.replace_values."""
    columns = column if isinstance(column, list) else [column]
    symbols = symbol if isinstance(symbol, list) else [symbol]
    replacements = replace if isinstance(replace, list) else [replace]
    if len(replacements) == 1:
        replacements = [[replacements[0] for _ in row] if isinstance(row, list)
                        else replacements[0] for row in symbols]
    if len(columns) == 1 and symbols and all(isinstance(x, str) for x in symbols):
        symbols = [symbols]
    if len(columns) == 1 and replacements and all(isinstance(x, str) for x in replacements):
        replacements = [replacements]
    if not (len(columns) == len(symbols) == len(replacements)):
        logger.error('Количество колонок и значений замены не совпадает')
        return data.copy()
    mapping = {}
    for col, old, new in zip(columns, symbols, replacements):
        if col not in data.columns:
            logger.warning("Колонка '%s' не найдена", col)
        elif isinstance(old, str) and isinstance(new, str):
            mapping[col] = {old: new}
        elif isinstance(old, list) and isinstance(new, list):
            if len(old) != len(new):
                logger.warning("Количество значений замены для '%s' не совпадает", col)
            mapping[col] = dict(zip(old, new))
        else:
            logger.warning("Неожиданное сочетание типов для колонки '%s'", col)
    return data.replace(mapping)


def deduplicate(data: pd.DataFrame, subset: list[str] | str | None = None,
                keep: Literal['first', 'last', False] = 'first') -> pd.DataFrame:
    """Удаляет дубликаты строк по правилам pandas.drop_duplicates."""
    result = data.drop_duplicates(subset=subset, keep=keep)
    logger.info('Удалено дубликатов: %s', len(data) - len(result))
    return result


def join_df(data: pd.DataFrame, joined: pd.DataFrame,
            on: str | list | None = None,
            how: Literal['left', 'right', 'inner', 'outer', 'cross'] = 'left',
            left_on: str | list | None = None,
            right_on: str | list | None = None) -> pd.DataFrame:
    """Объединяет два DataFrame; при отсутствии ключей возвращает исходные данные."""
    if not isinstance(joined, pd.DataFrame):
        logger.error('Для объединения ожидается pandas.DataFrame')
        return data.copy()
    as_list = lambda value: value if isinstance(value, list) else [value]
    if on:
        pairs = [(col, col) for col in as_list(on)]
    elif left_on and right_on:
        pairs = list(zip(as_list(left_on), as_list(right_on)))
        if any(col not in data.columns for col in as_list(left_on)) or any(
            col not in joined.columns for col in as_list(right_on)
        ):
            logger.error('Ключи объединения отсутствуют в таблицах')
            return data.copy()
    else:
        pairs = []
    for left, right in pairs:
        if left not in data.columns or right not in joined.columns:
            logger.error('Ключи объединения отсутствуют в таблицах: %s, %s', left, right)
            return data.copy()
        if data[left].dtype != joined[right].dtype:
            logger.warning('Разные типы ключей %s и %s: %s, %s',
                           left, right, data[left].dtype, joined[right].dtype)
    return data.merge(joined, how=how, on=on, left_on=left_on, right_on=right_on)


def concat_objects(data: pd.DataFrame, *objects: pd.DataFrame,
                   axis: Literal[0, 1] = 0) -> pd.DataFrame:
    """Объединяет DataFrame по оси; индексы выбранной оси нумеруются заново."""
    if not objects:
        logger.warning('Недостаточно таблиц для concat')
        return data.copy()
    return pd.concat([data, *objects], axis=axis, ignore_index=True)


def list_unconcatenate(data: pd.DataFrame, column: str, dtype: str | None = None,
                       sep: str = ',', only_list: bool = True) -> pd.Series | pd.DataFrame:
    """Разбивает значения столбца по разделителю и разворачивает их в строки.

    При only_list=True возвращает Series, иначе DataFrame. Неудачные
    преобразования удаляются, имя нового столбца — исходное имя с суффиксом _.
    """
    if dtype is not None:
        try:
            pd.api.types.pandas_dtype(dtype)
        except (TypeError, ValueError):
            logger.error("Неподдерживаемый тип '%s' — приведение отменено", dtype)
            return data.copy()
    if column not in data.columns:
        logger.error("Колонка '%s' не найдена", column)
        return data.copy()
    def try_cast(value):
        try:
            if dtype is None or dtype == 'numeric':
                return pd.to_numeric(value, errors='raise')
            return pd.Series([value]).astype(dtype).iloc[0]
        except Exception as ex:
            logger.warning("Не удалось привести значение '%s' к типу %s: %s", value, dtype, ex)
            return None
    result = data.copy()
    new_column = f'{column}_'
    result[new_column] = result[column].apply(lambda x: str(x).split(sep))
    result = result.drop(columns=column).explode(column=new_column)
    result[new_column] = result[new_column].apply(try_cast)
    result = result.dropna(subset=[new_column])
    return result[new_column] if only_list else result
