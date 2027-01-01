# Decisões por fase

Para cada fase: o que foi escolhido, o que foi descartado e por quê, e como cada garantia foi testada. As falhas citadas (1 a 6, N1 a N12) estão em [`diagnostico.md`](diagnostico.md).

## Fase 1: base

| Decisão | Alternativa descartada |
|---------|------------------------|
| Só PostgreSQL | Manter SQLite como opção: seriam dois comportamentos de concorrência, e só um testado |
| `Numeric(12, 2)` e `Decimal`; só o desconto é arredondado, o total é soma exata | Centavos inteiros: corretos, mas exigem conversão em toda borda |
| Dinheiro como número no JSON | Texto: quebraria o front-end atual, e nenhuma conta depende do valor lido do JSON |
| Migrações num serviço que roda uma vez | Migrar ao subir a API: duas instâncias migrariam juntas |
| CI com um job obrigatório e outro só com as falhas abertas | `skip` ou `xfail`: esconderiam o que ainda está quebrado |

## Fase 2: estoque e pedido

### Baixa atômica

```sql
UPDATE products SET stock = stock - 2
WHERE id = 7 AND stock - 2 >= 0
RETURNING id, name, price;
```

A condição e a conta ficam no banco. Quem chega em segundo espera a trava da linha, e o PostgreSQL reavalia o `WHERE` com o saldo já atualizado. Nenhuma linha devolvida significa estoque insuficiente. O preço vem do mesmo comando, então é o vigente no instante da baixa.

- **`SELECT ... FOR UPDATE` e conta em Python:** também correto, mas depende de ninguém esquecer o `FOR UPDATE` em um novo caminho.
- **Isolamento `SERIALIZABLE`:** transfere o problema para repetir transações abortadas em todo lugar.
- **`CHECK (stock >= 0)` sozinho:** não detecta a falha 1, em que o saldo termina em 0. Existe como última defesa.

### Deadlock

Um deadlock exige que duas transações peguem as mesmas travas em ordens opostas: uma segura A e quer B, a outra segura B e quer A. Se todas seguem a mesma ordem, a segunda espera a primeira e o ciclo não se forma. A regra vale para o sistema todo:

1. o pedido;
2. os produtos, em ordem crescente de id.

### Livro de movimentações

`record_movement` é o único caminho para mudar `products.stock` e grava saldo e movimento na mesma transação. A soma das quantidades por produto tem de ser igual ao saldo; a suíte confere isso ao fim de todo teste.

A restrição única `(order_id, product_id, kind)` garante no banco que um pedido devolva cada produto no máximo uma vez, mesmo que o código erre.

- **Só o livro, sem coluna de saldo:** cada compra somaria todo o histórico e ainda precisaria de trava.
- **Trigger no banco:** protegeria até de um `UPDATE` manual, mas esconde regra de negócio fora do código.

### Estados do pedido

```text
Pendente ──> Pago ──> Enviado ──> Entregue
    │          │
    └──────────┴──> Cancelado
```

O pedido é travado antes de o estado ser avaliado. Em "enviar" e "cancelar" simultâneos, o segundo lê o estado já alterado e recebe 409. Cancelar um pedido pago marca `estorno_pendente`; a execução do estorno é da Fase 3.

### Acesso administrativo

Token único em `ADMIN_TOKEN`, no cabeçalho `Authorization: Bearer`. **JWT foi descartado por enquanto:** não há cadastro de usuários, e um JWT com um só papel fixo seria mais código para a mesma garantia. Limitação: o token não identifica quem fez a mudança.

### Preço

O pedido já congelava o preço de cada item. Faltava o caso em que o preço muda entre o carrinho e a compra: com `expected_total`, a API responde 409 em vez de cobrar outro valor. O campo é opcional para não quebrar o front-end atual, então **quem não o envia continua exposto**.

### Os testes detectam a remoção de cada proteção?

Cada proteção foi removida de propósito numa cópia do código. Os 8 casos foram detectados: ordem das travas, condição de saldo, trava do pedido, agrupamento de itens, devolução, registro no livro, verificação do token e `expected_total`.

