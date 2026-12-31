---
name: publicar-no-git
description: Publica o trabalho no git sem a pane do status que colapsa pastas, e diz o que nunca entra no commit. Usar quando for commitar ou empurrar.
author: Axio Coder
---
MEDIDO A 2026-09-19, ao construir a `tool_publicar_git`.

## A ARMADILHA QUE OBRIGOU A GUARDA EM DOIS TEMPOS
`git status --short` COLAPSA pasta nova (nao versionada) numa unica entrada com barra: uma pasta `data/` com `cofre.json` e `settings.json` la dentro aparece como `?? data/`. Uma guarda de segredos que so olhe para o status NUNCA ve `data/cofre.json` - `_e_segredo("data/")` e False.

O que resolve: `git diff --cached --name-only` lista os ficheiros UM A UM, nunca a pasta. Por isso a guarda corre outra vez DEPOIS do `git add -A` e, se apanhar um segredo, desfaz o stage (`git reset` e, se falhar - repo sem nenhum commit -, `git rm --cached --quiet -- <caminhos>`) e volta a poe-lo como estava. PROVADO num repo descartavel em `%TEMP%`: com `data/cofre.json` (pasta colapsada) e um ficheiro de codigo qualquer pendentes, a primeira guarda deixa passar, a segunda recusa, o `HEAD` nao se move, o stage fica vazio e o ficheiro continua no disco.

## OUTRAS DECISOES DA FERRAMENTA
- Mensagem por FICHEIRO (`git commit -F` e `git tag -a -F`), nunca por `-m`: acentos e varias linhas passam intactos e nao dependem da codepage do cmd. O ficheiro vive em `%TEMP%` e e apagado num `finally`.
- `git_saida` devolve stderr so quando o codigo de saida e diferente de zero, logo um `git push` bom (que escreve o progresso no stderr) NAO e lido como erro. A sincronia final confirma-se com `git status --short --branch`, nao com o texto do push.
- Lista de ficheiros (parametro `ficheiros`): por virgula quando houver virgula; sem virgula, por espaco - mas se a string inteira existir como caminho dentro da raiz, e UM caminho (e o que salva um nome com espacos). Publicar SO uma lista de caminhos e o caminho normal numa rodada so de documentacao: sem `ficheiros`, a ferramenta leva tudo o que mudou, e isso junta assuntos que nao pertencem ao mesmo commit.
- Verificado a 2026-09-19: `git add <caminho>` tambem poe em stage um ficheiro APAGADO (a remocao entra no commit sem `git rm`).

## PUBLICAR NAO ACABA NO PUSH: CONFERIR O RENDER (obrigatorio, 2026-12-02)
Um `push` aceite prova que o texto chegou ao remoto - nao prova que a pagina ficou boa. Depois de qualquer publicação com imagem (README, Release, pagina), ABRIR o resultado e OLHAR, ampliado. A receita completa - o padrao que a imagem tem de seguir, a sintaxe igual a das vizinhas, e por que nao se recorta um painel - vive em `data/skills/releases-no-git/SKILL.md`, PARTE 5, itens 5 a 7. Resumo: **imagem nova segue o enquadramento e a sintaxe das que ja la estao**; a prova e o render, nunca o ficheiro.

## ETIQUETAS E VERSOES (o que ficou coerente)
`main` == `v3.1.3` == versao no `package.json` (326ae67), com 3 commits de documentacao por cima (`418cb84`, `bf5cdb7`, `b389e6d`) - a excecao deliberada da nota das releases. Commits DEPOIS de uma etiqueta sao normais (desenvolvimento a seguir a uma release); o que NAO pode acontecer e a etiqueta apontar para um commit cuja versao no codigo e outra. Foi esse o defeito da v3.1.0 e da v3.1.1, corrigido na v3.1.2.

## Antes e depois de publicar: olhar a imagem e o render (movido das preferencias, 31/12/2026)

- ANTES DE PUBLICAR QUALQUER IMAGEM, ABRIR E OLHAR.
- Conferir quatro coisas, sempre: (1) e a imagem CERTA - o nome do ficheiro mente (data/repositorio/social-preview.jpg continha a arvore de Natal, e interface.jpg continha a janela vazia); (2) tem CONTEUDO - uma captura de tela preta nao serve de abertura, por muito que se chame "interface"; (3) a PROPORCAO e o tamanho em que vai aparecer - um logotipo de 1408x640 renderizado a 88px de largura fica ilegivel e o GitHub mostra-o como um selo minusculo; a abertura quer-se uma faixa larga (1280x400) com a marca e o nome; (4) faz sentido com o texto ao lado.
- Faltando imagem para o efeito desejado, COMPOR (PIL: fundo, marca, tipografia Segoe UI) ou gerar com IA - nunca publicar o que nao se olhou.
- DEPOIS DE PUBLICAR, CONFERIR O RENDER - E OBRIGATORIO, SEM EXCECAO.
- Publicar e metade do trabalho; a outra metade e ABRIR a pagina publicada e OLHAR.
- Um push aceite nao prova que a pagina ficou boa - prova so que o texto chegou la.
- 1.
- Toda imagem de README segue o MESMO PADRAO do resto: se as outras sao capturas da janela inteira, a nova tambem e.
- Um recorte apertado de um painel, com a barra lateral cortada a meio e sem a moldura da janela, destoa - e o olho ve isso antes de qualquer numero.
- Se um texto precisa de ser legivel e por isso se pensou em recortar, a resposta NAO e recortar: e mostrar a janela inteira (o GitHub mostra-a grande e o conceito passa pelo titulo e pelo alt).
- 2.
- Se todas as imagens usam `![alt](caminho)`, a nova usa a MESMA sintaxe.
- Uma imagem em `<p align="center"><img width="620">` no meio de markdown puro aparece mais estreita que as vizinhas e le-se como defeito.
- Procurar as outras imagens do ficheiro antes de escrever a linha.
- 3.
- Comparar LARGURAS de facto: pedir o HTML publicado e confirmar que as imagens saem todas com a mesma sintaxe (`<p dir="auto"><a><img src=...`).
- Ampliar a zona publicada e medir se a nova ocupa a largura do texto, como as outras.
- 4.
- Ler a pagina a olho: abrir o Chrome, Ctrl+Shift+R, e OLHAR a seccao.
- Nao a miniatura - ampliar a regiao.
- A miniatura de uma captura de 2696px engana e ja me fez concluir o contrario do que estava.
- Isto vale para README, Releases, site proprio e qualquer pagina publicada.
- A prova e o render, nao o ficheiro.
