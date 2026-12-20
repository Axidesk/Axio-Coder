# tool_computador — uso do computador num navegador Chromium real

Controla um navegador Chromium (Playwright, janela visivel 1440x900) guiado por um modelo com visao.
Dois motores, escolhidos sozinhos pelo modelo em uso no turno:

- **Gemini 3.8 Flash** (`ai_model='gemini-flash'`): API Interactions com a ferramenta `computer_use` (ambiente browser). Coordenadas normalizadas 0-1000 internamente.
- **DeepSeek Flash** (`deepseek-flash`, V4.1-Flash-1214): API Responses com function calling + visao (imagem no `function_call_output`, `detail: high`). Coordenadas em **pixels reais** da tela 1440x900. A API DeepSeek ignora o tool `computer_use` built-in — o loop manda as ferramentas de acao (click, type_text, press_key, scroll, ...) como funcoes e o modelo devolve as chamadas.

O `deepseek-v4-pro` NAO suporta computer use (a doc so recomenda o V4.1-Flash-1214+); a ferramenta nao aparece nesse modelo.

## Fluxo

1. `tool_computador(acao='executar', objetivo='...', url_inicial='...')` — abre o Chromium, tira a captura inicial e comeca o loop (ate 8 turnos).
2. Se a resposta indicar que uma acao do Gemini precisa de confirmacao, pergunte ao usuario; se ele autorizar: `tool_computador(acao='continuar', confirmar=True)`.
3. Se atingir o limite de turnos: `tool_computador(acao='continuar')` retoma a mesma sessao.
4. `tool_computador(acao='encerrar')` fecha o navegador e limpa a sessao.

## Detalhes que mudam o resultado

- A janela do Chromium fica visivel na tela; o usuario pode acompanhar. Nao ha headless.
- No DeepSeek, o historico da conversa com as imagens e podado para as ultimas 3 capturas (`MAX_IMAGENS_NO_HISTORICO`), porque a API Responses e stateless e o historico inteiro e reenviado a cada passo.
- `reasoning={"effort": "none"}` no DeepSeek — computer use iterativo corre mais rapido sem thinking.
- A acao `done(summary)` encerra e devolve o resumo; a mensagem final `message` sem chamadas tambem encerra.
- O screenshot devolvido depois de cada acao e o NOVO estado da pagina; o modelo e instruido a olhar antes do proximo passo.
