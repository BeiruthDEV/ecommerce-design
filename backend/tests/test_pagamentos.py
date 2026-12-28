"""Reserva, cobrança, webhook e estorno quando o gateway ou a aplicação falham."""

import pytest
from fastapi.testclient import TestClient

from app import worker
from app.main import app
from app.models import Notification
from app.orders import checkout as checkout_module
from app.outbox.service import LEASE
from app.worker import expire_next_reservation
from tests.gateway import assinar, evento
from tests.test_estoque import em_paralelo

ALEM_DA_RESERVA = {"minutes": 31}  # a do Pix dura 30


def situacao(loja) -> tuple[str, str]:
    (pedido,) = loja.pedidos()
    return pedido.status, pedido.payment_status


# Reserva


def test_reserva_vencida_devolve_estoque_e_encerra_cobranca(loja, comprar, gateway):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")

    loja.avancar_tempo(**ALEM_DA_RESERVA)
    loja.rodar_worker()

    assert situacao(loja) == ("Cancelado", "cancelado")
    assert loja.estoque(produto) == 1
    assert gateway.cobranca()["status"] == "cancelado"


def test_reserva_vence_mesmo_com_gateway_fora_do_ar(loja, comprar, gateway):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")
    gateway.configurar(p_error=1)

    loja.avancar_tempo(**ALEM_DA_RESERVA)
    loja.rodar_worker()

    assert loja.estoque(produto) == 1
    assert "encerrar" in loja.tarefas_pendentes()


def test_reserva_dentro_do_prazo_nao_vence(loja, comprar):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")

    loja.avancar_tempo(minutes=28)
    loja.rodar_worker()

    assert situacao(loja) == ("Pendente", "pendente")


def test_dois_workers_expiram_a_reserva_uma_vez(loja, comprar, disputa):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")
    loja.avancar_tempo(**ALEM_DA_RESERVA)

    with disputa(participantes=2, tabela="orders"):
        resultados = em_paralelo(expire_next_reservation, expire_next_reservation)

    assert sorted(resultados) == [False, True]
    assert loja.estoque(produto) == 1


def test_pagamento_e_expiracao_simultaneos(loja, comprar, gateway, webhook, disputa):
    """Qualquer um pode vencer; o que não pode é ficar no meio do caminho."""
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")
    gateway.cliente_paga()
    chave = gateway.cobranca()["key"]
    loja.avancar_tempo(**ALEM_DA_RESERVA)

    with disputa(participantes=2, tabela="orders"):
        em_paralelo(lambda: webhook(chave, "aprovado"), expire_next_reservation)
    loja.rodar_worker()

    assert (*situacao(loja), loja.estoque(produto), gateway.cobranca()["status"]) in [
        ("Pago", "aprovado", 0, "aprovado"),
        ("Cancelado", "estornado", 1, "estornado"),
    ]


# Idempotência


def test_repetir_a_compra_com_a_mesma_chave(loja, comprar, gateway):
    produto = loja.criar_produto(estoque=5)

    primeira = comprar((produto, 1), chave="compra-0001")
    segunda = comprar((produto, 1), chave="compra-0001")

    assert (primeira.status_code, segunda.status_code) == (201, 200)
    assert primeira.json()["id"] == segunda.json()["id"]
    assert loja.estoque(produto) == 4
    assert gateway.cobranca()["captures"] == 1


def test_duplo_clique_simultaneo_cria_um_pedido(loja, comprar, gateway, disputa):
    produto = loja.criar_produto(estoque=5)

    with disputa(participantes=2, tabela="orders"):
        respostas = em_paralelo(*[lambda: comprar((produto, 1), chave="compra-0001")] * 2)

    assert sorted(r.status_code for r in respostas) == [200, 201]
    assert len(loja.pedidos()) == 1
    assert loja.estoque(produto) == 4
    assert gateway.cobranca()["captures"] == 1


def test_mesma_chave_em_compra_diferente_e_recusada(loja, comprar):
    produto = loja.criar_produto(estoque=5)
    comprar((produto, 1), chave="compra-0001")

    assert comprar((produto, 2), chave="compra-0001").status_code == 422
    assert loja.estoque(produto) == 4


def test_compra_recusada_por_estoque_nao_gasta_a_chave(loja, comprar):
    sem_estoque, com_estoque = loja.criar_produto(estoque=0), loja.criar_produto(estoque=1)

    assert comprar((sem_estoque, 1), chave="compra-0001").status_code == 400
    assert comprar((com_estoque, 1), chave="compra-0001").status_code == 201


