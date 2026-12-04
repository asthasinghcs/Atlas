import models  # Register ORM tables for autogeneration.
from alembic import context

from db.base import Base
from db.database import engine


if context.is_offline_mode():
    context.configure(
        dialect_name=engine.dialect.name, target_metadata=Base.metadata,
        literal_binds=True, dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
