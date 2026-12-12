from alembic import context
from database import engine

with context.config.attributes.get("isolated", engine).connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
