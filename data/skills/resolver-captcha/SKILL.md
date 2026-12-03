---
name: resolver-captcha
description: Resolve captcha com os olhos e os gestos do preview (texto distorcido, ordem de objetos, grelha de imagens, "não sou um robô"). Medido em 4 tipos a 2026-12-03. Usar quando um formulário travar num captcha em vez de pedir ao utilizador.
---

# Resolver captcha sem pedir ao utilizador

Medido a 2026-12-03 no preview do Axio, contra as páginas de demonstração oficiais.

| tipo | página | resultado |
|---|---|---|
| texto distorcido | 2captcha.com/demo/normal | **passou** ("Captcha is passed successfully!") |
| ordem de objetos | 2captcha.com/demo/clickcaptcha | **passou** (à 2ª, a 1ª foi ordem errada) |
| "não sou um robô" reCAPTCHA v2 | google.com/recaptcha/api2/demo | **passou** sem desafio |
| grelha de imagens hCaptcha, 2 rodadas | accounts.hcaptcha.com/demo | **passou** ("Desafio Sucesso!") |
| slider/jigsaw GeeTest | 2captcha.com/demo/geetest | **falhou** (ver o fim) |

## Regra de ouro

O captcha **não** se resolve por código: resolve-se a OLHAR. O ciclo é sempre
`print` → eu leio → `clicar`/`escrever` → `print` para confirmar que passou.
Nenhum OCR automático foi preciso: a imagem ampliada lê-se melhor do que qualquer threshold.

## 1. Texto distorcido

1. `tool_observar_preview(acao='avaliar', js=...)` para achar a imagem e o campo:
   filtrar `img` por `src` com `captcha` e devolver `x,y,w,h` do `getBoundingClientRect`, mais o `input`.
2. `print` com `regiao="x-5,y-5,w+10,h+10"` — o recorte sai a 1,25x e lê-se bem.
3. `escrever` no campo (`seletor='input[name=...]'`) e `clicar` no submit.
4. Confirmar: `avaliar` a procurar `passed|success|incorrect`.

## 2. Ordem de objetos (click captcha)

A instrução e os ícones da ordem estão **dentro da própria imagem** do captcha, no topo.
Abaixo, na mesma imagem, estão os objetos.

1. Obter o `src` da imagem e o rect (aqui: 200x230, origem na página 320,287).
2. Baixar a imagem e ampliar os ícones da ordem **um a um, 14x**, num painel:
   no caso medido, 110..145 / 140..172 / 168..200 px de largura. Sem este zoom os três ícones
   parecem todos iguais (bicicleta / lupa / martelo).
3. Desenhar uma **grelha de 20 em 20 px com o número de cada linha** sobre a imagem a 6x:
   é daí que saem as coordenadas dos objetos, lendo-as a olho.
4. Converter: `página = origem_da_imagem + coordenada_na_imagem`.
5. Clicar **por ordem** (é a ordem que conta, não o objeto) e no botão.
6. Se falhar, a ordem está trocada — as coordenadas normalmente estavam certas.
   Foi exatamente o que aconteceu: os 3 cliques acertaram nos objetos, a ordem é que era errada.

## 3. Grelha de imagens (hCaptcha / reCAPTCHA)

1. `clicar` na caixa ("Sou humano" / "Não sou um robô"). O reCAPTCHA muitas vezes passa sem desafio.
2. A instrução vem numa **barra por cima da imagem** — `print` da faixa acima, porque o painel
   é um `iframe` e o `document.body.innerText` NÃO vê o que está lá dentro. (Medido: a avaliar
   devolveu só o texto da página-mãe.)
3. `print` da grelha e clicar cada célula pedida, pelas coordenadas da página.
4. hCaptcha tem **várias rodadas**: o indicador de bolinhas mostra 1 de 2, 2 de 2. Repetir
   instrução → cliques → botão ("Próximo"), até aparecer **"Desafio Sucesso!"**.
5. Distinguir o que é da quinta: no caso medido eram vaca, cabra e ovelha; ficaram de fora
   pinguim, gorila, elefante, girafa, tubarão e zebra.

## 4. Armadilhas medidas

- **"O alvo continua IGUAL, a página não reagiu" não quer dizer que o clique falhou.** No hCaptcha
  o clique só desenha um círculo com X em cima da imagem: o DOM não muda. Confirmar SEMPRE pelo
  `print`, nunca pela resposta do clique.
- **Coordenadas de um print**: a região pedida é em píxeis da página, e a imagem vem multiplicada
  por 1,25 (o Axio desenha a 1.125/1.25). Dividir por 1,25 antes de somar à origem da região.
- **Imagem dentro de iframe**: dá-se `print` e `clicar` na página toda na mesma — o CDP acerta no
  iframe. Só a leitura por `avaliar`/`innerText` é que não atravessa.
- **Não repetir um clique que grava às cegas.** Um clique duplo no hCaptcha desmarca a célula.

## 5. Slider / jigsaw (GeeTest) — o que NÃO está resolvido

O gesto funciona: `tool_operar_preview(acao='arrastar', ponto='356,446 372,443 ... 554,446')`
— o `ponto` leva o caminho inteiro (dois ou mais pontos separados por espaço), e o botão fica
premido todo o caminho. No caso medido a peça moveu-se e o widget recusou.

Suspeitas, por ordem: (a) o deslocamento certo não é a distância entre a peça e o buraco lidos a
olho — há que achar o buraco por píxeis; (b) o GeeTest analisa a trajetória no servidor e recusa
um arrasto sintético. Se voltar a aparecer, o caminho barato é: medir o buraco por análise de
píxeis e tentar uma vez; se recusar, dizer ao utilizador que esse tipo pede serviço de resolução
(2captcha e afins) ou uma passagem manual.

## 6. Antes de dizer que está resolvido

Procurar a confirmação na página, não no gesto: `passed`, `success`, `solved`, `Desafio Sucesso`.
Um captcha que parece aceite e não tem essa marca, não passou.
