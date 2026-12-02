# tool_gerar_video

Pede o video a um gerador externo (fal.ai) e grava o ficheiro no disco.

## Antes de chamar

1. **O icone do video tem de estar ligado** e com a chave no campo dele, nas
   Configuracoes > APIs. Sem chave a ferramenta devolve erro e nao inventa nada.
2. **Video custa por segundo.** Cinco segundos e o normal para um fundo de site;
   trinta segundos raramente vale a pena e multiplica o preco por seis.
3. **Demora minutos.** A geracao corre numa fila: o modelo aceita o pedido,
   devolve um endereco de estado e o video fica pronto depois. O tempo de espera
   maximo e de 15 minutos; acima disso a ferramenta desiste com o estado da fila.

## Modelo

Vazio usa o das Configuracoes (`videos.modelo`); se tambem estiver vazio, cai no
`blackforestlabs/flux-3-max/text-to-video`. Qualquer id publicado em
fal.ai/models serve - o preco varia de US$ 0,015 a US$ 0,07 por segundo, segundo
a pagina de precos oficial do fal.

## O que fazer com o ficheiro

O video nao passa por julgamento automatico: rode `tool_info_video` para ler
resolucao, fps e duracao reais antes de o por no layout, e confira com os olhos
que o movimento e o contexto batem com o pedido.

## Armadilhas medidas

- O resultado do fal vem em `video.url`, e o ficheiro e descarregado por um
  segundo pedido - o endereco expira, por isso nao vale guardar o link, vale
  guardar o ficheiro.
- Um modelo de image-to-video recusa o pedido sem imagem: para texto puro use um
  endpoint `text-to-video`.
