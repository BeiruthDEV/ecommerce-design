"""A avaliação também pode estar errada: confere os rótulos e a régua antes de confiar nela."""

import json
from datetime import date

import pytest

from app.supplier_messages.reader import ReadResult
from app.supplier_messages.rules import RuleReader
from app.supplier_messages.schemas import Reading
from evals.run import DADOS, classificar, medir, relatorio

CASOS = {c["texto"]: c for c in json.loads(DADOS.read_text(encoding="utf-8"))["mensagens"]}


class Gabarito:
    """Responde sempre o rótulo. Se não tirar 100%, um rótulo ou o corretor está errado."""

    name = "gabarito"

    def read(self, text: str, lines: list, today: date) -> ReadResult:
        esperado = CASOS[text]["esperado"]
        if isinstance(esperado, str):
            tipo = "duvida" if esperado == "pessoa" else "sem_mudanca"
            return ReadResult(Reading(kind=tipo, changes=[]))
        mudancas = [
            {
                "product_id": int(produto),
                "deliveries": [
                    {"expected_on": dia, "quantity": q} for dia, q in m["entregas"].items()
                ],
                "rest": "cancelado" if m["cancela"] else "nada_sobra",
                "quote": text[:300],
            }
            for produto, m in esperado.items()
        ]
        return ReadResult(Reading.model_validate({"kind": "mudanca", "changes": mudancas}))


class SempreDuvida:
    name = "sempre_duvida"

    def read(self, text: str, lines: list, today: date) -> ReadResult:
        return ReadResult(Reading(kind="duvida", changes=[]))


def test_gabarito_acerta_tudo():
    assert {t.nota for t in medir(Gabarito(), 1)} == {"certa"}


def test_mandar_tudo_para_uma_pessoa_nao_parece_bom():
    notas = [t.nota for t in medir(SempreDuvida(), 1)]

    assert notas.count("certa") / len(notas) < 0.5
    assert set(notas) == {"certa", "cautelosa"}


@pytest.mark.parametrize(
    "esperado, obtido, nota",
    [
        ("pessoa", {"1": {}}, "errada"),
        ({"1": {}}, {"2": {}}, "errada"),
        ({"1": {}}, "sem_mudanca", "ignorada"),
        ("pessoa", "sem_mudanca", "ignorada"),
        ("sem_mudanca", "pessoa", "cautelosa"),
    ],
)
def test_erro_perigoso_nao_se_mistura_com_cautela(esperado, obtido, nota):
    assert classificar(esperado, obtido) == nota


def test_relatorio_do_leitor_por_regras_esta_atualizado():
    leitor = RuleReader()
    publicado = DADOS.parents[2] / "docs/leitura/regras.md"

    assert publicado.read_text(encoding="utf-8") == relatorio(leitor, medir(leitor, 1))
