---
name: releases-no-git
description: "Publica um repositorio com cara profissional: o README, o about, a versao, a etiqueta e o Release. Usar quando for arrumar a vitrine, lancar versao ou empurrar o trabalho."
author: Axio Coder
---

MEDIDO E REESCRITO A 2026-12-02 (11a versao: a abertura passou a ser uma faixa composta, e o "logotipo pequeno" foi refutado a olho). As versoes anteriores (9a) tinham o caminho `docs/interface/` para as capturas, que hoje vivem em `data/repositorio/`.

# PARTE 1 - O README (a pagina que decide se alguem instala)

## A estrutura que os repositorios com tracao usam
Levantada de tres fontes a 2026-12-02 (freecodecamp "how to structure your readme", o template do iuricode, e o relato de quem levou o Daytona a 4000 estrelas na primeira semana). A ordem importa mais que o texto:

1. **Abertura** — uma FAIXA larga (1280x400) com a marca, o nome e a frase. O "logotipo pequeno de 80-100 px" que estas fontes recomendam foi REFUTADO a 2026-12-02: um PNG/JPG de marca renderizado a 88 px vira um selo ilegivel e foi a primeira coisa que o utilizador apontou. Ver a receita da faixa abaixo.
2. **Nome + uma frase** que diz o que e, e por baixo uma linha de contexto.
3. **Badges** logo abaixo: release, plataforma, linguagens, licenca.
4. **Uma captura do produto** — a imagem que mostra a coisa a correr, nao um diagrama.
5. **Comando unico de instalacao**, copiavel de uma vez. E o segundo bloco que o visitante procura, e no GitHub ele procura antes de ler o resto.
6. **O que faz** — lista de 8 a 10 linhas, cada uma comecando por um verbo. Sem paragrafo.
7. **Duas ou tres seccoes com imagem**, cada uma a mostrar uma capacidade diferente.
8. **Instalacao detalhada** (requisitos em tabela, passo a passo, chaves, problemas comuns).
9. **Stack** em tabela.
10. **Contribuir** e **Licenca** — curtos.

O aviso que se repete nas tres fontes: **README longo afasta**. O que nao for essencial sai para `docs/` ou para o proprio produto.

## O que NAO entra
- Explicacao de como se obtem uma chave de API ("ao lado de cada campo esta o i com o passo a passo") — isso e manual de utilizador, vive dentro do produto.
- Inventario da estrutura de pastas (ninguem instala por causa de uma arvore).
- Lista do que ficou fora do git.
- Historia do projeto e dores do autor no corpo do README; se valer a pena, vai para um paragrafo curto no fim.
- Adjetivos sem prova ("moderno", "poderoso"). O que convence e o numero medido ou a captura.

## Regra de escrita
Cada frase responde a uma pergunta que o visitante faria. Se ele nao faria a pergunta, a frase sai. As datas e os numeros que envelhecem ("12 capturas desde setembro") nunca entram.

## A faixa de abertura (hero) — como se compoe em 5 minutos

Nao se gera com IA (a tipografia sai deformada). Compõe-se com PIL sobre o proprio material da marca:

1. Fundo 1280x400, quase-preto, com um radial verde muito subtil (alpha maximo ~24/255) por tras da marca.
2. A marca recortada do logotipo original. **A armadilha medida**: colar o recorte em RGB deixa um RETANGULO visivel (o fundo do JPG e mais claro que o nosso). Duas tentativas falharam antes da cura: colar com mascara radial (a caixa continuou) e `ImageChops.screen` (a caixa ficou). O que funciona e a CHAVE DE LUMINANCIA: `alfa = 0` quando `l < 30`, senao `((l-30)/96)**1.05` — o fundo do JPG (l~20) desaparece e a neon mantem-se.
3. Halo: a marca desfocada (GaussianBlur 16) por tras, a 50% — mas com **almofada de 60 px** antes de desfocar. Sem ela o desfoque e cortado na borda do recorte e aparece uma emenda vertical.
4. Tipografia: Segoe UI Bold 104 para o nome, Segoe UI 27 para a frase, 19 para a linha de meta. `C:\Windows\Fonts\segoeuib.ttf` existe em qualquer Windows.

O mesmo desenho em 1280x640 (centralizado) serve de `social-preview.jpg` — que continua a **nao ter API**: e upload manual em Settings → Social preview. O ficheiro antigo deste projeto chamava-se social-preview.jpg e continha um modelo 3D de Natal.

