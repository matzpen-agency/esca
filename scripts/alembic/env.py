import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

import os
import ssl
from logging.config import fileConfig

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Override sqlalchemy.url with environment variable if present
db_url = os.getenv("DATABASE_URL")
if db_url:
    config.set_main_option("sqlalchemy.url", db_url)

def get_pg_ssl_config():
    mode = os.getenv("POSTGRES_SSL_MODE", "prefer")
    if mode == "disable":
        return False
    if mode in ["allow", "prefer", "require"]:
        return mode
    
    ca_cert_path = os.getenv("CA_CERT_PATH")
    pg_tls_cert = os.getenv("PG_TLS_CERT_FILE")
    pg_tls_key = os.getenv("PG_TLS_KEY_FILE")

    # For verify-ca and verify-full, or if explicit certs are provided, use SSLContext
    if mode in ["verify-ca", "verify-full"] or pg_tls_cert:
        ssl_context = ssl.create_default_context(cafile=ca_cert_path)
        if mode == "verify-ca":
            ssl_context.check_hostname = False
        
        if pg_tls_cert and pg_tls_key:
            ssl_context.load_cert_chain(
                certfile=pg_tls_cert, 
                keyfile=pg_tls_key
            )
        return ssl_context
    
    return mode

# add your model's MetaData object here
# for 'autogenerate' support
from sqlmodel import SQLModel
import esca_core.models  # noqa: F401
target_metadata = SQLModel.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine
    and associate a connection with the context.

    """

    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args={"ssl": get_pg_ssl_config()}
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""

    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
