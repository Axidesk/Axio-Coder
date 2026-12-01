# tool_gerar_imagem

Pede a um gerador externo a imagem descrita no prompt, grava-a e entrega-a a voce.

## Os provedores, e por que esta ordem

| provedor | precisa | limite | paga-se |
|---|---|---|---|
| `pollinations` | **nada** | 1 pedido / 15 s no anonimo | marca d'agua no canto, modelo menor |
| `cloudflare` | cartao `cloudflare` no cofre com `conta` e `chave` | 10k neurons/dia | sem marca |
| `huggingface` | cartao `huggingface` no cofre com `chave` | cota gratis da conta | sem marca |

Sem cartao nenhum no cofre a cadeia funciona na mesma, so com o Pollinations. O
cartao cria-se em Configuracoes -> Cofre, categoria `site`.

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

O `steps` so vai para o schnell (e o unico cujo esquema o aceita); nos outros o
pedido vai sem ele. Se a Cloudflare recusar o modelo, o erro aparece na cadeia e
os outros provedores continuam a ser tentados.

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
