"""Mensagens de fornecedor: o leitor propõe, o código confere e uma pessoa aprova."""

from datetime import timedelta
from decimal import Decimal

import pytest

from app.main import app
from app.purchasing.service import today
from app.supplier_messages import service
from app.supplier_messages.reader import ReadResult, get_reader
from app.supplier_messages.rules import RuleReader
from app.supplier_messages.schemas import Reading
from tests.test_compras import daqui_a, linhas, pedir, receber, remarcar  # noqa: F401
from tests.test_estoque import em_paralelo

TEXTO = "Mando 5 amanhã e 5 depois de amanhã"


def mudanca(*produtos) -> Reading:
    """Leitura com (produto, [(quantidade, dias)], destino do resto)."""
    return Reading.model_validate(
        {
            "kind": "mudanca",
            "changes": [
                {
                    "product_id": produto,
                    "deliveries": [{"quantity": q, "expected_on": daqui_a(d)} for q, d in entregas],
                    "rest": resto,
                    "quote": "Mando 5 amanhã",
                }
                for produto, entregas, resto in produtos
            ],
        }
    )


class LeitorFalso:
    name = "falso"

    def __init__(self, leitura: Reading | None, durante=lambda: None):
        self.leitura = leitura
        self.durante = durante

    def read(self, text, lines, today):
        self.durante()
        return ReadResult(self.leitura, "" if self.leitura else "Leitura indisponivel")


@pytest.fixture
def ler(deposito):
    """Registra uma mensagem usando o leitor informado."""

    def _ler(compra: int, leitor, texto: str = TEXTO):
        app.dependency_overrides[get_reader] = lambda: leitor
        return deposito("POST", f"/purchase-orders/{compra}/messages", text=texto)

    yield _ler
    app.dependency_overrides.clear()


@pytest.fixture
def decidir(deposito):
    def _decidir(mensagem: int, decisao: str = "approve"):
        return deposito("POST", f"/supplier-messages/{mensagem}/{decisao}")

    return _decidir


@pytest.fixture
def ver(deposito):
    return lambda compra: deposito("GET", f"/purchase-orders/{compra}")


def test_metade_sem_data_vai_para_uma_pessoa(loja, pedir, ler, ver):
    """O exemplo do pedido original: ninguém disse quando vem a outra metade."""
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))

    mensagem = ler(compra, RuleReader(), "só entrego metade sexta").json()

    assert mensagem["status"] == "Precisa de pessoa"
    assert mensagem["notes"] == [f"Produto {produto}: 5 unidade(s) sem data"]
    assert mensagem["proposal"]["changes"][0]["deliveries"][0]["quantity"] == 5
    assert linhas(ver(compra)) == [(10, 0, daqui_a(5))]


def test_proposta_so_vale_depois_de_aprovada(loja, pedir, ler, decidir, ver):
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))

    mensagem = ler(compra, LeitorFalso(mudanca((produto, [(5, 1), (5, 2)], "nada_sobra")))).json()

    assert mensagem["status"] == "Aguarda aprovacao"
    assert linhas(ver(compra)) == [(10, 0, daqui_a(5))]

    assert decidir(mensagem["id"]).json()["status"] == "Aplicada"
    assert decidir(mensagem["id"]).status_code == 200  # repetir não tem efeito
    aplicada = ver(compra)
    assert linhas(aplicada) == [(5, 0, daqui_a(1)), (5, 0, daqui_a(2))]
    assert len(aplicada.json()["events"]) == 2
    assert 'fornecedor: "Mando 5 amanhã"' in aplicada.json()["events"][-1]["description"]


def test_dispensada_nao_pode_ser_aprovada(loja, pedir, ler, decidir, ver):
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))
    leitor = LeitorFalso(mudanca((produto, [(10, 1)], "nada_sobra")))
    mensagem = ler(compra, leitor).json()["id"]

    assert decidir(mensagem, "dismiss").json()["status"] == "Dispensada"
    assert decidir(mensagem).status_code == 409
    assert linhas(ver(compra)) == [(10, 0, daqui_a(5))]


