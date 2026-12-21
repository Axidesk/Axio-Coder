# tool_verificar_ferramentas

Checkup do próprio registo de ferramentas (use logo depois de reiniciar o backend):
confirma que todos os módulos com `@register` estão a ser importados pelo loop, que a
assinatura de cada handler casa com o esquema declarado, que as declarações enviadas
ao modelo saem coerentes e prova o mecanismo de despacho com uma sonda pura.

Não escreve nada nem chama ferramentas reais.

O relatório traz também:
- `Peso do prompt`: chars totais (descrições + parâmetros) das 127 ferramentas.
- `Candidatas a manual`: ferramentas sem manual com descrição acima de 450 chars.
- `Ficheiros .py editados desde o arranque do processo`: 0 confirma que o código em
  vigor é o do disco.

## Parâmetros

- `detalhado`: lista por módulo e o peso.
- `ferramenta`: mostra o CONTRATO de uma só — descrição, cada parâmetro com tipo,
  obrigatoriedade e padrão, e o ficheiro:linha onde vive. Use em vez de procurar o
  módulo no projeto para lembrar-se de um parâmetro.
