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
