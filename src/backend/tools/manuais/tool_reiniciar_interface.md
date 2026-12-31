# tool_reiniciar_interface

Pede o reinício no FIM desta rodada, para o código que acabaste de escrever entrar em
vigor.

- Mexeste só no frontend/backend: a janela recarrega e o Flask arranca de novo.
- Mexeste no processo principal (`src/main.js`, `preview-cdp.js`, `overlay.js`,
  `raciocinio_preload.js`): fecha e REABRE a aplicação inteira, porque o Ctrl+Shift+B
  não relê esses ficheiros.
- A conversa volta nos dois casos; um turno que ainda esteja a correr continua no
  mesmo card do log da sessao (a janela reconhece-o pelo turn_id que o servidor
  anuncia ao religar).

Use no fim de uma rodada que melhorou alguma ferramenta tua; NÃO use a meio do
trabalho. O texto da resposta tem de estar entregue antes do reinício (ele apaga a
mensagem do chat se a janela fechar primeiro).

Sem parâmetros.