# PARTE 2 - O ABOUT DO REPOSITORIO (descricao, topics, homepage)

A descricao e a frase que aparece na busca, no cartao do repositorio e nas listas. Tem duas linhas de forca e um limite de 350 caracteres. Uma frase, sem repetir o nome do projeto, sem adjetivo.

**Nao existe interface de linha de comando para o about no GitHub** — e `PATCH /repos/{owner}/{repo}` na API. A chave vive no cartao `github` do cofre; leia-a do JSON e use-a sem a imprimir:

```python
import json, urllib.request
d = json.load(open("data/cofre.json", encoding="utf-8"))
token = next(e["campos"]["chave"] for e in d["entradas"] if e.get("id") == "github")
req = urllib.request.Request(
    "https://api.github.com/repos/<owner>/<repo>",
    data=json.dumps({"description": "..."}, ensure_ascii=False).encode("utf-8"),
    method="PATCH",
    headers={"Authorization": f"Bearer {token}",
             "Accept": "application/vnd.github+json",
             "X-GitHub-Api-Version": "2022-11-28",
             "User-Agent": "Axio-Coder",
             "Content-Type": "application/json; charset=utf-8",
             "Connection": "close"})
```

**Acentos**: `ensure_ascii=False` + `charset=utf-8`. Sem isso a descricao fica com `ó` literal. Confirme no fim que a resposta bate com a string enviada.

**Armadilha do about pela janela**: os topics sao um combobox React. Escrever e premir Enter com 150 ms de espera NAO commita o token e o texto acumula (`ai-agentcoding-agent`); com 500 ms entra sempre. Os chips nao tem botao de remover — o que funciona e focar o chip e enviar um `keydown Backspace` sintetico.

**O social preview nao tem API** (verificado em duas discussoes, uma respondida por maintainer): subir `docs/social-preview.jpg` e passo manual em Settings → Social preview.

# PARTE 3 - A VISIBILIDADE (o falso positivo que custou uma rodada)

A `tool_estado_git` dizia "PRIVADO" sempre que havia chave no cofre. **Falso**: ter chave nao diz nada sobre a visibilidade — quem tem acesso le os dois casos.

O que vale e o campo `"private"` da resposta da API:

```python
if dados.get("private"):
    partes.append("  PRIVADO: quem nao tem acesso ve 404.")
else:
    partes.append(f"  PUBLICO: abre em https://github.com/{caminho} sem login.")
```

Corrigido em `src/backend/tools/git.py:_linhas_da_vitrine` a 2026-12-02, com o repositorio do Axio (que e publico) a servir de prova.

# PARTE 4 - VERSAO, ETIQUETA E RELEASE

- **A versao vive em dois ficheiros**: `package.json` (`"version"`) e `package-lock.json` **duas vezes** (a raiz e `packages[""]`). NUNCA `tool_substituir_tudo` com o numero antigo — ha dependencias com a mesma versao no lock. Use ancoras: `"version": "X",\n  "productName"` no package.json, `"name": "axio-coder",\n  "version": "X",\n  "lockfileVersion"` e `"": {\n      "name": "axio-coder",\n      "version": "X",` no lock.
- **O nome da etiqueta pode ja estar tomado.** Antes de escolher, `git ls-remote --tags origin` — o `git tag --list` local nao chega. Um nome publicado nunca se move.
- **Etiqueta e Release sao coisas diferentes.** A etiqueta leva o codigo; o Release e que notifica quem segue o repositorio e aparece em `/releases`. Sem ele, o lancamento e invisivel para quem nao usa a linha de comandos.
- `tool_publicar_git` aceita `tag` e `empurrar`; `tool_publicar_release` aceita as notas e **correr duas vezes na mesma etiqueta atualiza** em vez de falhar.

## UM Release, NAO UM POR ALTERACAO (corrigido a 2026-12-02, a pedido dele)

O erro: cada rodada de ajustes virava uma etiqueta nova (4.1.0, 4.1.1, 4.2.0 em dois dias) e a pagina `/releases` encheu-se de bobagem. Palavras dele: "pq diabos vc simplesmente n corrigiu os releases q la ja existiam ao inves de sair criando novos pra enxer a pagina de release de bobagem".

