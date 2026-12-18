# Easyframe

Инструменты для работы с таблицами на основе `pandas`: чтение и экспорт файлов, обработка DataFrame и запросы к ClickHouse и MySQL. Для новых сценариев можно использовать отдельные функции; класс `Object` также доступен для существующего кода и ноутбуков.

## Установка

Из корня проекта создайте виртуальное окружение и установите зависимости:

```bash
python -m venv .venv
source .venv/bin/activate          # Linux / macOS
python -m pip install -r reqirements.txt
```

На Windows активация: `.venv\Scripts\activate`. Для `mysqlclient` могут понадобиться системные библиотеки MySQL или MariaDB.

Создайте в корне проекта `.env` и укажите пути к проекту, входным и выходным файлам:

```dotenv
ROOT_DIR=/путь/к/easyframe
INPUT_=/путь/к/easyframe/Input
OUTPUT_=/путь/к/easyframe/Output
```

Эти переменные обязательны при импорте модулей проекта. Для подключения к базе дополнительно укажите её параметры — [пример настройки](.docs/database.md#настройка). Не публикуйте `.env` с паролями.

## Быстрый старт

```python
from Code.scripts.functions import read_file, cast, drop_cols, export

# read_file возвращает pandas.DataFrame; также можно использовать pd.read_csv / pd.read_excel.
df = read_file("users.csv")
df = cast(df, "id", "Int64", mode="clear")
df = drop_cols(df, "temporary_column")
export(df, name="users_clean", ex_type="xlsx")
```

Функции обработки возвращают `DataFrame`; `list_unconcatenate` может вернуть `Series`. Результат нужно присвоить переменной. `export` сохраняет файл и возвращает исходный DataFrame; после сохранения он пытается открыть папку.

## Функции и Object

В [functions.py](Code/scripts/functions.py) собраны отдельные функции для чтения, обработки, объединения и экспорта таблиц. Они работают с обычными pandas-объектами; аргументы и примеры каждой функции описаны в [справочнике](.docs/functions.md).

Класс [Object](Code/scripts/processing.py) **(устаревший интерфейс)** сохранён для существующего кода и ноутбуков. Его методы и цепочки вызовов описаны в [прежнем руководстве](.docs/object-legacy.md); для новых сценариев можно использовать функции.

## Возможности

- Чтение CSV, TXT и XLSX и экспорт в CSV или XLSX.
- Приведение типов, переименование и выбор столбцов, заполнение пропусков, замена значений и удаление дубликатов.
- Объединение и конкатенация таблиц, разворачивание списков из строк.
- Запросы к ClickHouse и MySQL с параметрами, результат — DataFrame.
- Класс `Object` (устаревший интерфейс) в `Code/scripts/processing.py` для существующих ноутбуков.

## Документация

| Задача | Документация |
|---|---|
| Обрабатывать DataFrame и работать с файлами | [Функции и файлы](.docs/functions.md) |
| Подключиться к ClickHouse | [ClickHouseConn](.docs/database.md#clickhouseconn) · [utc в ClickHouse](.docs/database.md#clickhouse-аргумент-utc-и-время) |
| Подключиться к MySQL | [MySQLConn](.docs/database.md#mysqlconn) |
| Использовать класс `Object` | [Руководство по Object (устаревший интерфейс)](.docs/object-legacy.md) |

[Журнал изменений](CHANGELOG.md)

Руководство по `Object` сохранено из прежнего README и описывает интерфейс класса, а не новые отдельные функции.

## Структура

```text
Code/scripts/functions.py   функции для DataFrame и файлов
Code/scripts/processing.py  класс Object
Code/scripts/db.py          подключения к базам данных
Code/                       шаблоны и примеры в Jupyter
work_case/                  рабочие скрипты и ноутбуки пользователя
Input/ и Output/            каталоги для файлов
.docs/                      подробная документация
```

Папку `work_case/` можно использовать для своих рабочих задач: возьмите подходящий ноутбук из `Code/` как образец и адаптируйте его к своим данным.
