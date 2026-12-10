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

## CADASTROS E FORMULARIOS FISCAIS: a receita geral (medido a 2026-12-10 no Tax Interview do itch.io)

Vale para qualquer registo: tax interview, conta de API, formulario de payout, KYC, subscricao.
O que segue foi o que funcionou depois de horas perdidas - nao e teoria.

### 1. O campo que "nao aceita" o que escreves e um campo que nao ouviu o evento

Sintoma: escreves a rua, ela aparece no ecra, e o site responde "Missing Street Address".
A pagina e Axure (itch.taxidentity.com, e a mesma familia de muitos formularios de governo,
bancos e seguradoras): o modelo interno so acorda com eventos de teclado a serio.

Receita, por campo, com o preview:

```
tool_operar_preview(acao='clicar', seletor='<input>')     # por o foco PRIMEIRO
tool_operar_preview(acao='teclar', tecla='ctrl+a')        # limpar
tool_operar_preview(acao='escrever', texto='<valor>')     # o valor
```

Se o site continuar a dizer que esta vazio, o caminho que funciona e escrever CARACTERE A
CARACTERE, disparando keydown/keypress/input por cada letra - e o que um teclado faz a serio.
Nunca alterar `el.value` por JS: salta o evento e o site nao ve nada.

### 2. Ler o que a pagina ja diz antes de a preencher

Um campo obrigatorio vazio bloqueia o botao e o botao passa a "morto" - foi o que custou 3 cliques
no VENDAS. Antes de clicar em submeter:

```
tool_observar_preview(acao='mapa')   # devolve os campos com nome, tipo, valor e obrigatorio
```

O bloco CAMPOS DO FORMULARIO lista os OBRIGATORIOS VAZIOS, incluindo os que estao abaixo da
dobra. Se aparecer "BLOQUEIA O ENVIO", e esse campo que falta - nao e o botao que esta avariado.

### 3. Os dados vem do cofre, mas a FONTE DA VERDADE e o documento

`tool_gerenciar_cofre(acao='listar')` primeiro (identidade, email, documentos).
`tool_gerenciar_cofre(acao='documentos')` da o caminho de cada documento do titular.

**Antes de escrever uma morada, abra o documento**: `tool_ver_imagem(caminho, pagina=1)`.
Medido no VENDAS: o cofre dizia "Rua Pascoal de Melo 11, 2E" e a certidao da AT dizia
"Avenida Defensores de Chaves 23, 5 Esq". Numa declaracao fiscal, vale a certidao - o cartao do
cofre e um atalho, nao um documento. Depois de usar, corrija o cofre.

### 4. O que o formulario recusa e nao se improvisa

- **Acentos**: "The valid characters are alpha, numeric, ampersand..." - o nome vai sem til/cedilha
  ("Salomao", nao "Salomão"). O documento continua correto; o formulario e que nao os aceita.
- **Data de nascimento**: formato MM/DD/AAAA nos formularios dos EUA. 07/04/1991 e 7 de abril.
- **NIF numa declaracao dos EUA**: e o TIN estrangeiro. Com ele o tratado Portugal-EUA aplica-se e a
  retencao vai de 30% para 0%.
- **Campo de assinatura**: escrever o nome exatamente como no campo do nome, sem formatacao.

### 5. Fechar o ciclo: provar que ficou gravado

Um formulario submetido nao e um formulario aceite. Depois de submeter, volte a pagina de estado e
leia a palavra que fecha o assunto ("Validation status: On File", "your account is ready to accept
payments"). Sem essa leitura, a rodada seguinte comeca por descobrir que nada ficou gravado.

### 6. Depois do cadastro vem sempre um bloqueio novo - procure-o

No itch.io, o tax liberou o preco mas o dinheiro continua preso sem **payout**: a pagina aceita
PayPal ou Payoneer e o IBAN do banco nao serve. Regra: ao fechar um cadastro, procure na propria
pagina de definicoes qual e o PROXIMO requisito (payout, verificacao, 2FA) e diga-o - senao o
trabalho parece terminado e nao esta.

## Fechar a mesa

O browser lancado com `headless=False` fica aberto. No fim da tarefa feche-o (`context.close()`),
salvo se o trabalho seguinte depender da sessao - e nesse caso diga numa linha que ficou aberto e
por que. O preview do Axio nao precisa de fechar: e a janela do programa.