## Fase 3: reserva e pagamento

O problema central: banco e gateway são dois sistemas e não existe transação que cubra os dois. O processo pode cair entre cobrar e gravar, e um timeout não diz se a cobrança aconteceu.

### Como uma compra acontece

1. **Uma transação** grava pedido, baixa de estoque, prazo da reserva, chave da cobrança e a tarefa "cobrar" na outbox.
2. **Sem transação aberta**, a API chama o gateway com essa chave.
3. **Outra transação** grava o resultado e conclui a tarefa.

Se algo falhar depois do passo 1, a tarefa continua na outbox e o worker a executa com a mesma chave, que o gateway não cobra de novo.

| Decisão | Alternativa descartada |
|---------|------------------------|
| Outbox em uma tabela do PostgreSQL, consumida com `FOR UPDATE SKIP LOCKED` | Celery ou Redis: gravar no banco e na fila seria o mesmo problema de dois sistemas |
| Cobrar fora da transação | Dentro dela, um gateway lento seguraria a trava do produto e pararia as outras vendas |
| A API tenta cobrar na hora; o worker é a garantia | Só o worker: o cliente não saberia se o cartão passou |
| Tarefa pega por prazo (30 s) em vez de travada até o fim | Manter a transação aberta durante a chamada ao gateway |
| Tarefa com erro é repetida para sempre, com espera de até 5 min | Desistir após N tentativas: poderia abandonar um estorno |

"Ao menos uma vez" é o que a outbox garante. O efeito único vem da repetição ser inofensiva: chave de cobrança no gateway e estados que só avançam no pedido.

### Reserva

O estoque é baixado na compra e devolvido se o pagamento não vier: 15 min para cartão, 30 min para Pix, 3 dias para boleto. O worker cancela o pedido vencido **sem consultar o gateway**; caso contrário, um gateway fora do ar prenderia o estoque.

Pouco antes do prazo há uma consulta ao gateway. Sem ela, quem pagou em dia perderia a compra se o webhook sumisse.

### Webhook

Assinado com HMAC. `apply_payment` recebe notícias do webhook, da consulta e da resposta da cobrança, em qualquer ordem, e só aceita transições que avançam: um "pendente" atrasado não desfaz um "aprovado". Por isso não é preciso guardar os eventos já vistos.

### Aprovado depois de expirar

O pagamento é sempre estornado. **Tentar reservar de novo foi descartado:** o estoque pode ter sido vendido, e "às vezes entrega, às vezes estorna" é mais difícil de explicar ao cliente.

### O que o gateway precisa garantir

O simulador (`backend/gateway_sim`) assume três coisas. Um gateway real precisa ser conferido antes da troca:

1. a mesma chave nunca gera duas cobranças;
2. cancelar uma chave desconhecida impede que ela seja cobrada depois (sem isso, uma cobrança ainda em trânsito poderia ser aprovada após o cancelamento; seria estornada quando o webhook chegasse, mas não se ele se perdesse);
3. estornar duas vezes devolve o dinheiro uma vez.

### Limitações

- O cliente não tem uma rota própria para acompanhar o pedido, porque não há login. Repetir a compra com a mesma `Idempotency-Key` devolve o estado atual.
- Sem `Idempotency-Key`, dois cliques ainda criam dois pedidos. O cabeçalho é opcional para não quebrar o front-end atual.
- Boleto prende estoque por até 3 dias sem garantia de venda.
- Estornos e contestações iniciados fora do sistema são ignorados.

### Os testes detectam a remoção de cada proteção?

13 de 13 casos detectados, entre eles: chave nova a cada tentativa, cobrança fora da outbox, consulta após timeout, assinatura do webhook, retrocesso de estado, estorno de aprovação tardia e trava na expiração.

## Fase 4: caos e carga

`python -m chaos.run --semente 42` sobe um ambiente próprio, solta os compradores, mata API, worker e banco com `SIGKILL` no meio das compras e, quando tudo assenta, compara o banco com o gateway pedido a pedido. Sai com código 1 se algo não bater.

