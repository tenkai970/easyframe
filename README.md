# Easyframe

Easyframe помогает собрать выгрузку из файлов и баз данных в Jupyter. Данные из CSV, TXT, Excel, ClickHouse и MySQL можно объединить в pandas, очистить, свести в отчёт и сохранить в XLSX или CSV.

Для новой задачи скопируйте подходящий [ноутбук из Code](Code/) в `work_case/`. В этих примерах функции из [functions.py](Code/scripts/functions.py) работают с обычными `pandas.DataFrame`, поэтому между вызовами можно использовать любые методы pandas.

[Установка](#установка) · [Быстрый старт](#быстрый-старт) · [Шаблоны](#шаблоны) · [Запросы к базам данных](#запросы-к-базам-данных) · [Справочники](#справочники)

## Установка

Рекомендуемая версия для локального запуска — Python 3.11. Выполните команды из корня проекта. Для сборки `mysqlclient` могут понадобиться системные библиотеки MySQL или MariaDB.

**Windows · PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r reqirements.txt
```

**Linux и macOS · Bash**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Пути к файлам

Укажите абсолютные пути в переменных окружения или в локальном файле `.env` в корне проекта. Замените путь к проекту во всех трёх строках.

```dotenv
ROOT_DIR=D:/Projects/Easyframe
INPUT_=D:/Projects/Easyframe/Input
OUTPUT_=D:/Projects/Easyframe/Output
```

При импорте `functions`, `db` или `processing` загрузчик проверяет все три переменные и меняет рабочую папку на `ROOT_DIR`. Убедитесь, что каталоги существуют. Для работы только с файлами параметры базы не нужны.

**Не записывайте пароли в отслеживаемый Git файл.** Проверьте `git ls-files -- .env`. Если команда выводит `.env`, задавайте учётные данные через переменные окружения вне репозитория.

### Запуск Jupyter

```bash
python -m jupyterlab
```

Выберите ядро из созданного окружения. Рабочей папкой ядра должен быть корень проекта, чтобы был доступен импорт `Code.scripts`. Проверить текущую папку в ноутбуке можно командой `%pwd`, сменить её — `%cd D:/Projects/Easyframe`.

## Быстрый старт

### Объединить две таблицы по ID

Положите в `Input/` файлы `orders.csv` с разделителем `;` и `clients.xlsx`. В обоих нужен столбец `client_id`. Если в справочнике клиентов каждому ID соответствует одна строка, результат сохранит число строк исходной выгрузки заказов.

```python
from Code.scripts.functions import read_file, join_df, export

a = read_file('orders.csv', sep=';')
b = read_file('clients.xlsx')

joined = join_df(a, b, on='client_id', how='left')
export(joined, name='orders_with_clients')
```

Результат появится в `Output/orders_with_clients.xlsx`. По умолчанию `export` сохраняет таблицу без индекса и пытается открыть папку с результатом.

### Собрать два файла в один и удалить дубликаты

Возьмите две выгрузки с одинаковыми столбцами. В примере удаляются только полностью совпадающие строки. Для удаления повторов по ключу передайте в `deduplicate` аргумент `subset='order_id'`.

```python
from Code.scripts.functions import read_file, concat_objects, deduplicate, export

a = read_file('january.xlsx')
b = read_file('february.xlsx')

combined = concat_objects(a, b, axis=0)
combined = deduplicate(combined)
export(combined, name='orders_combined', ex_type='csv', sep=';')
```

Сохраняйте результат преобразования в переменную. Это относится также к `cast`, `rename_cols`, `drop_cols`, `fill_missing` и `replace_values`.

## Шаблоны

В [Code](Code/) и [Functions templates](.docs/Functions%20templates/) лежат одинаковые функциональные примеры. В двух других наборах те же задачи показаны через pandas и прежний класс `Object`.

| Набор | Чтение | Объединение | Экспорт |
|---|---|---|---|
| [Functions templates](.docs/Functions%20templates/) | `read_file()` | `join_df()` | `export()` |
| [Pandas templates](.docs/Pandas%20templates/) | `pd.read_csv()`, `pd.read_excel()` | `a.merge()` | `df.to_excel()` |
| [Object templates](.docs/Object%20templates/) | `Object()` | `a.join_df()` | `obj.export()` |

В варианте pandas пути к файлам задаются в первой ячейке. Из модулей проекта используются только классы подключения к БД. Класс `Object` сохранён для совместимости со старыми ноутбуками.

| Ноутбук | Для чего использовать |
|---|---|
| [1. join_new](Code/1.%20join_new.ipynb) | Объединить CSV и Excel по общему ключу |
| [2. join_multy](Code/2.%20join_multy.ipynb) | Переименовать столбцы и последовательно объединить три таблицы |
| [3. concat](Code/3.%20concat.ipynb) | Собрать строки нескольких файлов и удалить дубликаты |
| [4. pivot](Code/4.%20pivot.ipynb) | Собрать помесячные файлы, добавить справочник и построить сводную таблицу с итогами |
| [5. Query](Code/5.%20Query.ipynb) | Выполнить запросы к MySQL и ClickHouse с параметрами |
| [Clear](Code/Clear.ipynb) | Посмотреть пути входной и выходной папок без удаления файлов |

Перед запуском замените имена файлов, ключи объединения и названия столбцов на свои. В `Query.ipynb` укажите доступные базы и таблицы.

## Запросы к базам данных

Задайте `HOST`, `PORT`, `USER` и `PASSWORD` с префиксом нужной базы — `CLICKHOUSE_` или `MYSQL_`. Имя базы передайте в `dbname`. Подробности и примеры параметров приведены в [настройках подключения](.docs/database.md#настройка).

Для проверки соединения достаточно запроса без обращения к рабочим таблицам. Замените `db_one` на имя доступной базы. Подключение открывается при создании объекта.

### ClickHouse

```python
from Code.scripts.db import ClickHouseConn

click = ClickHouseConn(dbname='db_one')
try:
    result = click.query('SELECT 1 AS value')
finally:
    click.close()

if result is not None:
    print(result.head())
```

### MySQL

```python
from Code.scripts.db import MySQLConn

mysql = MySQLConn(dbname='db_one')
try:
    result = mysql.query('SELECT 1 AS value')
finally:
    mysql.close()

if result is not None:
    print(result.head())
```

Успешный запрос возвращает `DataFrame`, в том числе с нулём строк. При ошибке подключения или выполнения запроса `query()` может вернуть `None`. В этом случае проверьте сообщения в логе.

## Структура проекта

```text
Easyframe/
├── Code/
│   ├── scripts/
│   │   ├── functions.py    чтение, обработка и экспорт таблиц
│   │   ├── db.py           ClickHouseConn и MySQLConn
│   │   ├── processing.py   класс Object
│   │   ├── load_env.py     загрузка окружения и проверка путей
│   │   └── logger.py       настройка логирования
│   └── *.ipynb             функциональные шаблоны
├── .docs/
│   ├── Functions templates/
│   ├── Pandas templates/
│   ├── Object templates/
│   ├── functions.md
│   ├── database.md
│   └── object-legacy.md
├── Input/                  исходные файлы
├── Output/                 готовые выгрузки
├── work_case/              рабочие ноутбуки и скрипты
├── .env                    локальные настройки
├── .gitignore
├── reqirements.txt
├── CHANGELOG.md
└── README.md
```

## Справочники

- [Функции для работы с таблицами и файлами](.docs/functions.md)
- [ClickHouseConn](.docs/database.md#clickhouseconn) · [MySQLConn](.docs/database.md#mysqlconn) · [Время и часовые пояса](.docs/database.md#время-и-часовые-пояса)
- [Руководство по классу Object](.docs/object-legacy.md)
- [Журнал изменений](CHANGELOG.md)
