import re
import clickhouse_connect
import sqlalchemy
import pandas as pd
import os

from   Code.scripts.logger import create_logger
from   Code.scripts.load_env import load_env
from   abc import ABC, abstractmethod
from   typing import Any

"""
Модуль для подключения и выполнения SQL-запросов к различным СУБД.

Поддерживаются:
    - ClickHouse;
    - MySQL (через SQLAlchemy).

Все параметры подключения считываются из .env файла.
"""

load_env()
logger = create_logger()


class DBcon(ABC):
    """
    Абстрактный базовый класс для подключения к базам данных.

    Определяет единый интерфейс для создания соединения,
    выполнения SQL-запросов и корректного закрытия подключения.
    """
    @abstractmethod
    def connect(self):
        """
        Абстрактный базовый класс для подключения к базам данных.

        Определяет единый интерфейс для создания соединения,
        выполнения SQL-запросов и корректного закрытия подключения.
        """
        pass

    @abstractmethod
    def query(self):
        """
        Выполняет SQL-запрос.

        Returns:
            pd.DataFrame | None:
                Результат выполнения запроса.
        """
        pass

    @abstractmethod
    def close(self):
        """
        Закрывает соединение с базой данных.

        Returns:
            None
        """
        pass

class ClickHouseConn(DBcon):
    """
    Класс подключения к базе данных ClickHouse.

    Авторизация выполняется через переменные окружения
    с префиксом CLICKHOUSE_.

    Attributes:
        dbname (str | None):
            Имя базы данных.
        conn:
            Активное соединение с ClickHouse.
    """
    def __init__(self, dbname: str = None):
        """
        Создаёт объект подключения к ClickHouse.

        Args:
            dbname:
                Имя базы данных.
        """
        self.prefix = 'CLICKHOUSE_'
        self.dbname = dbname
        self.conn   = None
        self.__auth = {
            'HOST'      :'',
            'PORT'      :'',
            'USER'      :'',
            'PASSWORD'  :''
        }
        self.conn   = self.connect()


    def connect(self):
        """
        Создаёт подключение к ClickHouse.

        Если соединение уже активно,
        используется существующее.

        Returns:
            clickhouse_connect.driver.Client | None:
                Активное соединение либо None.
        """
        if self.conn is not None:
            try:
                self.conn.ping()
                logger.info("Соединение с %s уже активно, использование старого подключения", self.prefix[:-1])
                return self.conn
            except Exception as Ex:
                logger.warning("Существующее соединение с %s не отвечает, пересоздаие", self.prefix[:-1])
                self.conn = None

        for key in self.__auth.keys():
            env_key = os.getenv(self.prefix + key)
            if not os.getenv(self.prefix + key):
                logger.error(
                    'Нет необходимого ключа в .env: %s\nПодключение отменено',
                    self.prefix + key
                )
                return None

            self.__auth[key] = int(env_key) if key == 'PORT' else str(env_key)
        try:
            client = clickhouse_connect.get_client(
                host        = self.__auth['HOST'],
                port        = self.__auth['PORT'],
                username    = self.__auth['USER'],
                password    = self.__auth['PASSWORD'],
                database    = self.dbname
            )
            logger.info("Успешное подключение к %s!", self.prefix[:-1])
            return client
        except Exception as Ex:
            logger.error(
                'Не удалось создать соединение с %s\n%s\nПодключение отменено\n',
                 self.prefix[:-1],Ex
            )
            return None
    def query(self,
              qbody: str = 'SELECT 1',
              params: dict[str, Any] | None = None,
              utc: bool = False,
              auto_params: bool = True
              ) -> pd.DataFrame | None:
        """
        Выполняет SQL-запрос к ClickHouse.

        Args:
            qbody:
                SQL-запрос.
            params:
                Словарь параметров запроса. Имена параметров
                должны соответствовать именованным параметрам
                в qbody.
            utc:
                При False удалять часовой пояс из столбцов дат,
                сохраняя отображаемое время. При True оставлять
                часовые пояса без изменений; перевод в UTC не выполняется.
            auto_params:
                При True определять типы параметров вида {name} по
                значениям из params. Запись с явным типом, например
                {ids:Array(Int32)}, остаётся без изменений. При False
                запрос передаётся драйверу без такой обработки.

        Note:
            Автоматическая замена работает также внутри строк и
            комментариев SQL. Для таких запросов можно отключить
            auto_params и указать типы параметров явно.

        Returns:
            pd.DataFrame | None:
                Результат запроса или None при отсутствии подключения
                либо ошибке подготовки или выполнения запроса.
        """
        if self.conn is None:
            logger.error(
                'Нет созданного соединения с %s\nОтмена запроса',
                 self.prefix[:-1]
            )
            return None
        try:
            if auto_params:
                auto_qbody = self._prepare_query(
                    querry=qbody,
                    parameters=params or {}
                )
                query = self.conn.query_df(
                    query=auto_qbody,
                    parameters=params or {}
                )
            else:
                query = self.conn.query_df(
                    query=qbody,
                    parameters=params or {}
                )
            if not utc:
                utc_columns = query.select_dtypes(include="datetimetz").columns
                for column in utc_columns:
                    query[column] = query[column].dt.tz_localize(None)
            logger.info('Shape: %s', query.shape)
        except Exception as Ex:
            logger.error('Ошибка выполнения запроса!\n%s\n', Ex)
            return None
        return query

    def close(self):
        """
        Закрывает соединение с ClickHouse.

        Returns:
            None
        """
        if self.conn is None:
            # logger.warning('Нет активного соединения с %s для закрытия', self.prefix[:-1])
            return
        try:
            self.conn.close()
            # logger.info('Соединение с %s закрыто', self.prefix[:-1])
            self.conn = None
        except Exception as Ex:
            logger.error('Ошибка при закрытии соединения с %s\n%s', self.prefix[:-1], Ex)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

    @staticmethod
    def _clickhouse_type(value: Any) -> str:
        """
        Определяет тип параметра ClickHouse по значению Python.

        Поддерживаются bool, int в диапазоне Int64, float, str и
        непустые однородные списки, в том числе вложенные.

        Args:
            value: Значение параметра.

        Returns:
            Имя типа ClickHouse, например Int64 или Array(String).

        Raises:
            ValueError: Число не помещается в Int64, список пустой
                или неоднородный либо значение равно None.
            TypeError: Тип значения не поддерживается.

        Для таких значений тип можно указать явно в SQL, например
        {ids:Array(Int32)} или {name:Nullable(String)}.
        """
        # bool проверяем раньше int: в Python bool является подклассом int.
        if isinstance(value, bool):
            return "Bool"

        if isinstance(value, int):
            if not -(2**63) <= value < 2**63:
                raise ValueError(
                    "Целое число не помещается в Int64. "
                    "Укажите тип параметра явно в SQL."
                )
            return "Int64"

        if isinstance(value, float):
            return "Float64"

        if isinstance(value, str):
            return "String"

        if isinstance(value, list):
            if not value:
                raise ValueError(
                    "Невозможно определить тип пустого списка. "
                    "Укажите его явно, например {ids:Array(Int32)}."
                )

            element_types = {
                ClickHouseConn._clickhouse_type(item)
                for item in value
            }

            if len(element_types) != 1:
                raise ValueError(
                    "Элементы списка имеют разные типы. "
                    "Укажите тип параметра явно в SQL."
                )

            element_type = element_types.pop()
            return f"Array({element_type})"

        if value is None:
            raise ValueError(
                "Невозможно определить тип None. "
                "Укажите его явно, например {name:Nullable(String)}."
            )

        raise TypeError(
            f"Автоматическое определение типа {type(value).__name__} "
            "не поддерживается. Укажите тип параметра явно в SQL."
        )

    @staticmethod
    def _prepare_query(querry: str, parameters: dict[str, Any]) -> str:
        """
        Заменяет {name} на {name:ClickHouseType}.

        Параметры, у которых тип уже указан, не изменяются. Если
        parameters пустой, запрос возвращается без обработки.
        Поиск не различает SQL-код, строки и комментарии.

        Args:
            querry: Исходный SQL-запрос.
            parameters: Значения параметров для определения типов.

        Returns:
            SQL-запрос с типами для найденных параметров.

        Raises:
            ValueError: В непустом parameters отсутствует найденное имя
                или тип значения невозможно определить однозначно.
            TypeError: Тип значения не поддерживается.
        """
        if parameters == {}:
            return querry

        pattern = r"\{([^{}:]+)\}"

        def replace_parameter(match: re.Match) -> str:
            name = match.group(1)

            if name not in parameters:
                raise ValueError(f"Не передан параметр {name!r}.")

            parameter_type = ClickHouseConn._clickhouse_type(parameters[name])
            return f"{{{name}:{parameter_type}}}"

        # re.sub находит все совпадения pattern в querry,
        # передаёт каждое в replace_parameter как match
        # и заменяет совпадение строкой, которую вернула функция.
        return re.sub(pattern, replace_parameter, querry)