# Gateway lento, mudo, recusando ou fora do ar


def test_gateway_lento_dentro_do_limite(loja, comprar, gateway):
    gateway.configurar(latency_ms=(150, 150))
    produto = loja.criar_produto(estoque=1)

    assert comprar((produto, 1)).json()["status"] == "Pago"


def test_cobrou_mas_a_resposta_se_perdeu(loja, comprar, gateway):
    """A consulta logo após o timeout descobre que a cobrança aconteceu."""
    gateway.programar("perder_resposta")
    produto = loja.criar_produto(estoque=1)

    assert comprar((produto, 1)).json()["status"] == "Pago"
    assert gateway.cobranca()["captures"] == 1


def test_pedido_de_cobranca_se_perdeu(loja, comprar, gateway):
    """A consulta mostra que nada foi cobrado; o worker tenta de novo depois."""
    gateway.programar("perder_pedido")
    produto = loja.criar_produto(estoque=1)

    resposta = comprar((produto, 1))
    assert (resposta.status_code, resposta.json()["status"]) == (201, "Pendente")
    assert gateway.cobrancas() == []

    loja.avancar_tempo(seconds=LEASE.total_seconds())
    loja.rodar_worker()

    assert situacao(loja) == ("Pago", "aprovado")
    assert gateway.cobranca()["captures"] == 1


def test_gateway_fora_do_ar_e_depois_de_volta(loja, comprar, gateway):
    """N6: o erro virava 500 e o estoque ficava preso."""
    gateway.configurar(p_error=1)
    produto = loja.criar_produto(estoque=1)
    assert comprar((produto, 1)).status_code == 201
    for _ in range(3):
        loja.avancar_tempo(minutes=1)
        loja.rodar_worker()
    assert situacao(loja) == ("Pendente", "pendente")

    gateway.configurar()
    loja.avancar_tempo(minutes=1)
    loja.rodar_worker()

    assert situacao(loja) == ("Pago", "aprovado")
    assert gateway.cobranca()["captures"] == 1


def test_cartao_recusado_devolve_estoque(loja, comprar, gateway):
    gateway.configurar(p_refuse=1)
    produto = loja.criar_produto(estoque=1)

    comprar((produto, 1))

    assert situacao(loja) == ("Cancelado", "recusado")
    assert loja.estoque(produto) == 1


# Queda da aplicação


def test_queda_depois_de_cobrar_e_antes_de_gravar(loja, comprar, gateway, monkeypatch):
    """N1: a cobrança se perdia, e a nova tentativa cobrava de novo."""
    produto = loja.criar_produto(estoque=5)

    def cair(*_):
        raise RuntimeError("processo derrubado")

    with monkeypatch.context() as queda:
        queda.setattr(checkout_module, "complete", cair)
        with pytest.raises(RuntimeError):
            comprar((produto, 1), chave="compra-0001")
    assert gateway.cobranca()["captures"] == 1
    assert situacao(loja) == ("Pendente", "pendente")

    # O cliente tenta de novo, e o worker termina o que ficou pela metade.
    assert comprar((produto, 1), chave="compra-0001").status_code == 200
    loja.avancar_tempo(seconds=LEASE.total_seconds())
    loja.rodar_worker()

    assert situacao(loja) == ("Pago", "aprovado")
    assert gateway.cobranca()["captures"] == 1
    assert loja.estoque(produto) == 4


def test_tarefa_de_worker_morto_volta_para_a_fila(loja, comprar, gateway, mudar_status, sessoes):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1))
    loja.rodar_worker()
    mudar_status(1, "Cancelado")
    with sessoes() as db:
        assert worker.claim(db).kind == "estornar"  # e o worker morre aqui

    loja.rodar_worker()
    assert situacao(loja) == ("Cancelado", "estorno_pendente")

    loja.avancar_tempo(seconds=LEASE.total_seconds())
    loja.rodar_worker()
    assert situacao(loja) == ("Cancelado", "estornado")


# Webhook


def test_webhook_confirma_o_pix(loja, comprar, gateway, webhook):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")
    cobranca = gateway.cliente_paga()

    assert webhook(cobranca["key"], "aprovado").status_code == 204
    assert situacao(loja) == ("Pago", "aprovado")


