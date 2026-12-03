---
name: navegar-sites-com-playwright
description: Abre conta, faz login ou publica num site externo quando a janela do Windows não serve. Usar quando for preciso operar um site que o preview não deixa (login, anti-bot, upload de ficheiro) e o tool_operar_janela estiver a custar demasiadas chamadas.
---

# Navegar sites externos sem gastar a rodada

Medido a 2026-12-03 no workspace VENDAS, ao criar a conta do Gumroad e publicar um produto.

## Primeiro: tente o preview (é o mais barato)
`tool_operar_preview(acao='carregar', alvo='https://site.com')` carrega QUALQUER URL no navegador
do Axio, e o resto (`clicar`, `escrever`, `mapa`, `print`) vem por CDP. Serve para site público e
para medir a página. Só cai para o Playwright quando há login com sessão, anti-bot ou upload.

## Playwright: a receita que funcionou
1. O browser do Playwright **não** está instalado nesta máquina: use `channel='chrome'`.
2. Sessão que precisa de durar (login, 2FA, carrinho): `launch_persistent_context` com uma pasta
   fixa, ex. `C:/temp/axio_<site>`. Sem isso cada chamada é um browser novo e o login perde-se.
3. **`headless=False`**. Medido: o login do Gumroad trava em headless e passa com janela visível
   (o site deteta o modo). O browser fica aberto entre chamadas por causa da pasta persistente.
4. Uma chamada de `tool_executar_python` faz vários passos de uma vez (`page.goto`, `fill`, `click`,
   `wait_for_selector`) e devolve o resultado. Não abra uma chamada por clique - é caro.
5. Tire um `print` (screenshot para ficheiro) nos momentos de dúvida: o que a página diz no ecrã
   vale mais que adivinhar o seletor.

## O que já se sabe que não funciona
- **Stripe signup**: bloqueado por hCaptcha (desafio de imagem). Não insistir; escolher checkout
  que aceite IBAN diretamente.
- **Gumroad signup**: passa com `headless=False` + `persistent_context` + `channel='chrome'`.
- **Gumroad payout (Portugal)**: é "Bank Account" (IBAN + confirmação), não Stripe nem PayPal.
  Pede titular, IBAN, morada, cidade, código postal, telefone e data de nascimento.
- Login em headless trava em vários sites: a janela visível é o preço de funcionar.

## Fechar a mesa
O browser lançado com `headless=False` fica aberto. No fim da tarefa feche-o (`context.close()`),
salvo se o trabalho seguinte depender da sessão - e nesse caso diga numa linha que ficou aberto e
por quê.