| Decisão | Alternativa descartada |
|---------|------------------------|
| `SIGKILL` nos contêineres | `docker stop`: dá tempo de terminar a requisição e esconde justamente o caso difícil |
| Gateway falhando também enquanto o sistema se recupera | Religar tudo saudável: a recuperação seria testada sem falhas |
| Verificação lê banco e gateway diretamente | Perguntar à API: ela poderia repetir o próprio erro |
| Script próprio | Locust ou k6: medem vazão, mas não sabem conferir se cada pagamento terminou em pedido ou estorno |

### O que a semente reproduz

As decisões: quem compra o quê, como paga, quem desiste e quando cada serviço cai. **Não reproduz a ordem exata em que as requisições se cruzam**, que depende do sistema operacional. Uma violação pode não se repetir na primeira tentativa com a mesma semente.

### Defeitos encontrados

**Banco fora do ar virava 500.** Agora é 503 com `Retry-After`, e o pool testa a conexão antes de usá-la (`tests/test_banco_indisponivel.py`).

**A API travava sob carga, com o banco ocioso.** Só apareceu com 5.000 compradores; com 1.000 tudo passava. Uma rota de leitura termina com a conexão ainda aberta e espera uma thread para montar a resposta. Se as 40 threads estão esperando conexão, ninguém avança. Bastavam 200 leituras simultâneas do catálogo para travar por mais de 110 s; com a correção, levam 1 s (`tests/test_sobrecarga.py`).

| Decisão | Alternativa descartada |
|---------|------------------------|
| Limitar as requisições em andamento a 40, o tamanho do pool; quem espera mais de 5 s recebe 503 | Só aumentar o pool: testado, continua travando, porque nada limita quantas requisições seguram conexão |

O custo: uma compra ocupa a vaga também enquanto espera o gateway. Com o gateway lento, a API atende menos e recusa o excesso, em vez de travar.

### Resultados

| Cenário | Antes da correção | Depois |
|---------|-------------------|--------|
| 1.000 compradores, 100 unidades, 6 quedas | Invariantes mantidos | Invariantes mantidos |
| 5.000 compradores, 500 unidades, 8 quedas | API travada; interrompido sem terminar | Invariantes mantidos, p50 1,2 s e p99 3,8 s |

Relatórios em [`docs/caos`](caos). Carga, API e banco dividem as mesmas 4 CPUs: a latência serve para comparar execuções, não para prever produção.

### O simulador sabe reprovar?

Rodado com o código sabotado de propósito, sempre com a semente 42:

| Sabotagem | Resultado |
|-----------|-----------|
| Baixa de estoque por leitura e escrita separadas | Acusou: vendas acima do estoque e saldo diferente do livro, nos 5 produtos |
| Timeout do gateway tratado como falha, cobrando de novo com outra chave | Acusou: 16 cobranças sem pedido |

O próprio simulador tinha um defeito: com milhares de requisições na fila do cliente HTTP, ele gastava a CPU e a carga não chegava à API. Hoje limita a 300 simultâneas.

## Fase 5: problemas do mundo físico

As regras estão em [`regras.md`](regras.md). Aqui ficam só as escolhas de projeto.

| Decisão | Alternativa descartada |
|---------|------------------------|
| Cancelar na separação deixa o saldo como está até alguém confirmar a volta | Devolver na hora: o sistema venderia um produto que está numa caixa fechada |
| Contagem grava a diferença | Gravar o valor contado: apagaria as vendas feitas durante a contagem |
| Falta cancela pedidos por uma ordem fixa | Deixar o saldo negativo e avisar: quebra o invariante e só adia a má notícia para o cliente |
| Entrega dividida vira duas linhas da compra | Um campo de observação: não daria para saber o que está atrasado nem quanto esperar |
| Tabela `refunds`, uma linha e uma chave por estorno | Só o status no pedido: não representa devolução parcial nem distingue repetição de novo estorno |
| Cada devolução paga a diferença entre dois totais acumulados | Arredondar cada uma: sete devoluções poderiam somar centavos a mais que o pago |
| Avaria entra e sai do livro | Não registrar a entrada: o prejuízo ficaria invisível |

