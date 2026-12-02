# tool_gerar_video

Pede o video a um gerador externo (fal.ai) e grava o ficheiro no disco.

## Antes de chamar

1. **O icone do video tem de estar ligado** e com a chave no campo dele, nas
   Configuracoes > APIs. Sem chave a ferramenta devolve erro e nao inventa nada.
   A chave e lida do `settings.json` (`videos.api_key`) e, se ali estiver vazia,
   do cartao `fal_ai` do cofre (campo `chave`) - os dois caminhos valem.
2. **A conta precisa de SALDO.** A fal responde
   `403 User is locked. Reason: Exhausted balance` quando a chave e valida mas
   nao ha creditos - medido a 2026-12-02 com uma conta nova (US$ 0,00). Nao e
   erro de chave nem de modelo: e recarga em fal.ai/dashboard/billing.
2. **Video custa por segundo.** Cinco segundos e o normal para um fundo de site;
   trinta segundos raramente vale a pena e multiplica o preco por seis.
3. **Demora minutos.** A geracao corre numa fila: o modelo aceita o pedido,
   devolve um endereco de estado e o video fica pronto depois. O tempo de espera
   maximo e de 15 minutos; acima disso a ferramenta desiste com o estado da fila.

## Modelo

Vazio usa o das Configuracoes (`videos.modelo`); se tambem estiver vazio, cai no
`blackforestlabs/flux-3-max/text-to-video`. Qualquer id publicado em
fal.ai/models serve. O preco NAO e o da tabela de entrada: MEDIDO a 2026-12-02,
o modelo padrao `blackforestlabs/flux-3-max/text-to-video` custou US$ 0,65 por
um video de 5 segundos, ou seja cerca de US$ 0,13/s - nao US$ 0,015/s. Foi um
erro meu ler a linha mais barata da tabela como se fosse a do modelo em uso:
dizer o custo real ao utilizador antes de gerar.

IDs de text-to-video CONFIRMADOS na lista de modelos a 2026-12-02:
`blackforestlabs/flux-3-max/text-to-video` e `minimax/h3-max/text-to-video`.
Nao inventar o id: o campo `/models/<id>` da pagina do modelo e o proprio id.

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
