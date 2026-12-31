# Redesenho do frontend

## Conceito

**A pilha.** A compra é um setup que se monta peça sobre peça. A mesma pilha aparece na hero, no carrinho, na confirmação e em cada pedido, sempre com os itens de verdade daquele carrinho ou pedido.

| Peso | Cor | Uso |
| --- | --- | --- |
| 60 | Verde `#10251E` | Cenas, navegação, resumo: onde o produto se apresenta |
| 30 | Bege `#EBE1CF` | Catálogo, formulário, pedidos: onde se lê e se decide |
| 10 | Laranja `#FF9F4A` | Comprar. Fora dos botões de compra, só contador, aba atual e foco |

Tipografia: Manrope variável, servida pelo próprio projeto. Contraste calculado: texto principal 12,4:1, secundário 5,8:1 sobre bege e 7,8:1 sobre verde, texto do botão laranja 7,9:1.

## Referências

| Fonte | Observado | O que virou aqui | Não copiado |
| --- | --- | --- | --- |
| [iyO](https://iyo.ai/), incluindo `/iyo-yo` e `/iyo-one` | Navegação em pílula, objeto enorme cortado pela tela, troca de fundo escuro para claro, rolagem que move o objeto | Pílula de navegação, cena do headset, alternância verde e bege | Textos, imagens, produtos, estrutura das páginas |
| [AirPods Max](https://www.apple.com/airpods-max/) | Texto ancorado embaixo, compra sempre à mão, recortes extremos, comparação | Legendas da cena do headset, total fixo no celular, modo Comparar | Idem |
| [21st.dev](https://21st.dev/community/components) | Hero, navegação, seletor de quantidade, botão de adicionar | Só consulta de comportamento | Nenhum código |
| Skills [Emil Kowalski](https://github.com/emilkowalski/skills) e [Reanimate](https://github.com/NiazMorshed2007/reanimate) | Curvas, durações, resposta ao toque, captura de movimento | Regras de motion abaixo | — |

Não abriram: Awwwards (conexão derrubada), Inspora (bloqueio anti-robô, resposta 429) e The Component Gallery (fora da rede liberada).

## Motion

| Onde | Gatilho | O que faz |
| --- | --- | --- |
| Hero | Rolagem | A pilha se separa e cada peça ganha nome, preço e botão. Reversível |
| Teclado | Rolagem | A imagem abre até as bordas da tela |
| Headset | Rolagem | A câmera percorre três detalhes citados na descrição e termina no preço |
| Carrinho | Quantidade e remoção | A peça entra ou sai da pilha; a régua de frete acompanha o subtotal |
| Botões | Toque | Resposta em 140 ms; "Adicionar" vira "Adicionado" no mesmo lugar |

A rolagem é sempre a nativa. Capturas com os mesmos parâmetros no Reanimate mostraram a página da iyO ainda deslizando cerca de 0,6 s depois do gesto; aqui a página para junto com ele. Foi uma escolha: quem está comprando precisa parar onde quer. Com `prefers-reduced-motion`, a hero e a cena do headset viram composições estáticas com o mesmo conteúdo.

## Imagens

Todas são ilustrações 3D originais, com fontes em `design/render`. O rodapé do site diz isso. As fotos de banco de imagens do seed não são exibidas; uma `image_url` de qualquer outro domínio tem prioridade sobre a ilustração.

O que melhoraria a loja: fotos reais dos cinco produtos (três ângulos, fundo neutro), ficha técnica completa para a comparação e modelo e marca de cada item.

## Comportamento preservado e corrigido

O redesenho não mudou endpoints, payloads, regras de frete e desconto, formas de pagamento nem avisos. A API mudou depois, e a loja a acompanhou: a aba Pedidos virou "Meus pedidos", sem mudança de status nem avisos. Veja [`api-changes.md`](api-changes.md). No frontend mudou:

- Cartão recusado não aparece mais como pedido criado com sucesso.
- Erro de validação da API (422) vira texto legível.
- Se a lista falha ao recarregar depois da compra, o pedido criado continua sendo mostrado como criado.
- API fora do ar é diferente de catálogo vazio.
- Clique duplo não gera dois pedidos.
- Datas da API são lidas como UTC.

## Estoque de pedidos cancelados

Um pedido recusado ou cancelado devolve os itens ao estoque uma única vez. Na primeira versão desta correção, um pedido cancelado podia ser reativado. Hoje a API responde 409: a cobrança já foi encerrada ou estornada, e o pedido voltaria sem pagamento.
