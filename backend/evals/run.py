"""Mede um leitor de mensagens contra as respostas rotuladas.

    python -m evals.run                    # regras, sem custo
    SUPPLIER_READER=claude python -m evals.run --repeticoes 3 --relatorio ../docs/leitura/x.md

Usa o leitor e as verificações da aplicação, e não uma cópia, para medir o que vai ao ar.
"""

import argparse
import json
import math
import statistics
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app import models  # noqa: F401
from app.supplier_messages.reader import Reader, ReadResult, get_reader
from app.supplier_messages.schemas import Kind, Reading, Rest
from app.supplier_messages.service import find_problems

DADOS = Path(__file__).with_name("mensagens.json")
PESSOA, SEM_MUDANCA = "pessoa", "sem_mudanca"


def desfecho(leitura: Reading | None, texto: str, linhas: list, hoje: date) -> str | dict:
    """O que a aplicação faria com a leitura, no formato dos rótulos."""
    if leitura is None or find_problems(leitura, texto, linhas, hoje):
        return PESSOA
    if leitura.kind == Kind.NO_CHANGE:
        return SEM_MUDANCA
    mudancas = {}
    for mudanca in leitura.changes:
        entregas = Counter()
        for entrega in mudanca.deliveries:
            entregas[entrega.expected_on.isoformat()] += entrega.quantity
        mudancas[str(mudanca.product_id)] = {
            "entregas": dict(entregas),
            "cancela": mudanca.rest == Rest.CANCELLED,
        }
    atual = {str(linha["product_id"]): Counter() for linha in linhas}
    for linha in linhas:
        atual[str(linha["product_id"])][linha["expected_on"]] += linha["quantity"]
    # Repetir o combinado de um produto que não mudou não altera nada.
    return {
        produto: m
        for produto, m in mudancas.items()
        if m["cancela"] or m["entregas"] != dict(atual[produto])
    } or SEM_MUDANCA


def classificar(esperado: str | dict, obtido: str | dict) -> str:
    if obtido == esperado:
        return "certa"
    if obtido == PESSOA:
        return "cautelosa"  # custa tempo de alguém, e nada mais
    if obtido == SEM_MUDANCA:
        return "ignorada"  # ninguém fica sabendo do atraso
    return "errada"  # chega à tela de aprovação parecendo correta


def intervalo(p: float, total: int) -> str:
    """Intervalo de Wilson de 95%. Repetir a mesma mensagem não aumenta o total."""
    z = 1.96
    centro = (p + z * z / (2 * total)) / (1 + z * z / total)
    margem = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total**2)) / (1 + z * z / total)
    return f"{centro - margem:.0%} a {centro + margem:.0%}"


@dataclass
class Tentativa:
    caso: dict
    resultado: ReadResult
    obtido: str | dict
    segundos: float

    @property
    def nota(self) -> str:
        return classificar(self.caso["esperado"], self.obtido)


def medir(leitor: Reader, repeticoes: int) -> list[Tentativa]:
    dados = json.loads(DADOS.read_text(encoding="utf-8"))
    hoje = date.fromisoformat(dados["hoje"])

    def tentar(caso: dict) -> Tentativa:
        linhas = dados["pedidos"][caso["pedido"]]
        inicio = time.perf_counter()
        resultado = leitor.read(caso["texto"], linhas, hoje)
        segundos = time.perf_counter() - inicio
        return Tentativa(
            caso, resultado, desfecho(resultado.reading, caso["texto"], linhas, hoje), segundos
        )

    with ThreadPoolExecutor(8) as executor:
        return list(executor.map(tentar, dados["mensagens"] * repeticoes))


def relatorio(leitor: Reader, tentativas: list[Tentativa]) -> str:
    # Provedor fora do ar não é erro de leitura: conta à parte, para não sujar a taxa.
    falhas = [t for t in tentativas if t.resultado.problem.startswith("Leitura indisponivel")]
    validas = [t for t in tentativas if t not in falhas]
    if not validas:
        raise SystemExit(f"Nenhuma leitura concluída: {falhas[0].resultado.problem}")
    total = Counter(t.nota for t in validas)
    custo = sum(t.resultado.cost_usd for t in validas)
    entrada = sum(t.resultado.input_tokens for t in validas)
    saida = sum(t.resultado.output_tokens for t in validas)
    certas = total["certa"] / len(validas)
    mensagens = len({t.caso["texto"] for t in validas})
    texto = [
        f"# Leitura de mensagens: `{leitor.name}`",
        "",
        f"{len(validas)} leituras concluídas, {len(falhas)} sem resposta do provedor.",
        "",
        f"- **Certas:** {certas:.0%} (IC 95%: {intervalo(certas, mensagens)})",
        f"- **Cautelosas** (mandou para uma pessoa sem precisar): {total['cautelosa']}",
        f"- **Erradas** (proposta errada para aprovar): {total['errada']}",
        f"- **Ignoradas** (disse que nada mudou): {total['ignorada']}",
        f"- **Custo:** US$ {1000 * custo / len(validas):.2f} por mil mensagens "
        f"({entrada / len(validas):.0f} tokens de entrada e {saida / len(validas):.0f} de "
        "saída, em média)",
        f"- **Tempo:** mediana de {statistics.median(t.segundos for t in validas):.1f} s",
        "",
        "| Tipo | Certas | Cautelosas | Erradas | Ignoradas |",
        "|---|---|---|---|---|",
    ]
    for tipo in dict.fromkeys(t.caso["tipo"] for t in validas):
        notas = Counter(t.nota for t in validas if t.caso["tipo"] == tipo)
        texto.append(
            f"| {tipo} | {notas['certa']} de {notas.total()} | {notas['cautelosa']} "
            f"| {notas['errada']} | {notas['ignorada']} |"
        )
    perigosas = [t for t in validas if t.nota in ("errada", "ignorada")]
    if perigosas:
        texto += ["", "## Erros perigosos", ""]
        for t in perigosas:
            texto += [
                f"- “{t.caso['texto']}”",
                f"  - esperado: `{json.dumps(t.caso['esperado'], ensure_ascii=False)}`",
                f"  - obtido: `{json.dumps(t.obtido, ensure_ascii=False)}`",
            ]
    return "\n".join(texto) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repeticoes", type=int, default=1)
    parser.add_argument("--relatorio", type=Path)
    args = parser.parse_args()
    leitor = get_reader()
    texto = relatorio(leitor, medir(leitor, args.repeticoes))
    print(texto)
    if args.relatorio:
        args.relatorio.parent.mkdir(parents=True, exist_ok=True)
        args.relatorio.write_text(texto, encoding="utf-8")


if __name__ == "__main__":
    main()