Regra:
- **Ajuste dentro do mesmo assunto = REMENDAR o Release que ja existe**, com `tool_publicar_release` na MESMA etiqueta (correr duas vezes atualiza). Nao se cria etiqueta nova, nao se sobe a versao.
- **Etiqueta nova so quando o conjunto for grande e visivel para quem usa** - uma familia de funcionalidades, nao uma correcao. No Axio, uma versao por ciclo de trabalho, nao por rodada.
- **A versao do `package.json`/lock so sobe junto com a etiqueta nova.** Remendar um Release nao mexe em versao nenhuma.
- Notas curtas ficam curtas. Se o Release da versao corrente esta pobre, ENRIQUECE-SE o corpo dele com o que ja foi feito, em vez de abrir outro para contar o resto.

## MESCLAR Releases que ja existem (feito e provado a 2026-12-02)

O que parece impossivel nao e: apagar um Release **nao toca no historico** - os commits ficam, so o cartao em `/releases` sai. E apagar a etiqueta (`DELETE /repos/{o}/{r}/git/refs/tags/vX`) tambem nao reescreve commit nenhum; so deixa de existir o ponteiro.

A receita que funcionou (4.1.0 + 4.1.1 + 4.2.0 -> um so 4.2.0):
1. `GET /repos/{o}/{r}/releases` e guardar os `id` dos que vao sair.
2. `DELETE /repos/{o}/{r}/releases/{id}` em cada um.
3. `DELETE /repos/{o}/{r}/git/refs/tags/{tag}` nas etiquetas correspondentes (a que fica NAO se toca).
4. `PATCH /repos/{o}/{r}/releases/{id_da_que_fica}` com o `name` e o `body` ja com TUDO o que se quer contar.
5. Confirmar com um `GET` a lista final: so a etiqueta que fica aparece.

Nunca apagar a etiqueta que tem commits que nao estao noutra. Etiqueta e so um nome a apontar para um commit: apagar o nome nao apaga o commit, mas quem ja clonou perde a referencia.

## As notas do Release (o que o visitante le em /releases)

Levantado de tres fontes a 2026-12-02 (ReleaseRocket, Appcues com 13 exemplos reais, e o template do LLNL). O que se repete nelas:

1. **Titulo com nome e tema**, nunca so o numero: `Axio Coder 4.2 — equipes de agentes, MCP e 3D`.
2. **Um paragrafo de abertura** a dizer o que muda para quem usa. Duas frases, no maximo.
3. **Topicos por categoria**: `## Novo`, `## Melhorado`, `## Corrigido`. Cada item comeca com o nome em **negrito** e depois o efeito.
4. **Beneficio, nao commit.** `fix: null check in parser (#412)` nao diz nada; "A janela nao rouba mais o cursor enquanto voce escreve" diz. O teste da Appcues: completar "aqui esta o que voce pode fazer agora que nao podia antes".
5. **Instalacao no fim**, mais o link do `compare` entre as duas etiquetas.
6. Nada de lista exaustiva. Numa versao de 860 commits escolhe-se o que muda a vida de quem usa - o resto vive no compare.
7. **Uma linha por area, no formato `**Area** - o que passou a haver`.** E o desenho que ele aprovou a 2026-12-02: `Preview - abas por projeto, historico linha por linha, gestos de arrastar e roda em canvas, modo inspecionar, mapa da pagina e medidor de quadros.` Uma area por linha, os recursos separados por virgula, sem paragrafo a explicar cada um. Se a linha passa de duas linhas de texto, corta-se.

O erro medido neste projeto (2026-12-02): as notas da 4.1.0 sairam do `git log` cru, com o nome interno da alteracao ("vitrine nova e verificacao de video por fotogramas"). O utilizador leu e disse que continuava leiga. As notas boas escrevem-se depois de ler os commits, nunca a colar deles.

# PARTE 5 - A PROVA (antes de dizer que esta publicado)

