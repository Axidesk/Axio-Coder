# tool_ajustar_contexto

Controla o teto de tokens do histórico do modelo em uso nesta área — quanto de
conversa cabe antes de o Axio resumir e perder detalhe.

- Sem `limite`: devolve o valor em uso, o padrão, o mínimo e o máximo recomendado.
- Com `limite` (inteiro): ajusta o slide daquele modelo na aba **Uso de dados**
  (Configurações → Uso de dados). Fica gravado para esta área; a interface reflete
  na hora (anel, barras e rótulo da memória).

Máximos recomendados (janela do modelo menos a instrução e a reserva de resposta):

- DeepSeek (`deepseek-flash` / `deepseek-v4-pro`): padrão 74.000 (o equivalente a 80
  mensagens, medido 2026-12-27: 45 mensagens desta area davam 41.296 tokens, media de
  918 por mensagem), máximo 600.000. Janela de 1M tokens e saída máxima de 384K
  (doc oficial, api-docs.deepseek.com).
- Gemini (`gemini-3.8-flash` e abaixo): padrão 30.000, máximo 900.000. Janela de
  1M tokens e saída máxima de 65.536 (docs ai.google.dev). No nível gratuito o
  limite de 250 mil tokens de entrada por minuto por projeto segura o teto
  prático em ~190 mil.

Quando usar: tarefa longa (modelagem com várias iterações, refatoração grande,
depuração de várias voltas) — suba o teto ANTES de chegar ao padrão, para não
compactar a conversa a meio do trabalho.
