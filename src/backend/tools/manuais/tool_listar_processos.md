# tool_listar_processos

Lista os processos em segundo plano iniciados pelo Axio (pid, comando, estado). Use
para saber o que está a correr antes de parar ou reiniciar algo.

- `saida>0`: mostra também as últimas linhas que cada processo escreveu — o caminho
  para ler a resposta de um processo que continua a correr (um depurador, um servidor)
  sem o parar.
- `pid=`: mostra só esse processo, em vez de despejar a lista toda.
- `esperar=`: aguarda que ele termine antes de responder — é assim que se acompanha um
  build ou uma instalação longa numa chamada só, em vez de sondar a lista repetidas
  vezes. Teto prático ~120 s por chamada (a chamada bloqueia o turno).

## Parâmetros

- `pid`: filtra por um processo.
- `saida`: quantas linhas de saída mostrar.
- `esperar`: segundos a aguardar o término.
