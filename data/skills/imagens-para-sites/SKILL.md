---
name: imagens-para-sites
description: "Escolhe, gera e confere as imagens de um layout antes de as usar: proporcao, contexto, peso e a prova de que foram olhadas. Usar em qualquer pagina, landing ou site."
author: Axio Coder
---
MEDIDO A 2026-12-01. Nasceu do buraco apontado pelo utilizador: "vc analisa a imagem antes de saber se faz sentido colocar ela ali?"

## O QUE ESTAVA PARTIDO

O guard `conferir_imagens` (src/backend/services/imagem.py) so era chamado por
`tools/publicacao.py` — ou seja, valia para ARTIGOS. Nenhum site, landing ou
layout o usava: uma imagem podia entrar num layout sem nunca ter sido vista por
mim. Hoje existe `tool_conferir_imagens_do_projeto`, que faz o mesmo para HTML/CSS.

## O CICLO, E A ORDEM NAO SE TROCA

1. **Decidir a proporcao ANTES de gerar.** Heroi 16:9 (1536x864), cartao quadrado
   1024x1024, avatar 1:1, faixa larga 21:9 (1680x720). Gerar quadrado e cortar
   depois perde a composicao e le-se como recorte de banco de imagens.
2. **Escrever o prompt com contexto.** Assunto + enquadramento + luz + estilo +
   o que NAO quer. Em ingles rende mais. "imagem para o site" nao e prompt.
3. **Gerar** com `tool_gerar_imagem`. Ela ja entrega a imagem a mim.
4. **OLHAR.** Ver sem julgar nao conta. Tres perguntas, por esta ordem:
   - cabe na proporcao do espaco que vai ocupar?
   - o contexto bate com o texto que esta ao lado?
   - tem defeito visivel (marca d'agua, texto gerado torto, maos, reflexos
     impossiveis, fundo cortado)?
   Se alguma resposta for "nao", gerar outra variacao. Nao ha terceira opcao.
5. **Copiar para a pasta de assets do projeto.** O que nasce em
   `gerados/<projeto>/imagens/` esta fora do git; o site le do projeto.
6. **Conferir** com `tool_conferir_imagens_do_projeto` antes de dizer que a pagina
   esta pronta.

## A MARCA D'AGUA DO POLLINATIONS (medido)

O tier anonimo carimba "pollinations.ai" no canto inferior direito — `nologo=true`
NAO a remove. E a cota anonima estoura depressa: medido, depois de ~4 imagens
seguidas vem `402 Payment Required`, e esperar 36 s nao basta.

Consequencia pratica:
- **Para testar e experimentar**, o Pollinations serve (4 s por imagem, sem chave).
- **Para entrega ao cliente**, precisa de conta: `auth.pollinations.ai` (gratis,
  Seed tier, 1 img/5 s, chave no cartao `pollinations` do cofre) ou Cloudflare
  Workers AI (flux-1-schnell, 10k neurons/dia, sem marca).
- Se so houver a imagem com marca e ela for FUNDO de seccao, cortar a faixa
  inferior resolve; se for cartao, nao resolve — gere noutro provedor.

## O QUE FAZ UMA IMAGEM SER BOA NUM LAYOUT

- **Escala**: a imagem tem de se ler a 400-800 px de largura. Detalhe fino
  desaparece e a seccao fica suja. Prefira composicoes de poucos elementos.
- **Espaco para o texto**: um heroi precisa de zona calma (ceu, parede, sombra)
  onde o titulo caia. Imagem cheia de detalhe + titulo por cima = ilegivel.
- **Cor**: a imagem tem de conversar com a paleta do projeto. Uma foto verde num
  layout azul/violeta briga. Se nao bater, aplique um veu da cor do fundo.
- **Peso**: acima de ~300 KB num cartao, comprima. Uma landing que demora 6 s a
  abrir perde o visitante antes da primeira imagem.
- **Nunca** uma imagem que promete o que o texto nao entrega: se a legenda fala de
  "drone sobre a vinha", a imagem tem de ter o drone (foi o defeito medido: o
  prompt pedia drone, veio so a vista aerea, e eu quase aprovei).

## O QUE NAO SE FAZ

- Usar imagem de banco sem ver (o guard apanha: "nunca foi olhada por mim").
- Encher a pagina de imagens para parecer rica — o respiro tambem e desenho.
- Deixar uma imagem quebrada: o `nao carrega` do guard rebenta em producao e nao
  aparece no editor.
- Gerar imagem de pessoa real ou imitar marca/rosto de terceiro.
