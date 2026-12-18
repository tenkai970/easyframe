# Справочник функций

Функции импортируются из `Code.scripts.functions`. Для табличных операций передавайте `pandas.DataFrame` и сохраняйте возвращённый результат. `read_file` и `export` тоже возвращают DataFrame, `list_unconcatenate` может вернуть Series, а `open_folder` и `clear_folder` работают с файловой системой и возвращают `None`.

```python
import pandas as pd
from Code.scripts.functions import cast, drop_cols

df = pd.DataFrame({"id": ["1", "2"], "extra": [0, 0]})
df = cast(df, "id", "int64")
df = drop_cols(df, "extra")
```

## read_file

```python
read_file(filepath, sep=',', s_name=0, ipath=None)
```

Читает `.csv`, `.txt` или `.xlsx` в DataFrame. `filepath` — имя или путь, `sep` — разделитель CSV/TXT, `s_name` — номер или имя листа Excel, `ipath` — каталог для относительного пути. Если `ipath` не указан, используется `INPUT_` из окружения. Абсолютный путь можно передать в `filepath`. При неподдерживаемом расширении или ошибке чтения функция записывает ошибку и выбрасывает исключение.

```python
df = read_file("users.csv", sep=";")
df = read_file("users.xlsx", s_name="Лист1", ipath="/data")
```

Вместо функции можно использовать `pd.read_csv` и `pd.read_excel` напрямую.

## export

```python
export(data, index=False, ex_type='xlsx', sep=',', name=None, ex_path=None)
```

Сохраняет `data` в XLSX или CSV и возвращает исходный DataFrame. `index` управляет сохранением индекса, `sep` — разделителем CSV; CSV записывается в UTF-8 с BOM. `name` — имя без расширения; без него используется `data_` с датой и временем. `ex_path` задаёт каталог, который создаётся при необходимости; иначе используется `OUTPUT_`. После записи функция пытается открыть каталог.

```python
export(df, name="report", ex_type="xlsx")
export(df, name="report", ex_type="csv", sep=";", ex_path="/data/out")
```

Неподдерживаемый формат или отсутствие пути записывается в лог и возвращает исходный DataFrame без сохранения. Для аргумента, не являющегося DataFrame, возникает `TypeError`; ошибки записи файла также могут распространяться вызывающему коду.

## open_folder

```python
open_folder(path)
```

Открывает каталог в файловом менеджере операционной системы. Возвращает `None`; ошибки открытия записываются как предупреждение. Используется в `export` после записи.

## clear_folder

```python
clear_folder(*paths)
```

Переносит обычные файлы из указанных каталогов в корзину, кроме `.gitkeep`. Вложенные каталоги не обрабатываются. Возвращает `None`.

```python
clear_folder("/data/input", "/data/output")
```

Ошибки переноса отдельных файлов печатаются; ошибка открытия каталога может распространяться наружу. Функция изменяет содержимое каталогов, поэтому запускайте её только для нужных путей.

## cast

```python
cast(data, column, dtype, mode='soft')
```

Возвращает копию таблицы с обработанными столбцами. `column` — имя или список имён, `dtype` — один тип для всех столбцов или список типов по порядку.

- `soft`: `astype`; при ошибке преобразования столбец пропускается с сообщением в логе.
- `clear`: значения, которые не удалось преобразовать, становятся пропусками.
- `hard`: удаляются строки с новыми ошибками преобразования; существующие пропуски сохраняются. **Текущая реализация не приводит оставшиеся значения к указанному типу**, только фильтрует строки.

```python
df = cast(df, "id", "Int64", mode="clear")
df = cast(df, ["id", "price"], ["Int64", "float64"])
```

Отсутствующие столбцы и неподдерживаемые типы пропускаются. Если число имён и типов не совпадает, возвращается копия без изменений. При ошибках pandas, не перехваченных функцией, исключение может распространиться наружу.

## rename_cols

```python
rename_cols(data, col, new_name)
```

Переименовывает столбцы попарно и возвращает DataFrame. `col` и `new_name` — строка или список. При разной длине списков обрабатываются только пары до конца короткого списка; отсутствующие столбцы пропускаются с предупреждением.