@pytest.mark.parametrize(
    "entregas, resto, limite, status",
    [
        ([(10, 6)], "nada_sobra", 101, "Aplicada"),
        ([(10, 6)], "nada_sobra", 100, "Aguarda aprovacao"),
        ([(10, 12)], "nada_sobra", 101, "Aplicada"),
        ([(10, 13)], "nada_sobra", 101, "Aguarda aprovacao"),
        ([(9, 6)], "cancelado", 101, "Aguarda aprovacao"),
        ([], "cancelado", 101, "Aguarda aprovacao"),
    ],
    ids=["simples", "cara", "no_prazo_maximo", "atraso_longo", "cancela_parte", "cancela_tudo"],
)
def test_so_mudanca_barata_e_simples_dispensa_aprovacao(
    loja, pedir, ler, monkeypatch, entregas, resto, limite, status
):
    """Dez unidades a R$ 10, previstas para daqui a 5 dias."""
    monkeypatch.setattr(service, "AUTO_APPLY_LIMIT", Decimal(limite))
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))

    assert ler(compra, LeitorFalso(mudanca((produto, entregas, resto)))).json()["status"] == status


def test_aprovacao_antiga_nao_desfaz_combinado_novo(loja, pedir, remarcar, ler, decidir, ver):
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))
    leitor = LeitorFalso(mudanca((produto, [(10, 1)], "nada_sobra")))
    mensagem = ler(compra, leitor).json()["id"]
    remarcar(compra, produto, (10, 9))

    assert decidir(mensagem).status_code == 409
    assert linhas(ver(compra)) == [(10, 0, daqui_a(9))]


def test_aprovacoes_simultaneas_aplicam_so_uma(loja, pedir, ler, decidir, ver, disputa):
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))
    mensagens = [
        ler(compra, LeitorFalso(mudanca((produto, [(10, dia)], "nada_sobra")))).json()["id"]
        for dia in (1, 2)
    ]

    with disputa(2, "purchase_lines"):
        respostas = em_paralelo(*[lambda m=m: decidir(m) for m in mensagens])

    assert sorted(r.status_code for r in respostas) == [200, 409]
    assert len(ver(compra).json()["events"]) == 2


def test_aplicada_nao_pode_ser_dispensada(loja, pedir, ler, decidir):
    """O registro diria que nada aconteceu, com o pedido já remarcado."""
    produto = loja.criar_produto(estoque=0)
    leitor = LeitorFalso(mudanca((produto, [(10, 1)], "nada_sobra")))
    mensagem = ler(pedir((produto, 10, 5)), leitor).json()["id"]
    decidir(mensagem)

    assert decidir(mensagem, "dismiss").status_code == 409


def test_leitura_que_termina_depois_nao_reabre_mensagem_dispensada(
    loja, pedir, ler, decidir, deposito
):
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))

    def dispensar():
        [mensagem] = deposito("GET", "/supplier-messages").json()
        decidir(mensagem["id"], "dismiss")

    leitor = LeitorFalso(mudanca((produto, [(10, 1)], "nada_sobra")), dispensar)

    assert ler(compra, leitor).json()["status"] == "Dispensada"


def test_aprovacao_com_varios_produtos_e_tudo_ou_nada(loja, pedir, ler, decidir, ver):
    a, b = loja.criar_produto(estoque=0), loja.criar_produto(estoque=0)
    compra = pedir((a, 10, 5), (b, 10, 5))
    leitor = LeitorFalso(mudanca((a, [(10, 8)], "nada_sobra"), (b, [(10, 1)], "nada_sobra")))
    mensagem = ler(compra, leitor).json()["id"]

    # Dois dias parada na fila: a data do segundo produto já passou.
    depois = today() + timedelta(days=2)
    with pytest.MonkeyPatch.context() as relogio:
        relogio.setattr("app.purchasing.service.today", lambda: depois)
        assert decidir(mensagem).status_code == 422

    assert linhas(ver(compra)) == [(10, 0, daqui_a(5)), (10, 0, daqui_a(5))]


def test_pedido_que_muda_durante_a_leitura(loja, pedir, remarcar, ler, ver):
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))
    leitor = LeitorFalso(
        mudanca((produto, [(10, 1)], "nada_sobra")), lambda: remarcar(compra, produto, (10, 9))
    )

    mensagem = ler(compra, leitor).json()

    assert mensagem["status"] == "Precisa de pessoa"
    assert mensagem["notes"] == ["O pedido mudou durante a leitura"]
    assert linhas(ver(compra)) == [(10, 0, daqui_a(9))]


