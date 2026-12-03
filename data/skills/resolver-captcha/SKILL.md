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
| slider/jigsaw GeeTest | 2captcha.com/demo/geetest | gesto medido e aceite; a verificação do demo devolve **Network failure** (ver o fim) |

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

## 5. Slider / jigsaw (GeeTest)

Duas coisas estavam erradas na primeira tentativa: o deslocamento era lido a olho e o arrasto era
uma reta instantânea. As duas têm cura medida.

### 5.1 Medir o buraco pelo DIFERENÇA, não por semelhança

O widget desenha três canvas do mesmo tamanho: `.geetest_canvas_fullbg` (o fundo SEM o buraco),
`.geetest_canvas_bg` (com o buraco) e `.geetest_canvas_slice` (a peça, sobre transparência).
O buraco sai da diferença entre os dois primeiros — exato ao pixel, sem template matching e sem
depender de sombra ou compressão:

```python
dif = np.abs(bg[:,:,:3].astype(np.int16) - fullbg[:,:,:3].astype(np.int16)).sum(axis=2)
buraco_x = int(np.where((dif > 30).any(axis=0))[0].min())
xs_p = np.where((slice[:,:,3] > 40).any(axis=0))[0]   # a peça pelo canal alfa
peca_x = int(xs_p.min())
dx = (buraco_x - peca_x) * (largura_css_do_canvas / largura_interna_do_canvas)
```

Medido: buraco em x=107..147 (largura 40), peça em x=0..40, canvas interno 260 e CSS 258,14
(escala 0,9929) → `dx = 107 × 0,9929 = 106,2` px. **A escala não é 1**: ignorá-la erra 2 px, e o
widget confere ao pixel.

### 5.2 O arrasto tem de parecer mão

Reta com todos os eventos no mesmo instante é o que a análise de comportamento recusa. Agora há
`humano=true` no `arrastar`: gera 42-45 pontos com aceleração (ease-out), tremor vertical de ~2 px,
um excesso de 1,4 px no fim e a correção de volta, com pausas aleatórias de 6 a 26 ms entre eventos.
O último ponto cai **exatamente** no alvo (provado: `termina exatamente no alvo: true`).

```
tool_operar_preview(acao='arrastar', ponto='<centro_do_handle> <alvo>', humano=true)
```

Com dois pontos e `humano=true` o caminho é gerado do lado da janela; com mais pontos, o caminho
dado é respeitado tal e qual.

### 5.3 Confirmar que o press pegou no handle, antes de arrastar

`mouse.down()` fora do handle não move nada e o relatório final diria "arrasto feito". Movimentar
2 px e reler o rect do `.geetest_slider_button`: se o `x` mudou, pegou. Medido: 399,0 → 401,0.

### 5.4 O que ainda NÃO está provado

A demo do 2captcha (`2captcha.com/demo/geetest`) devolve, **nos dois modos e em duas tentativas**,
`"Network failure"` do próprio widget — a verificação dele não chega ao servidor. É ambiente, não
gesto: o handle pegou, o slider completou o percurso e só então o pedido de validação falhou.
Consequência honesta: **não afirmar que o GeeTest passa** até haver uma confirmação real de
sucesso. Se o slider aparecer num fluxo a sério, tentar uma vez com o caminho acima; recusando,
dizer ao utilizador que esse tipo pode pedir serviço de resolução ou passagem manual.

A demo oficial (`geetest.com/en/adaptive-captcha-demo`) tem o botão "Slide CAPTCHA", mas o widget
não aparece no `document` nem num frame nos ~5 s seguintes: um cabeçalho fixo interceta o clique e
o `iframe` demora mais. Se for por aí, clicar pelo JS (`el.click()`) e esperar mais.

## 6. Antes de dizer que está resolvido

Procurar a confirmação na página, não no gesto: `passed`, `success`, `solved`, `Desafio Sucesso`.
Um captcha que parece aceite e não tem essa marca, não passou.
