# tool_arquivos_recentes

Diz O QUE O DISCO RECEBEU nos últimos minutos: onde um programa gravou os ficheiros
dele, o que um build, uma instalação ou um export acabaram de escrever, e o que mudou
numa pasta desde uma certa hora.

Varre as raízes pedidas (a pasta do projeto por omissão) e devolve os ficheiros
escritos dentro da janela de tempo, do mais novo para o mais antigo e agrupados pela
pasta que os recebeu, com a hora e o tamanho.

Quando usar: quando a pergunta for "onde isto foi parar?" em vez de andar a adivinhar
pastas.

## Parâmetros

- `raizes`: raízes a varrer (uma ou mais, separadas por `;` ou linha). Vazio = pasta do
  projeto.
- `minutos`: janela de tempo (padrão ~10).
- `filtro`: termo ou máscara para restringir pelo nome.
- `limite`: máximo de ficheiros devolvidos.
