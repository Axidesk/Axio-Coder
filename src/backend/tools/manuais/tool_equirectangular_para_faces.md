# tool_equirectangular_para_faces

Corta uma panorâmica equirectangular (2:1) nas 6 faces de um cubo, e o caminho de volta.

Serve à estimativa de profundidade de uma panorâmica: no equirectangular inteiro o
modelo (treinado em perspetiva) devolve um manto ondulado; estimando face a face e
voltando a juntar, a geometria fica lisa.

- Normal: recebe `origem` (a panorâmica) e grava as 6 faces em `destino`.
- Com `recompor=true`: faz o contrário — pega nas 6 faces (pasta `origem`) e
  reconstrói o equirectangular.
- Prove com `largura` na recomposição: 2:1 é a proporção de uma panorâmica.

## Parâmetros

- `origem` (obrigatório): imagem equirectangular ou pasta com as 6 faces (com `recompor`).
- `destino`: pasta de saída (ou ficheiro, com `recompor`).
- `lado`: lado de cada face, em px.
- `recompor`: `true` junta as 6 faces de volta.
- `largura`: largura final da panorâmica recomposta.