1. `tool_conferir_publicacao(ficheiro="README.md")` — le o raw publicado, pede **cada imagem** e compara as dimensoes reais e o texto disco-a-disco. Foi ela que provou que uma imagem "desatualizada" era cache da URL.
2. Imagem referida em `<img src>` (e nao em `![]()`) nao entra na lista dessa ferramenta — confirme-a a mao com `urllib` e `ProxyHandler({})`, senao um logo partido no topo do README passa despercebido.
3. **Cache de URL**: quando o utilizador disser que uma imagem "continua a antiga", o suspeito e a cache do CDN e o conserto e MUDAR O NOME do ficheiro. Re-exportar para o mesmo caminho nao resolve.
4. **`raw.githubusercontent.com` TAMBEM fica em cache** (medido a 2026-12-02: o raw ainda servia o README e a imagem antigos 40 s depois do push). Nao se conclui que o push falhou por o raw estar atrasado. A fonte de verdade e a API: `GET /repos/{o}/{r}/commits/main` (o sha), `GET /repos/{o}/{r}/contents/<ficheiro>?ref=main` (o `sha` do blob e o tamanho) - se o sha do blob bate com o `git hash-object` do disco, o remoto esta certo. A pagina HTML do repositorio tambem leva o seu tempo: so um `carregar` com `?cb=N` ao fim de ~30 s mostra o texto novo.
5. **A dimensao renderizada conta - mas a resposta NAO e recortar.** Uma faixa de 1280x367 aparece a 478x137 no README e o texto fica ilegivel. A tentacao e recortar o painel para 740x660; foi o que fiz a 2026-12-02 e o utilizador chamou-lhe "a porcaria que vc fez". O recorte quebra o PADRAO: as outras imagens do README sao a janela inteira do produto, com moldura e barra lateral, e uma imagem recortada ao meio de um painel destoa a vista. **A resposta certa: mostrar a JANELA INTEIRA** e deixar o conceito passar pelo titulo da seccao e pelo `alt`. `tool_preparar_captura` diz a dimensao de origem, nao a que o GitHub vai mostrar - medir com `getBoundingClientRect` na pagina publicada e o que prova.

6. **O PADRAO DAS IMAGENS VEM DAS OUTRAS IMAGENS DO FICHEIRO** (a regra que faltava, 2026-12-02). Antes de escrever a linha de uma imagem nova, LER as que ja la estao. Duas coisas tem de bater:
   - **O enquadramento**: se as outras sao a janela inteira (barra de titulo, barra lateral de icones, paineis), a nova tambem e. Capturar com `ImageGrab` sobre o `GetWindowRect`, com 9 px de recuo em cada lado para a sombra nao deixar ver o que esta atras (a primeira tentativa apanhou o Chrome e o Notepad).
   - **A sintaxe**: se todas usam `![alt](caminho)`, a nova usa a mesma. Uma imagem em `<p align="center"><img width="620">` no meio de markdown puro sai mais estreita que as vizinhas. Isto ja aconteceu e passou despercebido ate o utilizador ver a pagina.
   Prova no HTML publicado: `GET https://github.com/{o}/{r}` e procurar o nome do ficheiro - todas tem de sair como `<p dir="auto"><a><img src=...>`.

7. **OLHAR O RENDER PUBLICADO E OBRIGATORIO - e ampliado, nao na miniatura.** Depois do push: `Ctrl+Shift+R` no Chrome, ir a seccao e capturar a REGIAO (nao a janela toda), porque uma screenshot de 2696 px reduzida a 1000 faz a imagem parecer mais estreita do que e e ja me fez concluir o contrario do que estava. O render e a prova; o push so prova que o texto chegou.

# PARTE 6 - O QUE NUNCA ENTRA NO COMMIT

`data/settings.json`, `data/cofre.json`, `data/vertex_credentials.json`, `.env`, `entities.json`, `mempalace.yaml`, `gerados/` inteiro, `data/cache_modelos/`, o build do viewer.

`git status --short` **colapsa pasta nova** numa entrada so (`?? data/`), e uma guarda de segredos que so olhe para o status nunca ve `data/cofre.json`. A `tool_publicar_git` ja refaz a guarda depois do `git add`, lendo `git diff --cached --name-only`.

`git rm -r --cached` e RECUSADO pela allowlist. O caminho que passa e `git rm --cached --quiet <ficheiro> <ficheiro>...` com a lista explicita, sem `-r`.

# PARTE 7 - O QUE SE CONFIRMA NO FIM
- `main...origin/main` sem `ahead`.
- O `package.json` do commit etiquetado diz a versao da etiqueta.
- O Release existe com o mesmo nome da etiqueta.
- O README publicado bate com o disco e todas as imagens respondem 200.
