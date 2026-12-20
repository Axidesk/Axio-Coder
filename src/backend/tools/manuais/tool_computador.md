# tool_computador — uso do computador guiado por visao

Controla o computador com visao do modelo: tira uma captura, o modelo decide a acao, a acao e executada e uma nova
captura volta. Dois motores (escolhidos pelo modelo do turno) e dois alvos (`tela`):

- **tela='desktop'** (padrao no DeepSeek, quando nao ha url_inicial): a TELA DO WINDOWS inteira - qualquer
  programa aberto (Unreal, Blender, Bloco de notas, navegador do usuario). Captura = `PIL.ImageGrab.grab()` da tela
  principal (1920x1080 aqui); acoes por `pywinauto` (`mouse` e `keyboard`), coordenadas em pixels da captura.
- **tela='browser'**: um Chromium do Playwright (janela 1440x900). Para automatizar um site o caminho melhor e
  `tool_observar_preview`/`tool_operar_preview` (leem o DOM); o browser aqui serve quando for preciso ver a pagina
  como imagem.
- **tela vazio**: usa browser se vier `url_inicial`; senao desktop (DeepSeek) ou browser (Gemini).

Motores:

- **DeepSeek Flash** (`deepseek-flash`, V4.1-Flash-1214): API Responses com function calling + visao (imagem no
  `function_call_output`, `detail: high`). A API DeepSeek ignora o tool `computer_use` built-in - o loop manda as
  funcoes (click, type_text, press_key, scroll, zoom, ...) e o modelo devolve as chamadas.
- **Gemini 3.8 Flash** (`gemini-flash`): API Interactions com a ferramenta `computer_use`; SO navegador (Playwright).
- `deepseek-v4-pro` nao suporta computer use; a ferramenta nao aparece nesse modelo.

## Fluxo

1. `tool_computador(acao='executar', objetivo='...', tela='desktop')` (ou `tela='browser'`, url_inicial opcional):
   tira a captura inicial e comeca o loop (ate 8 turnos).
2. Se a resposta indicar que uma acao do Gemini precisa de confirmacao: pergunte ao usuario; se autorizar,
   `tool_computador(acao='continuar', confirmar=True)`.
3. Limite de turnos atingido: `tool_computador(acao='continuar')` retoma a mesma sessao (desktop ou browser).
4. `tool_computador(acao='encerrar')` fecha o navegador (se houver) e limpa a sessao.

## Desktop: o que foi medido

- Captura: JPEG qualidade 80 (~244 KB / 41 ms em 1920x1080; PNG era 415 KB / 150 ms). A API aceita JPEG no
  `detail: high`.
- Acoes: `click`, `double_click`, `type_text` (clica em x,y, Ctrl+A+Backspace se `clear_first`, digita),
  `press_key`, `key_combo` (ex: 'Control+A', 'Shift+Tab', 'ctrl+s'), `scroll` (up/down/left/right),
  `move`, `drag`, `wait`, `navigate` (abre a URL no navegador padrao) e `go_back`/`go_forward` (Alt+Left/Right).
- **`zoom(x, y, width, height)`**: recorta e devolve so a regiao ampliada - para LER texto pequeno (menu, campo).
  A captura do recorte mantem as coordenadas da tela real (some x,y do canto ao clicar). Sem zoom, um screenshot
  de 1920 px chega ao modelo reduzido e a letra do menu some.
- Teclas: nomes do Playwright sao traduzidos ('ArrowDown' -> {DOWN}, 'Escape' -> {ESC}, 'Enter' -> {ENTER},
  'PageDown' -> {PGDN}); combinacoes com ctrl/alt/shift/win viram '^', '%', '+', {VK_LWIN down}...
- Caracteres especiais no texto digitado (+^%~(){} ) vao escapados entre chaves (o pywinauto le esses como tecla).
- Escala de DPI: se a captura e a tela logica diferirem, as coordenadas sao convertidas (`_ponto_real`).
- O mouse e o teclado sao os do sistema (input real): a acao leva a janela alvo para a frente; nao ha PWM.
- `wait` entre acoes: 0.25 s fixo depois de cada acao + o tempo da captura.

## Detalhes que mudam o resultado

- No DeepSeek o historico e podado para as ultimas 3 capturas (`MAX_IMAGENS_NO_HISTORICO`); a API Responses e
  stateless e o historico inteiro e reenviado a cada passo.
- `reasoning={"effort": "none"}` no DeepSeek - computer use iterativo corre mais rapido sem thinking.
- `done(summary)` encerra e devolve o resumo; mensagem final sem chamadas tambem encerra.
- Cada acao devolve uma NOVA captura da tela; o modelo e instruido a olhar antes do proximo passo.
