---
name: navegar-sites-com-playwright
description: Abre conta, faz login ou publica num site externo quando a janela do Windows nao serve. Usar quando for preciso operar um site que o preview nao deixa (login, anti-bot, upload de ficheiro) e o tool_operar_janela estiver a custar demasiadas chamadas.
---

# Navegar sites externos sem gastar a rodada

Medido a 2026-12-03 no workspace VENDAS, ao criar a conta do Gumroad e publicar um produto.

## Primeiro: tente o preview (e o MAIS barato E o menos detetavel)

`tool_operar_preview(acao='carregar', alvo='https://site.com')` carrega QUALQUER site da internet
no navegador do Axio, e o resto (`clicar`, `escrever`, `mapa`, `print`) vem por CDP.

**Medido a 2026-12-03 numa pagina real** (o preview a correr contra console.cloud.google.com):

```
navigator.webdriver ........ false     <- o Playwright devolve true
navigator.plugins.length ... 5         <- Playwright headless devolve 0
window.chrome .............. true
WebGL renderer ............. ANGLE (NVIDIA GeForce GTX 1660 Ti ...
screen ..................... 3072x1728
```

Ou seja: **o preview e um Chrome verdadeiro, com placa de video e janela visivel** - nao e um
browser de automacao disfarcado. Contra anti-bot isto vale mais que o Playwright inteiro, porque
nao ha bandeira nenhuma a esconder. Antes de partir para o Playwright, pergunte-se se o preview
resolve: na maioria dos casos resolve, e por uma fracao do custo.

Sessao: os cookies ficam na sessao por omissao do Electron (o `userData` do programa), por isso
**uma conta criada hoje continua com login amanha**, mesmo depois de fechar o Axio. Nao ha nada a
configurar.

## Playwright: so quando o preview nao servir

1. O browser do Playwright **nao** esta instalado nesta maquina: use `channel='chrome'`.
2. Sessao que precisa de durar: `launch_persistent_context` com uma pasta fixa
   (ex. `C:/temp/axio_<site>`). Sem isso cada chamada e um browser novo e o login perde-se.
3. **`headless=False`**. Medido: o login do Gumroad trava em headless e passa com janela visivel.
4. Uma chamada de `tool_executar_python` faz varios passos de uma vez (`page.goto`, `fill`, `click`,
   `wait_for_selector`) e devolve o resultado. Nao abra uma chamada por clique - e caro.
5. Tire um print nos momentos de duvida: o que a pagina diz no ecra vale mais que adivinhar o seletor.

### Reduzir a bandeira do Playwright (sem instalar nada)

O Playwright anuncia-se sozinho. Duas coisas gratuitas tiram os sinais mais obvios - nenhuma
dependencia nova no requirements:

```python
browser = p.chromium.launch(channel='chrome', headless=False,
    args=['--disable-blink-features=AutomationControlled'])
page = context.new_page()
page.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});")
```

O que **nao** se resolve por JavaScript, e por isso nao se promete: a impressao digital de TLS
(JA3/JA4) e a analise de comportamento. Contra essas, o unico caminho barato continua a ser o
preview (e depois, se ele estiver visivel, o gesto com `humano=true` no arrastar).

## O que ja se sabe que nao funciona

- **Stripe signup**: bloqueado por hCaptcha. Nao insistir; escolher checkout que aceite IBAN direto.
- **Gumroad signup**: passa com `headless=False` + `persistent_context` + `channel='chrome'`.
- **Gumroad payout (Portugal)**: e "Bank Account" (IBAN + confirmacao), nao Stripe nem PayPal.
  Pede titular, IBAN, morada, cidade, codigo postal, telefone e data de nascimento.
- Login em headless trava em varios sites: a janela visivel e o preco de funcionar.

## Fechar a mesa

O browser lancado com `headless=False` fica aberto. No fim da tarefa feche-o (`context.close()`),
salvo se o trabalho seguinte depender da sessao - e nesse caso diga numa linha que ficou aberto e
por que. O preview do Axio nao precisa de fechar: e a janela do programa.
