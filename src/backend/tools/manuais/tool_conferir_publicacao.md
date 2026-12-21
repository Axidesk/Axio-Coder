# tool_conferir_publicacao

Lê o que está PUBLICADO no remoto e confere-o contra o disco, sem depender dos olhos
de ninguém:

- pede o ficheiro de texto no endereço de leitura do remoto;
- pede CADA imagem que ele referencia (com o status HTTP e as dimensões reais, que
  denunciam a imagem servida por um endereço em cache);
- lista os blocos que existem no disco e ainda não aparecem inteiros no publicado.

Use DEPOIS de publicar e antes de dizer que a página está pronta: foi o que provou que
uma imagem tida como "desatualizada" no GitHub era, afinal, cache da URL — o ficheiro
publicado era byte a byte o do disco.

## Parâmetros

- `ficheiro`: ficheiro publicado (ex.: `README.md`).
- `ramo`: ramo do remoto (padrão: o padrão do repositório).
- `caminho`: pasta/subpasta do repositório.
- `max_frases`: teto de frases comparadas.
