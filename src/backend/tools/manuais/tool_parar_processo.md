# tool_parar_processo

Para (mata) um processo em segundo plano pelo pid, com a árvore inteira. Use para
encerrar servidores e processos longos antes de reiniciá-los. Obtenha os pids em
`/api/processos` (ou com `tool_listar_processos`).

A resposta PROVA o que aconteceu: diz quantos processos a árvore tinha, quais morreram
e se algum sobreviveu (com pid e nome) — são os que seguram a porta que você acha
livre.

- `arvore=true` (padrão): mata o processo e todos os filhos.
- `arvore=false`: mata SÓ o processo pedido e deixa os filhos de pé — é o caminho para
  libertar um executável que está preso (um painel que segura o próprio exe para
  recompilar) sem derrubar o que ele lançou.

## Parâmetros

- `pid` (obrigatório)
- `arvore`: `false` mata só o processo pedido.
