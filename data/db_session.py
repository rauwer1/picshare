import sqlalchemy as sa
import os
import sqlalchemy.orm as orm
from sqlalchemy.orm import Session

SqlAlchemyBase = orm.declarative_base()

__factory = None


def global_init(db_file):
    global __factory

    if __factory:
        return

    database_url = os.environ.get("DATABASE_URL", "").strip()
    if database_url:
        # Neon provides a PostgreSQL connection URL.
        if database_url.startswith("postgres://"):
            database_url = "postgresql://" + database_url[len("postgres://"):]
        url = sa.engine.make_url(database_url)
        if url.drivername == "postgresql":
            url = url.set(drivername="postgresql+psycopg")
        engine = sa.create_engine(url, pool_pre_ping=True, pool_size=2, max_overflow=1)
    else:
        if not db_file or not db_file.strip():
            raise Exception("Необходимо указать файл базы данных.")
        engine = sa.create_engine(f"sqlite:///{db_file.strip()}?check_same_thread=False")
    __factory = orm.sessionmaker(bind=engine)

    # noinspection PyUnresolvedReferences
    from . import __all_models

    SqlAlchemyBase.metadata.create_all(engine)


def create_session() -> Session:
    global __factory
    return __factory()
