from   Code.scripts.logger import create_logger
from   Code.scripts.load_env import load_env
from   typing   import Literal
from   datetime import datetime
import pandas   as pd
import subprocess
import copy
import sys
import os


logger = create_logger()
load_env()


class Object:
    """
    Обёртка над pandas.DataFrame для загрузки, обработки, объединения
    и экспорта табличных данных.

    Поддерживает создание объекта из:
        - пути к CSV/TXT/XLSX файлу;
        - pandas.DataFrame;
        - list;
        - set;
        - dict.

    Attributes:
        data (pd.DataFrame | None):
            Загруженные данные.
        name (str):
            Имя объекта (используется при экспорте).
        path (str | None):
            Исходный путь к файлу.
        ipath (str):
            Каталог для чтения файлов.
        epath (str):
            Каталог для сохранения файлов.
        s_name (int | str):
            Индекс или имя листа Excel.
    """
    __dpath = os.getenv('INPUT_')
    __epath = os.getenv('OUTPUT_')

    def __init__(self,
                 source : str | pd.DataFrame | list | set | dict,
                 sep    : str = ',',
                 s_name : int|str = 0,
                 ipath  : str = None,
                 epath  : str = None):
        """
        Создаёт объект и загружает данные.

        Args:
            source:
                Путь к файлу или объект, который преобразуется в pandas.DataFrame.
            sep:
                Разделитель CSV/TXT файла.
            s_name:
                Имя либо индекс листа Excel.
            ipath:
                Каталог чтения файлов.
            epath:
                Каталог экспорта файлов.
        """

        self.s_name     =  s_name
        self.epath      =  epath or self.__epath
        self.ipath      =  ipath or self.__dpath
        self.data       =  None
        self.path       =  None
        self.name       =  ''


        if not isinstance(source, str):
            self.data   =  self.__df_init(source)
        else:
            self.data   =  self.__to_df(source, sep)
            self.path   =  source
            self.name =  f"{os.path.splitext(source)[0]}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"

    def __getattr__(self, name):
        """
        Делегирует неизвестные атрибуты/методы в self.data (pandas.DataFrame),
        если Object не определяет их сам явно.

        При модификации класса избегать рекурсии от этого момента
        """
        data = self.__dict__.get('data')
        if data is not None and hasattr(data, name):
            atr = getattr(data, name)
            return atr
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

    def __df_init(self, obj : pd.DataFrame | list | set | dict) -> pd.DataFrame | None:
        """
        Преобразует входной объект в pandas.DataFrame.

        Args:
            obj:
                DataFrame, list, set или dict.

        Returns:
            pd.DataFrame | None:
                Созданный DataFrame либо None при ошибке.
        """
        if   isinstance(obj,  pd.DataFrame):
            self.name = f"data_frame_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"
            logger.info("Object инициализирован через pd.DataFrame")
            return obj
        elif isinstance(obj, (list, set, dict)):
            original_type = type(obj).__name__
            try:
                df = pd.DataFrame(obj)
                self.name = f"{original_type}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"
                logger.info("Object инициализирован через %s", original_type)
                return df
            except Exception as Ex:
                logger.error("Ошибка преобразования %s в pd.DataFrame\n%s", original_type, Ex)
                return None
        else:
            logger.error("Неподдерживаемый тип преобразования в Object:  %s", type(obj))
        return None

    def __to_df(self, filepath: str, sep: str = ';') -> pd.DataFrame | None:
        """
        Загружает файл в DataFrame.

        Args:
            filepath:
                Имя файла.
            sep:
                Разделитель для CSV/TXT.

        Returns:
            pd.DataFrame | None:
                Загруженная таблица либо None.
        """
        ext = os.path.splitext(filepath)[1].lower()
        full_path = os.path.join(self.ipath, filepath)
        try:
            if ext == '.xlsx':
                with pd.ExcelFile(full_path, engine='openpyxl') as xls:
                    sheets = xls.sheet_names
                    selected = (
                        sheets[self.s_name] if isinstance(self.s_name, int) else self.s_name
                    )
                    df = pd.read_excel(xls, sheet_name=selected)

                logger.info(
                    "Файл '%s' \nТаблицы: %s, \nВыбрана '%s' (s_name=%s),\n Shape=%s\n",
                    filepath, sheets, selected, self.s_name, df.shape
                )
                return df

            elif ext in ('.csv', '.txt'):
                df = pd.read_csv(full_path, sep=sep)
                logger.info(
                    "Файл '%s' открылся с разделителем '%s'\nshape = %s\n",
                    filepath, sep, df.shape
                )
                return df
            else:
                logger.warning('Неподдерживаемое расширение файла: %s (%s)', ext, filepath)
                return None
        except Exception as ex:
            logger.error('Ошибка при чтении %s: %s', filepath, ex)
            return None


    def __ensure_data(self, action: str) -> bool:
        """
        Проверяет, что данные загружены в self.data

        Args:
            action:
                Название выполняемой операции.

        Returns:
            bool:
                True, если данные существуют.
        """
        if self.__dict__.get('data') is None:
            logger.error('%s невозможно: данные не загружены', action)
            return False
        return True

    def cast(self,
             column: str | list[str],
             dtype: str | type | list,
             mode: Literal["soft","clear","hard"] = 'soft') -> 'Object':
        """
        Приводит типы указанных столбцов.

        Args:
            column:
                Название столбца или список столбцов.
            dtype:
                Тип данных или список типов.
            mode:
                Режим преобразования (``"soft"``, ``"clear"``, ``"hard"``).

                ``"soft"`` — аналог pandas.astype.
                ``"clear"`` — заменить некорректные значения на ``Null``.
                ``"hard"`` — удалить строки с некорректными значениями.
        Returns:
            Object:
                Текущий объект.
        """
        def _cast_engine(data: pd.DataFrame, column_: str, dtype_: str, mode_: str) -> pd.DataFrame:
            origin_dtype = data[column_].dtype
            if mode_ == "soft":
                data[column_] = data[column_].astype(dtype_)
                logger.info('Колонка %s:\n %s -> %s', column_, origin_dtype, dtype_)
                return data

            def safe_cast(x):
                try:
                    return pd.Series([x]).astype(dtype_).iloc[0]
                except Exception:
                    return None

            casted = data[column_].apply(safe_cast)
            # считаем только НОВЫЕ пропуски, возникшие из-за приведения, а не изначальные NaN
            newly_null = casted.isna() & data[column_].notna()

            if mode_ == "clear":
                failed = newly_null.sum()
                data[column_] = casted
                if failed:
                    logger.warning("Значений заменено на NaN при приведении '%s': %s", column_, failed)
                    logger.info('Колонка %s:\n %s -> %s', column_, origin_dtype, dtype_)
                return data

            elif mode_ == "hard":
                dropped = newly_null.sum()
                data = data.loc[~newly_null].copy()
                # data[column_] = casted.loc[~newly_null]
                if dropped:
                    logger.warning("Удалено строк при приведении '%s' (mode=hard): %s", column_, dropped)
                    logger.info('Колонка %s:\n %s -> %s', column_, origin_dtype, dtype_)
                return data

            else:
                logger.error("Неизвестный режим приведения: %s", mode_)
                return data

        if not self.__ensure_data('Приведение типа'):
            return self

        columns = column if isinstance(column, list) else [column]
        dtypes  = dtype  if isinstance(dtype, list)  else [dtype]

        if len(dtypes) == 1:
            dtypes = dtypes * len(columns)

        if len(columns) != len(dtypes):
            logger.error(
                "Количество колонок и типов не совпадает: %s колонок, %s типов — приведение отменено",
                len(columns), len(dtypes)
            )
            return self

        for col, dt in zip(columns, dtypes):
            if col not in self.data.columns:
                logger.warning("Колонка '%s' не найдена — приведение пропущено", col)
                continue
            try:
                pd.api.types.pandas_dtype(dt)
            except TypeError:
                logger.warning("Неподдерживаемый тип '%s' для колонки '%s' — пропущено", dt, col)
                continue
            try:
                self.data = _cast_engine(
                            data=self.data,
                            column_=col,
                            dtype_=dt,
                            mode_=mode
                )
            except ValueError as Ex:
                logger.error('Невозможно преобразовать колонку %s в тип %s, пропуск\n%s'
                             '\nИзмените параметр "mode" для изменения типа значений колонок',
                             col, dt,Ex)
        return self

    def rename_cols(self, col: str | list[str], new_name: str | list[str]) -> 'Object':
        """
        Переименовывает столбцы.

        Args:
            col:
                Старые названия столбцов.
            new_name:
                Новые названия.

        Returns:
            Object:
                Текущий объект.
        """
        if not self.__ensure_data('Переименование'):
            return self

        columns = col if isinstance(col, list) else [col]
        new_names = new_name if isinstance(new_name, list) else [new_name]

        if len(columns) != len(new_names):
            logger.warning(
                "Разное количество передаваемых столбцов и имён, возможен пропуск:\n%s -- %s ; %s -- %s\n"
                , columns, len(columns), new_names, len(new_names)
            )

        for col, name in zip(columns, new_names):
            if col not in self.data.columns:
                logger.warning("Колонка '%s' не найдена — переименование не выполнено", col)
                continue
            self.data = self.data.rename(columns={col: name})
        return self

    def drop_cols(self, column: list[str] | str, exclude: bool = False) -> 'Object':
        """
        Удаляет столбцы.

        Args:
            column:
                Название столбца либо список столбцов.
            exclude:
                Если True, будут сохранены только переданные столбцы.(Режим исключения)
                Если False, переданные столбцы будут удалены.

        Returns:
            Object:
                Текущий объект.
        """
        if not self.__ensure_data('Удаление колонок'):
            return self

        cols     = [column] if isinstance(column, str) else column
        missing  = [c for c in cols if c not in self.data.columns]
        existing = [c for c in cols if c in self.data.columns]
        if missing:
            logger.warning("Колонки не найдены и будут проигнорированы: %s", missing)
        if exclude:
            if not existing:
                logger.warning("Не найдено ни одной указанной колонки")
                return self

            self.data = self.data[existing]
        elif not exclude:
            self.data = self.data.drop(columns=existing, errors='ignore')
        logger.info("Текущие столбцы:\n%s\n",   self.data.columns.tolist())
        return self


    def fill_missing(self,
                     column: str | list[str],
                     symbol: str | list[str]) -> 'Object':
        """
        Заполняет пропущенные значения.

        Args:
            column:
                Столбец или список столбцов.
            symbol:
                Значение или список значений для заполнения.

        Returns:
            Object:
                Текущий объект.
        """
        if not self.__ensure_data('Заполнение пропусков'):
            return self

        columns = column if isinstance(column, list) else [column]
        symbols = symbol if isinstance(symbol, list) else [symbol]

        if len(symbols) == 1:
            symbols = symbols * len(columns)

        elif len(symbols) != len(columns):
            logger.warning(
                "Количество колонок и значений замены не совпадает: %s колонок, %s значений — заполнение отменено",
                len(columns), len(symbols)
            )
            return self

        missing = [c for c in columns if c not in self.data.columns]
        if missing:
            logger.warning("Колонки не найдены и будут пропущены: %s", missing)

        fill_map = {c: s for c, s in zip(columns, symbols) if c not in missing}
        self.data = self.data.fillna(fill_map)
        logger.info('Проведённые замены:\n%s', fill_map)
        return self

    def replace_values(self,
                       column:  str | list[str],
                       symbol:  str | list[str|list[str]],
                       replace: str | list[str|list[str]]) -> 'Object':
        """
        Выполняет замену значений в указанных столбцах.

        Args:
            column:
                Столбец или список столбцов.
            symbol:
                Значение либо список значений которые меняем.
            replace:
                Значение либо список значений для замены.

        Returns:
            Object:
                Текущий объект.
        """
        if not self.__ensure_data('Замена символов'):
            return self

        columns  = column  if isinstance(column, list)  else [column]
        symbols  = symbol  if isinstance(symbol, list)  else [symbol]
        replaces = replace if isinstance(replace,list)  else [replace]

        if len(replaces) == 1:
            # При вводе одного символа копируем список
            replaces = [
                [replaces[0] for _ in row] if isinstance(row, list) else replaces[0]
                for row in symbols
            ]
        # однострочная запись символов и замен в случае одной колонки
        if len(columns) == 1 and symbols and all(isinstance(x, str) for x in symbols):
            symbols  = [symbols]
        if len(columns) == 1 and replaces and all(isinstance(x,str) for x in replaces):
            replaces = [replaces]

        if not(len(columns) == len(symbols) == len(replaces)):
            logger.error(
                "Количество колонок и значений замены не совпадает:\n"
                     "Колонки: \n%s,\n Заменяемых символов : \n%s,\n Замен %s\n"
                     "Отмена операции",
                      columns, symbols, replaces
            )
            return self

        replace_dict = {}

        for col, sym, rep in zip(columns, symbols, replaces):

            if col not in self.data.columns:
                logger.warning(
                    "Колонка %s не присутствует в таблице и будет пропущена",
                    col
                )
                continue

            if  isinstance(sym, str)  and  isinstance(rep, str):
                replace_dict[col] = {sym : rep}

            elif isinstance(sym, list) and  isinstance(rep, list):
                if len(sym) != len(rep):
                    logger.warning(
                        "Кол-во символов и их замен не совпадает - возможны пропуск\n"
                        "Заменяемые символы - %s\nЗамены - %s\n",
                        sym,rep)
                replace_dict[col] = {s: r for s, r in zip(sym,rep)}
            else:
                logger.warning(
                    "Неожиданное сочетание типов для колонки '%s': symbol=%s, replace=%s — пропущено",
                    col, type(sym), type(rep)
                )

        self.data = self.data.replace(replace_dict)
        logger.info('Проведённые замены:\n%s', replace_dict)
        return self

    def deduplicate(self,
                    subset: list[str] | str = None,
                    keep: Literal['first', 'last', False] = 'first') -> 'Object':
        """
        Удаляет дубликаты строк.

        Args:
           subset:
               Столбец или список столбцов для поиска дубликатов.
           keep:
               Правило удаления дубликата как в Pandas

        Returns:
           Object:
               Текущий объект.
       """

        if not self.__ensure_data('Удаление дубликатов'):
            return self

        before = self.data.shape[0]
        self.data = self.data.drop_duplicates(subset=subset, keep=keep)
        after = self.data.shape[0]

        if before != after:
            logger.info("Удалено дубликатов: %s (было %s строк, стало %s)", before - after, before, after)
        else:
            logger.info("Дубликатов не найдено")
        return self

    def export(self,
               name: str = None,
               index: bool = False,
               ex_type: Literal['xlsx', 'csv'] = 'xlsx',
               sep: str = ',',
               ex_path: str = None) -> 'Object':
        """
        Экспортирует таблицу в файл.

        Args:
            name:
                Имя выходного файла.
            index:
                Сохранять индекс DataFrame.
            ex_type:
                Формат экспорта.
            ex_path:
                Иной путь экспорта. Если не указан — используется self.epath.
                Несуществующая директория создаётся автоматически.
            sep:
                Разделитель CSV.

        Returns:
            Object:
                Текущий объект.
        """
        if not self.__ensure_data('Экспорт'):
            return self

        if ex_path:
            os.makedirs(ex_path, exist_ok=True)
            export_path = ex_path
        else:
            export_path = self.epath

        name = name or self.name
        if ex_type == 'xlsx':
            self.data.to_excel(os.path.join(export_path, name) + '.xlsx', index=index)
        elif ex_type == 'csv':
            self.data.to_csv(
                os.path.join(export_path, name) + '.csv',
                sep=sep,
                index=index,
                encoding='utf-8-sig')
        else:
            logger.warning("Неизвестный формат экспорта: '%s' — экспорт не выполнен", ex_type)
            return self
        self.__open_folder(export_path)
        return self

    def join_df(self,
                joined: 'Object | pd.DataFrame',
                on: str | list = None,
                how: Literal['left', 'right', 'inner', 'outer', 'cross'] = 'left',
                left_on: str | list = None,
                right_on: str | list = None,
                inplace: bool = False) -> 'Object':

        """
               Объединяет две таблицы.

               Args:
                   joined:
                       Объект для объединения.
                   on:
                       Общие столбцы.
                   how:
                       Тип объединения.
                   left_on:
                       Ключи левой таблицы.
                   right_on:
                       Ключи правой таблицы.
                   inplace:
                       Выполнить объединение в текущем объекте.

               Returns:
                   Object:
                       Новый либо текущий объект.
        """

        if isinstance(joined, Object):
            if not joined.__ensure_data(f"Join с {joined.name}"):
                return self

            joined_data = joined.data
            joined_name = joined.name

        elif isinstance(joined, pd.DataFrame):
            joined_data = joined
            joined_name = "DataFrame"

        else:
            logger.error(
                "Для объединения передан объект неподдерживаемого типа: %s\n"
                "Ожидается Object или pandas.DataFrame\n"
                "Отмена операции",
                type(joined).__name__
            )
            return self

        def _as_list(x):
            return x if isinstance(x, list) else [x]

        if on:
            missing = [c for c in _as_list(on) if c not in self.data.columns or c not in joined_data.columns]
            if missing:
                logger.error(
                    "Колонки %s отсутствуют в одной из таблиц\nОтмена операции",
                    missing
                )
                return self

            for col in _as_list(on):
                if self.data[col].dtype != joined_data[col].dtype:
                    logger.warning(
                        "Разный тип данных столбца '%s': initial - %s   joined - %s",
                        col, self.data[col].dtype, joined_data[col].dtype
                    )

        elif left_on and right_on:
            missing_left = [c for c in _as_list(left_on) if c not in self.data.columns]
            missing_right = [c for c in _as_list(right_on) if c not in joined_data.columns]
            if missing_left or missing_right:
                logger.error(
                    "Один из аргументов left_on = %s или right_on = %s не присутствует в одной из таблиц\nОтмена операции",
                    left_on, right_on
                )
                return self

            for l_col, r_col in zip(_as_list(left_on), _as_list(right_on)):
                if self.data[l_col].dtype != joined_data[r_col].dtype:
                    logger.warning(
                        "Разный тип данных столбца: initial['%s'] - %s   joined['%s'] - %s",
                        l_col, self.data[l_col].dtype, r_col, joined_data[r_col].dtype
                    )

        merged = self.data.merge(joined_data, how=how, on=on, left_on=left_on, right_on=right_on)

        if inplace:
            self.data = merged
            return self
        else:
            result = copy.copy(self) # тут
            result.data = merged
            result.name = f"{self.name}_join_{joined_name}"
            result.path = ''
            return result

    def concat_objects(
            self,
            *objects: 'Object',
            axis: Literal[0, 1] = 0,
            inplace = False,
            ) -> 'Object':

        """
        Объединяет несколько объектов Object.

        Args:
            *objects:
                Объекты для объединения.
            axis:
                Ось объединения; 0 - индексы 1 - столбцы
            inplace:
                Выполнить операцию в текущем объекте.

        Returns:
            Object:
                Новый либо текущий объект.
        """

        if not self.__ensure_data(f'concat {self.name}'):
            return self

        valid = [obj for obj in objects if obj.__ensure_data(f'Concat: {obj.name}')]
        valid.insert(0, self)

        if len(valid) < 2:
            logger.warning(
                "Недостаточно валидных объектов для concat: %s из %s — операция отменена",
                len(valid), len(objects)
            )
            return self

        if len(valid) < len(objects):
            logger.warning(
                "Пропущено %s объект(ов) с пустыми данными при concat",
                len(objects) - len(valid)
            )

        conc = pd.concat([obj.data for obj in valid], axis=axis, ignore_index=True)

        if inplace:
            self.data = conc
            return self

        concat = copy.copy(valid[0])
        concat.data = conc
        concat.name = f"concat_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"
        concat.path = ''

        logger.info(
            "Concat выполнен: %s объектов, итоговый shape=%s",
            len(valid), concat.shape
        )
        return concat

    def list_unconcatenate(self,
                           column       : str,
                           dtype        : str = None,
                           sep          : str = ',',
                           only_list    : bool = True,
                           inplace      : bool = False
                           ) -> 'Object':
        """
        Разбивает строковые списки на отдельные строки в формате дискретной таблицы

        Args:
            column:
                Столбец со списками.
            dtype:
                Тип результирующих значений.
            sep:
                Разделитель элементов.
            only_list:
                Вернуть только полученную серию.
            inplace:
                Выполнить операцию в текущем объекте.

        Returns:
            Object:
                Новый либо текущий объект.
        """
        if not self.__ensure_data(f'list_unconcatenate'):
            return self

        if dtype is not None:
            try:
                pd.api.types.pandas_dtype(dtype)
            except TypeError:
                logger.error("Неподдерживаемый тип '%s' — приведение отменено", dtype)
                return self

        if column not in self.data.columns:
            logger.error("Колонки'%s нет в %s' — приведение отменено", column, self.name)
            return self

        def _try_cast(value, dtype):
            try:
                if dtype is None or dtype == 'numeric':
                    res = pd.to_numeric(value, errors='raise')  # raise, чтобы ошибку поймал try/except снаружи
                else:
                    res = pd.Series([value]).astype(dtype).iloc[0]
                return res
            except Exception as ex:
                logger.warning("Не удалось привести значение '%s' к типу %s:\n %s\n", value, dtype, ex)
                return None
            # except (ValueError, TypeError,OverflowError):
            #     return None

        parsed = self.data.copy()
        parsed[f'{column}_'] = parsed[column].apply(lambda x: str(x).split(sep))
        parsed.drop(columns=column, inplace=True)
        parsed = parsed.explode(column=f'{column}_')


        before = parsed.shape[0]
        parsed[f'{column}_'] = parsed[f'{column}_'].apply(lambda x: _try_cast(x, dtype))
        parsed = parsed.dropna(subset=[f'{column}_'])
        after = parsed.shape[0]

        if before != after:
            logger.warning(
                "Отброшено %s битых значений в колонке '%s' (было %s строк, стало %s)",
                before - after, f'{column}_', before, after
            )

        if only_list:
            parsed = parsed[f'{column}_']

        if inplace:
            self.data = parsed
            return self
        else:
            result = copy.copy(self)
            result.data = parsed
            result.name = f"_unconcatenate_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"
            result.path = ''
            return result

    @property
    def shape(self):
        """Возвращает размерность таблицы."""
        if not self.__ensure_data("Получение размерности"):
            return None
        # logger.text(self.data.shape)
        return self.data.shape

    @property
    def col(self):
        """Возвращает названия столбцов."""
        if not self.__ensure_data("Получение списка столбцов"):
            return None
        # logger.text(self.data.columns)
        return self.data.columns

    @property
    def dtypes(self):
        """Возвращает типы данных столбцов."""
        if not self.__ensure_data("Получение типов данных"):
            return None
        # logger.text(self.data.dtypes.astype(str).to_string())
        return self.data.dtypes

    @staticmethod
    def __open_folder(path: str) -> None:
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

if __name__ == '__main__':
    pass