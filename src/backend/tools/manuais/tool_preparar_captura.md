# tool_preparar_captura

Prepara uma captura de ecrã para publicar (README, documentação, repositório): diz ONDE
está o conteúdo da imagem e grava a versão final, recortada e reduzida.

- Sem `destino` só mede — é esse o primeiro passo, porque o mapa de atividade mostra o
  que está aceso e o que é espaço vazio, em vez de se recortar às cegas.
- Com `destino` recorta por `caixa` e grava.
- Só ESCREVE dentro do projeto: a origem pode estar fora (ex.: a pasta institucional),
  o destino não.

## Parâmetros

- `origem` (obrigatório): o print de origem (pode estar fora do projeto).
- `destino`: onde gravar a versão final (dentro do projeto).
- `caixa`: `x0,y0,x1,y1` em píxeis (do mapa de atividade).
- `largura`: largura final da imagem.
- `qualidade`: qualidade JPEG (1–100).
