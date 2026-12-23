# tool_modo_persistente

Abre, conclui, pausa e consulta a **missao persistente** deste workspace. Com a missao ativa, o loop nao deixa a rodada fechar: quando o modelo tenta terminar sem cumprir o criterio, recebe uma **mensagem de continuacao no mesmo turno** (com objetivo, criterio de fim, plano e o ultimo trecho escrito). O estado vive em `data/persistente.json`, separado por workspace, e sobrevive a reinicios do backend (ao arrancar, a rodada de cada missao ativa e reaberta).

## Quando usar

So quando o interruptor **Modo Persistente** do menu `+` do chat estiver ligado NESTE workspace (o interruptor e individual por projeto). A ferramenta so aparece nesse caso; fora dele recusa dizendo que o modo esta desligado.

## Acoes

- **iniciar** (`objetivo`, `criterio_fim`, `plano`): comeca a missao neste workspace. `objetivo` e o que tem de ser entregue; `criterio_fim` e o que tem de ser VERDADE e como se prova (em uma frase); `plano` e o nome/caminho do `.md` criado antes com `tool_iniciar_plano` (se o plano nao existir, recusa). Use no inicio da missao, antes de comecar o trabalho.
- **concluir** (`prova`): encerra a missao como cumprida. `prova` e obrigatoria: o que foi entregue e como se verifica. Sem isso o sistema continua mandando voltas.
- **pausar** (`motivo`): a rodada pode fechar agora; a missao fica pausada (nao retoma sozinha). O botao **Parar** do chat tambem pausa a missao.
- **retomar**: reabre uma missao pausada na proxima mensagem.
- **estado**: resume a missao (situacao, volta, inicio, saldo, objetivo, criterio, plano, voltas sem progresso).

## Parametros

| parametro | uso |
|---|---|
| `acao` | iniciar \| concluir \| pausar \| retomar \| estado |
| `objetivo` | no `iniciar`: a entrega, concreta |
| `criterio_fim` | no `iniciar`: criterio verificavel de fim |
| `plano` | no `iniciar`: nome/caminho do plano .md |
| `prova` | no `concluir`: o que foi entregue e como se verifica |
| `motivo` | no `pausar`: o motivo |

## Como o sistema decide

- Antes de cada volta: le o saldo da API (cache de 120 s, nunca prende o turno). Abaixo de **30 centavos** (aviso) aparece no relogio e no status; abaixo do **piso (5 centavos)** recebe UMA ultima mensagem de consolidacao e depois a missao e pausada com motivo `saldo da API no piso`.
- Guarda de estagnacao: conta as voltas seguidas em que NENHUMA ferramenta de progresso foi usada (editar arquivo, build, plano, git, gerar/baixar, etc). Em **3** voltas seguidas, a mensagem de continuacao traz alerta de estagnacao; em **8**, a missao e pausada (`estagnado`).
- Erros transitorios da API (429, 5xx, timeout) tem retry dentro do turno (ate 6 tentativas com espera crescente) em vez de matar a missao.
- Os intervalos `aviso_saldo` e `piso_saldo` podem ser mudados no `data/persistente.json` (campos da missao) - padroes 0.30 e 0.05 USD.

## Exemplo

```
tool_modo_persistente(acao='iniciar', objetivo='Criar a cena X fiel a imagem Y',
                      criterio_fim='A cena existe em Content/X e o print prova a semelhanca',
                      plano='cena_x.md')
...
tool_modo_persistente(acao='concluir', prova='Cena em Content/X; print em gerados/x/imagens/final.png; teste passou')
```
