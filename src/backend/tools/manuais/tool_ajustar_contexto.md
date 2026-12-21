# tool_ajustar_contexto

Controla o teto de tokens do histórico desta sessão — quanto de conversa cabe antes de
o Axio resumir e perder detalhe.

- Sem `limite`: devolve o valor em uso, o padrão do `.env` e o máximo do modelo.
- Com `limite` (inteiro): muda o teto SÓ para esta sessão; a interface reflete na hora
  (anel, barras e rótulo da memória).

Quando usar: tarefa longa (modelagem com várias iterações, refatoração grande,
depuração de várias voltas) — suba o teto ANTES de chegar ao padrão, para não
compactar a conversa a meio do trabalho.

O ajuste vale só para esta sessão: um reinício do backend volta ao padrão.
