from alembic import context
from sqlalchemy import create_engine, pool

from app.models import drift, evidence, remediation  # noqa: F401
from app.models.facts import Base
from app.settings import Settings

database_url = Settings().database_url

if context.is_offline_mode():
    context.configure(
        url=database_url, target_metadata=Base.metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(database_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