class MySQLConn(DBcon):
    """
    Класс подключения к MySQL через SQLAlchemy.

    Авторизация выполняется через переменные окружения
    с префиксом MYSQL_.

    Attributes:
        dbname (str | None):
            Имя базы данных.
        engine (sqlalchemy.Engine | None):
            SQLAlchemy Engine.
    """
    def __init__(self, dbname: str = None):
        """
        Создаёт объект подключения к MySQL.

        Args:
            dbname:
                Имя базы данных.
        """
        self.prefix      = 'MYSQL_'
        self.driver_name = "mysql+mysqldb"
        self.dbname      = dbname
        self.engine      = None
        self.__auth      = {
            'HOST'      :'',
            'PORT'      :'',
            'USER'      :'',
            'PASSWORD'  :''
        }
        self.engine = self.connect()


    def connect(self):
        """
        Создаёт SQLAlchemy Engine.

        При наличии активного соединения
        используется существующий Engine.

        Returns:
            sqlalchemy.Engine | None:
                Объект Engine либо None.
        """
        if self.engine is not None:
            try:
                with self.engine.connect():
                    pass
                logger.info("Соединение с %s уже активно, использование старого подключения", self.prefix[:-1])
                return self.engine
            except Exception as Ex:
                logger.warning("Существующее соединение с %s не отвечает, пересоздание\n%s", self.prefix[:-1],Ex)
                self.engine = None

        for key in self.__auth.keys():
            env_key = os.getenv(self.prefix + key)
            if not os.getenv(self.prefix + key):
                logger.error(
                    'Нет необходимого ключа в .env: %s\nПодключение отменено',
                    self.prefix + key
                )
                return None

            self.__auth[key] = int(env_key) if key == 'PORT' else env_key
        try:
            conn_url = sqlalchemy.URL.create(
                host        = self.__auth['HOST'],
                port        = self.__auth['PORT'],
                username    = self.__auth['USER'],
                password    = self.__auth['PASSWORD'],
                database    = self.dbname,
                drivername  = self.driver_name
            )
            engine = sqlalchemy.create_engine(conn_url, pool_pre_ping=True)
            with engine.connect():  # проверка пула на контекстном менеджере
                pass
            logger.info("Успешное подключение к %s!", self.prefix[:-1])
            return engine

        except Exception as Ex:
            logger.error(
                'Не удалось создать соединение с %s\n%s\nПодключение отменено\n',
                 self.prefix[:-1],Ex
            )
            return None

    def query(self,
              qbody: str = 'SELECT 1',
              params: dict[str, Any] | None = None,
              utc: bool = False
              ) -> pd.DataFrame | None:
        """
        Выполняет SQL-запрос к MySQL.

        Args:
            qbody:
                SQL-запрос.
            params
                 Словарь параметров запроса. Имена параметров
                должны соответствовать именованным параметрам
                в qbody.
            utc:
                Оставлять даты формата UTC

        Returns:
            pd.DataFrame | None:
                Результат выполнения запроса.
        """
        if self.engine is None:
            logger.error(
                'Нет созданного соединения с %s\nОтмена запроса',
                 self.prefix[:-1]
            )
            return None
        try:
            query = pd.read_sql(sql = sqlalchemy.text(qbody), con = self.engine, params=params or {})
            if not utc:
                utc_columns = query.select_dtypes(include="datetimetz").columns
                for column in utc_columns:
                    query[column] = query[column].dt.tz_localize(None)
            logger.info('Shape: %s', query.shape)
        except Exception as Ex:
            logger.error('Ошибка выполнения запроса!\n%s\n', Ex)
            return None
        return query

    def close(self):
        """
        Освобождает ресурсы SQLAlchemy Engine.

        Returns:
            None
        """
        if self.engine is None:
            # logger.warning('Нет активного соединения с %s для закрытия', self.prefix[:-1])
            return
        try:
            self.engine.dispose()
            # logger.info('Соединение с %s закрыто', self.prefix[:-1])
            self.engine = None
        except Exception as Ex:
            logger.error('Ошибка при закрытии соединения с %s\n%s', self.prefix[:-1], Ex)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

if __name__ == '__main__':
    click = ClickHouseConn()
    q = '''
        SELECT id, date
        from datalensmariadb.hotels_zakaz FINAL
        where id not in {ids:Array(Int32)}
        and 1 = {}
        limit 100
    '''
    params = {'ids': [1, 23, 12], 'one': 1}
    qu = click.query(q,params,utc=True)
    print(qu)
