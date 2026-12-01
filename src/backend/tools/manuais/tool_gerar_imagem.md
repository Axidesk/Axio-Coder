# tool_gerar_imagem

Pede a um gerador externo a imagem descrita no prompt, grava-a e entrega-a a voce.

## Os provedores, e por que esta ordem

| provedor | precisa | limite | paga-se |
|---|---|---|---|
| `pollinations` | **nada** | 1 pedido / 15 s no anonimo | marca d'agua no canto, modelo menor |
| `cloudflare` | cartao `cloudflare` no cofre com `conta` e `chave` | 10k neurons/dia | sem marca |
| `huggingface` | cartao `huggingface` no cofre com `chave` | cota gratis da conta | sem marca |
| `google` | Configuracoes -> APIs, chave do AI Studio + **Imagens premium ligado** | ~US$ 0,039 / imagem | sem marca, melhor composicao |

Sem cartao nenhum no cofre a cadeia funciona na mesma, so com o Pollinations. O
cartao cria-se em Configuracoes -> Cofre, categoria `site`.

## O Google (premium) entra PRIMEIRO, e so quando o interruptor esta ligado

`premium()` le `imagens.premium` do settings (o interruptor "Imagens premium
(Google)", ao lado do cartao do Gemini). Ligado E com chave do AI Studio
preenchida, a cadeia passa a ser `google` primeiro e o resto depois. Ligado mas
SEM chave, a cadeia fica exatamente como estava - o interruptor nunca deixa o
sistema sem gerador.

O que ele traz a mais: a API recebe uma PROPORCAO (1:1, 16:9, 3:2, 9:16, 4:3,
4:5, 21:9...) e nao pixels, e devolve o tamanho que lhe pertence (16:9 ->
1344x768). `_proporcao()` arredonda o pedido para o valor valido mais proximo.

MEDIDO a 2026-12-01 na conta real do utilizador: o AI Studio EXIGE um projeto
Google Cloud importado para criar a chave, e a conta nao tem nenhum ("No Cloud
Projects Available"). E a API de imagem e paga, o que exige faturamento ativo na
conta Cloud - logo criar essa chave e decisao do utilizador, nao do agente.

MEDIDO a 2026-12-01: o Google tirou a geracao de imagem (Gemini/Imagen) do tier
gratuito de API em dezembro de 2025 - no AI Studio a WEB ainda gera de graca, mas
por API e pago. Nao ha caminho gratis por ai. E a subscricao Gemini Advanced nao
da quota nenhuma de API: sao contas separadas (confirmado no forum oficial da
Google).

## O modelo do Cloudflare: volume ou qualidade

O parametro `modelo` escolhe o modelo dentro do Cloudflare. Nome curto
(`flux-2-klein-9b`) ou nome completo (`@cf/leonardo/phoenix-1.0`), tanto faz.
Os neuronios sao os da tabela oficial de precos da Cloudflare.

| modelo | neurons por 1024x1024 | imagens gratis/dia |
|---|---|---|
| `flux-1-schnell` (padrao) | ~58 | **~173** |
| `flux-2-klein-4b` | ~126 | ~80 |
| `flux-2-klein-9b` | ~1364 | ~7 |

Acima dos 10 000 neurons/dia: $0.011 por 1000. Ou seja, **mil imagens do schnell
custam ~$0.63** - mesmo a pagar e barato.

Escolha: `flux-1-schnell` para volume e rascunhos (composicao rapida de um
layout); `flux-2-klein-9b` so para as 2-3 imagens de heroi de um site, onde a
qualidade aparece inteira.

Cada modelo exige um PROTOCOLO diferente, e isso foi medido contra a API a correr
(2026-12-01), nao lido de exemplo:

- `flux-1-schnell` -> **JSON**, e recusa `width`/`height` com 400 ("Additional or
  unevaluated properties"). Devolve sempre 1024x1024. `steps=4` e aceito.
- `flux-2-klein-*` -> **multipart/form-data**, e respeita `width`/`height`
  (pedido 1024x576, devolvido 1024x576). JSON nele da 400 ("required properties at
  '/' are 'multipart'").

O nome do modelo decide o protocolo; nao ha tentativa as cegas. Se a Cloudflare
recusar o modelo, o erro aparece na cadeia e os outros provedores continuam a ser
tentados.

## Como se escreve o prompt

O modelo nao sabe o contexto do teu layout: diga tudo. Assunto, enquadramento,
luz, estilo, e o que NAO quer. Em ingles rende mais.

Ruim: `imagem para o site`.
Bom: `editorial photo of a drone flying over a vineyard at golden hour, wide shot,
shallow depth of field, warm light, no text, no people`.

## As regras que nao se negoceiam

1. **A imagem nao esta aprovada por ter sido gerada.** A ferramenta entrega-a a
   voce justamente para a julgar: ela cabe no layout? o contexto bate? o texto que
   a legenda promete esta la? Se nao, gere outra variacao antes de a usar.
2. **Proporcao antes de gerar.** O heroi de um site e 16:9 (1536x864); um cartao
   quadrado e 1024x1024. Gerar quadrado e cortar depois perde composicao.
3. **A imagem aprovada vai para a pasta do projeto.** Ela nasce em
   `gerados/<projeto>/imagens/`, que esta fora do git. Para o site, copie-a para a
   pasta de assets do projeto e so entao mude o HTML.
4. **Peso.** Acima de ~300 KB numa imagem de cartao, comprima antes de publicar.

## Variacoes

`variacoes=3` gera tres com sementes diferentes na mesma chamada - e o caminho
quando a primeira nao convence. Cada imagem volta com o seu caminho.

## O que esta ferramenta NAO faz

Nao gera video: nao ha provedor gratuito decente. Nao edita imagem (inpainting,
remover fundo). Nao substitui `tool_ver_imagem` - gerar e olhar sao coisas
separadas, e a segunda continua a ser a que da o veredicto.