def test_webhook_duplicado_tem_um_efeito(loja, comprar, gateway, webhook, sessoes):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")
    chave = gateway.cliente_paga()["key"]

    respostas = em_paralelo(*[lambda: webhook(chave, "aprovado")] * 5)
    loja.rodar_worker()

    assert {r.status_code for r in respostas} == {204}
    assert situacao(loja) == ("Pago", "aprovado")
    with sessoes() as db:
        assert db.query(Notification).filter_by(channel="email").count() == 1


def test_webhooks_fora_de_ordem(loja, comprar, gateway, webhook):
    """O aviso antigo chega por último e não desfaz o pagamento."""
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")
    chave = gateway.cliente_paga()["key"]

    for status in ("aprovado", "pendente", "cancelado", "recusado"):
        assert webhook(chave, status).status_code == 204

    assert situacao(loja) == ("Pago", "aprovado")
    assert loja.estoque(produto) == 0


@pytest.mark.parametrize("cabecalho", [{}, {"X-Signature": "falsa"}, None])
def test_webhook_sem_assinatura_valida_e_recusado(loja, comprar, gateway, cliente, cabecalho):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")
    corpo = evento(gateway.cobranca()["key"], "aprovado")
    if cabecalho is None:
        cabecalho = assinar(corpo, segredo="outro-segredo")

    resposta = cliente.post("/webhooks/payments", content=corpo, headers=cabecalho)

    assert resposta.status_code == 401
    assert situacao(loja) == ("Pendente", "pendente")


def test_webhook_de_cobranca_desconhecida(cliente, webhook):
    assert webhook("nao-existe", "aprovado").status_code == 404


def test_webhook_malformado(cliente):
    corpo = b'{"key": "x", "status": "inventado"}'

    resposta = cliente.post("/webhooks/payments", content=corpo, headers=assinar(corpo))

    assert resposta.status_code == 422


def test_webhook_perdido_e_descoberto_antes_de_expirar(loja, comprar, gateway):
    """O cliente pagou em dia: não pode perder a compra porque um aviso sumiu."""
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")
    gateway.cliente_paga()

    loja.avancar_tempo(minutes=29, seconds=30)
    loja.rodar_worker()

    assert situacao(loja) == ("Pago", "aprovado")


# Estorno


@pytest.mark.parametrize("com_webhook", [True, False])
def test_aprovado_depois_de_expirar_e_estornado(loja, comprar, gateway, webhook, com_webhook):
    """O cliente paga entre a expiração e o encerramento da cobrança no gateway."""
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")
    loja.avancar_tempo(**ALEM_DA_RESERVA)
    assert expire_next_reservation()
    chave = gateway.cliente_paga()["key"]

    if com_webhook:
        webhook(chave, "aprovado")
        assert situacao(loja) == ("Cancelado", "estorno_pendente")
    loja.rodar_worker()

    assert situacao(loja) == ("Cancelado", "estornado")
    assert (gateway.cobranca()["captures"], gateway.cobranca()["refunds"]) == (1, 1)
    assert loja.estoque(produto) == 1


def test_estorno_insiste_ate_o_gateway_responder(loja, comprar, gateway, mudar_status):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1))
    mudar_status(1, "Cancelado")
    gateway.programar("erro", "perder_resposta")  # a segunda estorna, mas não responde

    for _ in range(3):
        loja.rodar_worker()
        loja.avancar_tempo(minutes=1)

    assert situacao(loja) == ("Cancelado", "estornado")
    assert gateway.cobranca()["refunds"] == 1


def test_administrador_nao_confirma_pagamento(loja, comprar, mudar_status):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1), pagamento="pix")

    assert mudar_status(1, "Pago").status_code == 409
    assert situacao(loja) == ("Pendente", "pendente")


# Avisos


def test_falha_no_aviso_nao_afeta_a_venda(loja, comprar, cliente, monkeypatch, sessoes):
    """N7: a venda concluída respondia 500 se o aviso falhasse."""
    produto = loja.criar_produto(estoque=1)

    def falhar(*_):
        raise RuntimeError("servidor de e-mail fora do ar")

    with monkeypatch.context() as queda:
        queda.setattr(worker, "deliver_status_change", falhar)
        assert comprar((produto, 1)).json()["status"] == "Pago"
        loja.rodar_worker()
    with sessoes() as db:
        assert db.query(Notification).count() == 0

    loja.avancar_tempo(minutes=1)
    loja.rodar_worker()
    with sessoes() as db:
        assert db.query(Notification).filter_by(channel="email").count() == 1
