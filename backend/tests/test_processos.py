"""Encontrado pelo simulador de caos: o worker parava sem que nenhum teste percebesse.

Os testes importam tudo no mesmo processo. Em produção cada processo importa só o que
usa, e uma tabela que ele não conhece quebra toda gravação que a referencia.
"""

import subprocess
import sys

import pytest

from tests.conftest import BACKEND


@pytest.mark.parametrize("modulo", ["app.main", "app.worker", "app.seed"])
def test_processo_conhece_todas_as_tabelas_que_usa(modulo):
    codigo = f"import {modulo}; from app.database import Base; Base.metadata.sorted_tables"

    processo = subprocess.run(
        [sys.executable, "-c", codigo], cwd=BACKEND, capture_output=True, text=True, timeout=30
    )

    assert processo.returncode == 0, processo.stderr[-500:]