```python
df = rename_cols(df, ["id", "old_name"], ["user_id", "name"])
```

## drop_cols

```python
drop_cols(data, column, exclude=False)
```

При `exclude=False` удаляет перечисленные столбцы; при `True` сохраняет только их. Отсутствующие имена игнорируются с предупреждением. Если при `exclude=True` не найдено ни одного столбца, возвращается копия исходной таблицы.

```python
df = drop_cols(df, ["temporary", "comment"])
df = drop_cols(df, ["id", "name"], exclude=True)
```

## fill_missing

```python
fill_missing(data, column, symbol)
```

Заполняет пропуски в указанных столбцах. Одно значение применяется ко всем столбцам; список значений сопоставляется списку столбцов по порядку. Если количества не совпадают, операция отменяется. Отсутствующие столбцы пропускаются.

```python
df = fill_missing(df, ["name", "city"], ["Неизвестно", "-"])
```

Замены должны быть совместимы с типом столбца — ошибки pandas могут распространяться наружу.

## replace_values

```python
replace_values(data, column, symbol, replace)
```

Заменяет значения в выбранных столбцах с помощью `DataFrame.replace`. Для одного столбца можно передать списки старых и новых значений. Для нескольких столбцов значения задаются по порядку; вложенные списки позволяют перечислить несколько замен для каждого столбца.

```python
df = replace_values(df, "status", ["old", "new"], ["старый", "новый"])
df = replace_values(df, ["city", "status"], ["Moscow", "new"], ["Москва", "новый"])
```

Отсутствующие столбцы пропускаются. При несовпадении числа столбцов и групп замены возвращается копия таблицы без изменений; списки внутри одной группы сопоставляются до конца короткого списка.

## deduplicate

```python
deduplicate(data, subset=None, keep='first')
```

Возвращает таблицу без дубликатов, используя `DataFrame.drop_duplicates`. `subset` задаёт столбец или список столбцов; `None` — все. `keep='first'` сохраняет первое вхождение, `'last'` — последнее, `False` удаляет все строки из групп дубликатов.

```python
df = deduplicate(df, subset="id", keep="last")
```

## join_df

```python
join_df(data, joined, on=None, how='left', left_on=None, right_on=None)
```

Объединяет два DataFrame через pandas `merge`. `on` — общий ключ или список ключей; при разных именах используются `left_on` и `right_on`. `how`: `left`, `right`, `inner`, `outer`, `cross`.

```python
merged = join_df(users, orders, on="user_id", how="left")
merged = join_df(users, orders, left_on="id", right_on="user_id")
```

Если ключ не найден или `joined` не DataFrame, функция пишет ошибку и возвращает копию левой таблицы. Различие типов ключей вызывает предупреждение, но pandas всё равно может выдать исключение при объединении. Если ключи не указаны, действуют правила `pandas.merge`.

## concat_objects

```python
concat_objects(data, *objects, axis=0)
```

Объединяет DataFrame через `pd.concat`: `axis=0` добавляет строки, `axis=1` — столбцы. Индекс выбранной оси нумеруется заново (`ignore_index=True`); при `axis=1` это означает новые числовые названия столбцов. Без дополнительных таблиц возвращается копия исходной.

```python
combined = concat_objects(first, second, third, axis=0)
```

## list_unconcatenate

```python
list_unconcatenate(data, column, dtype=None, sep=',', only_list=True)
```

Разбивает каждое значение столбца по `sep`, разворачивает элементы в строки и пытается привести их к числу, если `dtype=None`. Некорректные результаты удаляются. Новое имя — исходное с суффиксом `_`. При `only_list=True` возвращается Series; при `False` — DataFrame с другими исходными столбцами.

```python
values = list_unconcatenate(df, "ids")
rows = list_unconcatenate(df, "ids", sep=";", dtype="str", only_list=False)
```

При неверном имени столбца или неподдерживаемом `dtype` возвращается копия исходного DataFrame даже при `only_list=True`. Значения исходного столбца перед разделением преобразуются в строки. В текущем коде `dtype='numeric'` не проходит предварительную проверку типа pandas; для автоматического числового преобразования оставьте `dtype=None`.