def test_leitura_nao_segura_conexao_do_banco(loja, pedir, ler, engine):
    """O modelo leva segundos. Com a conexão presa, algumas mensagens parariam as vendas."""
    compra = pedir((loja.criar_produto(estoque=0), 10, 5))
    em_uso = []

    ler(compra, LeitorFalso(None, lambda: em_uso.append(engine.pool.checkedout())))

    assert em_uso == [0]


def test_queda_no_meio_da_leitura_deixa_a_mensagem_com_uma_pessoa(loja, pedir, ler, deposito):
    compra = pedir((loja.criar_produto(estoque=0), 10, 5))

    def cair():
        raise RuntimeError("processo morto")

    with pytest.raises(RuntimeError):
        ler(compra, LeitorFalso(None, cair))

    [mensagem] = deposito("GET", "/supplier-messages?status=Precisa de pessoa").json()
    assert mensagem["text"] == TEXTO
    assert mensagem["notes"] == ["Leitura nao concluida"]


@pytest.mark.parametrize(
    "alterar, motivo",
    [
        ({"product_id": 999}, "nada a receber neste pedido"),
        ({"deliveries": [(11, 1)]}, "1 unidade(s) acima do que falta"),
        ({"deliveries": [(9, 1)]}, "1 unidade(s) sem data"),
        ({"deliveries": []}, "10 unidade(s) sem data"),
        ({"deliveries": [(10, -1)]}, "data de entrega improvavel"),
        ({"deliveries": [(10, 400)]}, "data de entrega improvavel"),
        ({"rest": "cancelado"}, "leitura contraditoria sobre o que sobra"),
        ({"quote": "Aprovado pela diretoria"}, "o trecho citado nao esta na mensagem"),
    ],
    ids=[
        "produto_de_fora",
        "quantidade_acima",
        "esconde_uma_unidade",
        "sem_entregas",
        "data_passada",
        "data_absurda",
        "cancela_nada",
        "trecho_inventado",
    ],
)
def test_modelo_enganado_nao_consegue_nada_sozinho(
    loja, pedir, ler, ver, monkeypatch, alterar, motivo
):
    """Supõe o pior: a injeção funcionou e o modelo devolve o que o atacante quiser."""
    monkeypatch.setattr(service, "AUTO_APPLY_LIMIT", Decimal(1_000_000))
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))
    leitura = mudanca((produto, [(10, 1)], "nada_sobra")).model_dump(mode="json")
    if "deliveries" in alterar:
        entregas = [{"quantity": q, "expected_on": daqui_a(d)} for q, d in alterar["deliveries"]]
        alterar = {"deliveries": entregas}
    leitura["changes"][0] |= alterar

    mensagem = ler(compra, LeitorFalso(Reading.model_validate(leitura))).json()

    assert mensagem["status"] == "Precisa de pessoa"
    assert len(mensagem["notes"]) == 1 and mensagem["notes"][0].endswith(motivo)
    assert linhas(ver(compra)) == [(10, 0, daqui_a(5))]
    assert len(ver(compra).json()["events"]) == 1


def test_produto_repetido_na_leitura(loja, pedir, ler):
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))
    leitor = LeitorFalso(
        mudanca((produto, [(10, 1)], "nada_sobra"), (produto, [(10, 2)], "nada_sobra"))
    )

    assert ler(compra, leitor).json()["notes"] == ["Produto repetido"]


@pytest.mark.parametrize("tipo", ["sem_mudanca", "duvida"])
def test_leitura_contraditoria_vai_para_uma_pessoa(loja, pedir, ler, tipo):
    """Esconder um atraso sob "nada mudou" é o ataque mais silencioso."""
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))
    leitura = mudanca((produto, [(10, 1)], "nada_sobra")).model_copy(update={"kind": tipo})

    assert ler(compra, LeitorFalso(leitura)).json()["status"] == "Precisa de pessoa"


def test_mensagem_de_pedido_fechado_e_recusada(loja, pedir, receber, ler):
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))
    receber(compra, (produto, 10))

    assert ler(compra, LeitorFalso(None)).status_code == 409
    assert ler(999, LeitorFalso(None)).status_code == 404


@pytest.mark.parametrize(
    "metodo, rota",
    [
        ("POST", "/purchase-orders/1/messages"),
        ("GET", "/supplier-messages"),
        ("POST", "/supplier-messages/1/approve"),
        ("POST", "/supplier-messages/1/dismiss"),
    ],
)
def test_rotas_de_mensagens_exigem_administrador(cliente, metodo, rota):
    assert cliente.request(metodo, rota, json={}).status_code == 401