O gateway simulado passou a aceitar estorno parcial com chave. **Um gateway real precisa das duas coisas**; confira antes da troca.

### Defeito que os testes não viram

A primeira versão desta fase passou em 138 testes e no CI com o **worker parado**: ele não carregava as tabelas novas e falhava em toda tarefa. Os testes importam o sistema inteiro num processo só, o que escondia o problema. O simulador da Fase 4, com processos separados, acusou 51 pendências. Agora `tests/test_processos.py` carrega cada processo isoladamente.

### Limitações

- Falta cancela o pedido inteiro, mesmo que só um item tenha sumido. Atender em parte exigiria combinar com o cliente.
- Devolução parcial não gera aviso ao cliente; só a total.
- Separação é opcional: `Pago` ainda pode ir direto para `Enviado`, para não quebrar o cliente atual. Sem ela, a regra S1 não protege.

### Os testes detectam a remoção de cada proteção?

20 de 20 casos. Na primeira rodada foram 18: o teste do limite de devolução passava porque o pedido já estava `Devolvido`, e não por causa do limite. Os dois testes foram reforçados.

## Fase 6: previsão e reposição

Método, resultados e limites em [`previsao.md`](previsao.md).

| Decisão | Alternativa descartada |
|---------|------------------------|
| Manter o ponto de reposição como padrão da API | Trocar pela proposta: ela só ganha com orçamento apertado, e em dados sintéticos |
| Comparar faltas para o **mesmo dinheiro parado** | Comparar só o atendimento: quem compra mais sempre pareceria melhor |
| Cada política só vê as próprias vendas | Mostrar a demanda real: nenhuma loja sabe quanto deixou de vender |
| Previsão simples, com o erro medido no passado | LightGBM: mais difícil de explicar, e sem dados reais não há como saber se compensa |
| Compra lote a lote pelo ganho por real | Programação inteira: outra dependência para quase o mesmo resultado, porque cada lote a mais vale menos que o anterior |
| A API sugere; uma pessoa cria a compra | Comprar sozinha: um erro de previsão viraria dívida com o fornecedor |

### Os testes detectam a remoção de cada proteção?

9 de 9 casos, entre eles a política enxergar 7 dias do futuro. O caso "hoje entra no histórico" escapou na primeira rodada e ganhou um teste.

## Fase 7: mensagens de fornecedor

Funcionamento, régua e limites em [`mensagens.md`](mensagens.md).

| Decisão | Alternativa descartada |
|---------|------------------------|
| Uma chamada com formato fixo | Agente com ferramentas: daria a um texto de fora o poder de agir no sistema |
| Nenhum campo de texto livre na resposta | Um campo de resumo: a injeção falaria com quem aprova usando a voz do sistema |
| Tudo exige aprovação até haver medição | Confiança declarada pelo modelo: é só mais um texto que ele escreve |
| Chamar o modelo na própria requisição, sem segurar conexão do banco | Outbox: leituras de vários segundos ocupariam as 4 threads que tratam cobranças e estornos |
| Estado inicial `Precisa de pessoa` | "Processando": se o processo caísse, a mensagem ficaria presa ali |
| Recusa do modelo vai para uma pessoa | Tentar outro modelo: mensagem recusada é justamente a que alguém deve ler |
| Modelo e preços por variável de ambiente | No código: mudam sem que o programa mude |
| Leitor por palavras-chave como régua e padrão | Só um mock: não diria se o modelo vale o que custa |

### Os testes detectam a remoção de cada proteção?

20 de 20 casos. Na primeira rodada foram 15. Em dois, outra verificação barrava a leitura e o teste não conferia o motivo. Nos outros três faltava teste: a aprovação simultânea passava sem forçar a disputa, e dois casos de dispensa não eram cobertos.

## Integração com a loja nova

A `main` recebeu a loja nova e uma correção de estoque enquanto as fases andavam em outras branches.

