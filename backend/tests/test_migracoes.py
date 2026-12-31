from alembic import command


def test_migracoes_acompanham_os_modelos(engine, alembic_config):
    """Falha se um modelo mudar sem a migração correspondente."""
    command.check(alembic_config)
