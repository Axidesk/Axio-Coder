# tool_pedir_ao_utilizador

Pede uma coisa ao utilizador e **para o trabalho até ele responder**. É o canal para
tudo o que só ele pode dar: um print, uma confirmação do que está no ecrã, uma decisão
entre dois caminhos, um valor que não está em ficheiro nenhum.

## O que acontece

1. Nasce uma pill por cima do campo do chat (a mais nova em cima), com um ponto de cor
   por tipo, o texto do pedido, um contador a descer e o botão OK.
2. **A ferramenta fica bloqueada** a ler o estado até:
   - ele carregar no OK → devolve o que ele escreveu no campo;
   - o tempo da pill esgotar → devolve que não houve resposta;
   - a rodada ser interrompida → devolve cancelado.
3. Enquanto espera, o contador desce no ecrã dele.

## Parâmetros

| parâmetro | o que faz |
|---|---|
| `texto` | o pedido, curto e concreto. Diz o que queres e para quê. |
| `segundos` | quanto tempo esperar (padrão 120, teto 900). Dá tempo para ele ler. |
| `tipo` | `acao` (verde), `imagem` (azul), `confirmacao` (âmbar). Só muda a cor. |
| `esperar` | `false` mostra a pill e segue sem bloquear — só para avisos que não precisam de resposta. |

## Regras que evitam desperdício

- **Nunca repitas a espera** quando ela expira. Se ele não respondeu em 120s, seguiu
  com a vida: segue o trabalho e diz no fim o que ficou à espera. Esperar outra vez o
  mesmo que já não veio é queimar a rodada a olhar para o ecrã.
- **Um pedido por vez.** Vários pedidos abertos ao mesmo tempo só produzem fila e
  confusão sobre qual ele está a responder.
- **O OK leva o que está no campo.** O texto escrito no `#input-text` e as imagens
  anexadas vão como instrução ao vivo E como resposta do pedido. Escrever a resposta
  é a mesma coisa que escrever uma instrução.
- **Pede o que só ele vê.** Se consegues medir por ferramenta (geometria, cor,
  ficheiro, log), mede — não peças. A pill é para o que está do lado dele do ecrã.

## Quando NÃO usar

- Para confirmar algo que já sabes (é ruído).
- Para pedir autorização de uma ação que a regra de autonomia já cobre.
- Para trabalho que demora (compilar, instalar): isso vai para o card do terminal,
  não para uma pill.