| Decisão | Alternativa descartada |
|---------|------------------------|
| Manter o back-end das fases e portar os sete testes de estoque da `main` | Manter `order_service.py`: as fases já devolvem o estoque, e seriam duas regras para a mesma coisa |
| Cancelado é definitivo | Reativar, como na `main`: a cobrança já foi encerrada ou estornada, e o pedido voltaria sem pagamento |
| Manter o visual do README e trocar o conteúdo | Manter os cinco padrões: o README descreveria classes que não existem mais |
| Relatar o que falta na loja | Abrir `/orders` sem token: qualquer visitante leria nome, e-mail e endereço dos clientes |

## Acompanhamento do pedido pelo cliente

| Decisão | Alternativa descartada |
|---------|------------------------|
| Código aleatório por pedido (122 bits) | Número do pedido e e-mail: o número é sequencial, e o e-mail é fácil de descobrir |
| Sem cadastro | Conta de cliente: obrigaria a criar senha para comprar |
| Código em um cabeçalho | No endereço: ficaria nos logs do servidor e no histórico do navegador |
| Resposta sem nome, e-mail e endereço | Pedido completo: um código vazado revelaria onde a pessoa mora |
| Código em texto no banco | Hash: repetir a compra não poderia devolvê-lo, e quem lê o banco já vê o pedido |
| `Cache-Control: no-store` | Sem o cabeçalho: o endereço é igual para todos, e um cache poderia entregar o pedido de outra pessoa |

**Limitações:** quem perde o código perde o acesso, porque o e-mail da loja é simulado. O código não expira nem pode ser trocado. Pedidos anteriores ganharam um código na migração, mas os clientes deles não o conhecem.

## Loja: "Meus pedidos"

| Decisão | Alternativa descartada |
|---------|------------------------|
| Guardar os códigos no navegador, e não os pedidos | Guardar o pedido inteiro: ficaria desatualizado e deixaria mais dados no aparelho |
| Mesma `Idempotency-Key` enquanto a resposta for incerta (rede ou 5xx) | Chave por clique: a nova tentativa criaria outro pedido |
| Avisar e deixar a pessoa repetir | Repetir sozinha: uma compra sairia sem a pessoa pedir de novo |
| Enviar o total que a pessoa viu | Confiar no preço do carrinho: ele pode ter mudado desde então |
| Conta do carrinho em centavos inteiros | Ponto flutuante: 5% de R$ 6.899,90 dá meio centavo, e a tela podia divergir da cobrança |
| Vitrine e pedidos carregam separados | Juntos: uma consulta lenta de pedidos escondia a vitrine inteira |
| Teste no navegador, contra a API real | API simulada: não teria acusado o 401 que quebrou a aba Pedidos |

Oito proteções foram retiradas, uma de cada vez. Sete fizeram um teste falhar; a oitava, o total esperado, nem compila sem o campo. Uma delas escapou na primeira rodada e revelou um defeito: se só parte dos pedidos carregasse, a página não avisava.

**Limitações:**

- Fechar a página entre enviar a compra e receber a resposta perde o código, embora o pedido possa existir.
- Mudar o carrinho depois de uma resposta incerta conta como outra compra. A tela avisa para repetir sem mudar.
- Quem usa o mesmo navegador vê os mesmos pedidos.

## Demonstração online

Passo a passo e limites em [`deploy.md`](deploy.md).

| Decisão | Alternativa descartada |
|---------|------------------------|
| Render para API e loja, Neon para o banco | Banco gratuito do Render: é apagado 30 dias depois de criado |
| API, worker e gateway num servidor só | Um servidor por parte: o Render não tem worker gratuito |
| Gateway escutando só dentro do servidor | Publicado: as rotas `/sim` deixariam qualquer um "pagar" um Pix |
| Repor o estoque quando acaba, como ajuste no livro | Apagar o banco de tempos em tempos: o visitante perderia o pedido |
| Aceitar a demora da primeira visita | Manter acordado com um robô: gastaria a cota do banco |
