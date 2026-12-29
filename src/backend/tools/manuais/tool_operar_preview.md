Age numa pagina do Axio com eventos a serio, nao simulados por JavaScript - no preview (por omissao) ou, com 'tela'='janela', na propria interface do Axio, com a mesma mecanica e o mesmo relato de efeito. O clique e um evento de rato do Chromium e o texto entra pelo caminho de insercao do browser, por isso funciona com React, Vue e ouvintes nativos. Use tool_observar_preview primeiro para saber ONDE esta o elemento (la, acao='mapa' devolve o indice da pagina inteira de uma so vez). acao='clicar' (por 'seletor' ou pelo 'ponto' x,y), 'escrever' (texto num campo; limpar=true substitui o que la esta e, sem 'texto', esvazia-o), 'teclar' (Enter, Tab, Escape, setas), 'roteiro' (a lista dos gestos que ja sabe de antemao, numa so chamada - e a via rapida: dez gestos seguidos custam uma chamada em vez de dez, e para no primeiro que falhar), 'carregar' (abre um endereco ou um ficheiro no preview), 'recarregar' (recarrega a pagina IGNORANDO a cache, para ver codigo recem-editado sem testar uma versao velha), 'mostrar' (traz a janela do preview para a frente, para o utilizador ver o que esta a ser feito) e 'ficheiro' (poe um ficheiro do disco num campo de ficheiro da pagina - envio de imagem, anexo - SEM abrir a janela do Windows: o campo recebe o ficheiro e o evento de mudanca, e a pagina reage como se o utilizador o tivesse escolhido). 'arrastar' cobre o gesto que um canvas exige e que um clique nao substitui: press no primeiro ponto, movimentos e release no ultimo, com o botao premido todo o caminho (desenhar, panoramizar, arrastar um objeto); 'roda' e a roda do rato por cima de um ponto (o zoom de um mapa ou de um desenho). 'clicar', 'escrever', 'teclar', 'arrastar' e 'roda' devolvem ja o EFEITO do gesto - se a pagina mudou, se o campo guardou mesmo o texto e os erros ou pedidos falhados que ele causou - por isso nao precisa de uma segunda chamada so para saber o que aconteceu.

=== ABAS DO PREVIEW: aba_listar / aba_escolher / aba_fechar (2026-12-21) ===

O preview do Axio tem varias abas e a ferramenta age na ATIVA. Agora as abas operam-se
por acao propria, sem mapa e sem clique na barra de abas:

  tool_operar_preview(acao='aba_listar')                      -> lista as abas (nome :: url)
  tool_operar_preview(acao='aba_escolher', alvo='itch')       -> ativa a aba (id, nome ou parte da url)
  tool_operar_preview(acao='aba_fechar', alvo='itch')         -> fecha a aba (alvo vazio = fecha a ativa)

Estas acoes falam com o renderer da janela (window.__axioAbas: listar/escolher/fechar).
Se um MCP ou outro workspace abriu outra aba, use aba_escolher em UMA chamada para voltar
a aba certa. Alternativa por clique (quando a barra estiver visivel): tela='janela',
'.preview-tab:nth-child(2)', '.preview-tab-ativa .preview-tab-x' (fechar), '#preview-nova'.

=== ABAS ANONIMAS E ABAS FIXADAS (2026-12-29) ===

A lista (aba_listar e o resumo ABAS DO PREVIEW) marca cada aba: [fixada] e [anonima].

ABA ANONIMA: o utilizador abre pelo botao direito na barra de abas do preview (ou numa
aba) -> 'Abrir aba anônima'. Nasce zerada (particao propria persist:axio-anon-<id>, sem
cache/cookies), com o nome 'Anônima' e o icone incognito; mantem o cache enquanto existir
(inclusive fechando e reabrindo o Axio). Fechar a aba apaga a particao de vez. E do
utilizador: NAO feche a aba anonima nem carregue nela sem ele pedir (o carregar de URL
nao reutiliza a anonima: usa uma aba normal do mesmo site).

ABAS FIXADAS NA BARRA: mostram SO o favicon da pagina (16 px, sem nome, sem pino e sem
x - fechar e pelo botao direito > 'Fechar aba'). Se a barra mostra um icone sem nome, e
uma aba fixada dessas - chame aba_escolher pelo URL ou use aba_listar, que ela aparece
com o nome e [fixada].

=== CLIQUE REAL + FALLBACK POR JS (2026-12-21) ===

O clique e o evento de rato do Chromium (funciona com React). Quando o alvo nao reage ao
clique real (pagina de SPA que ignora o evento sintetico, botao tapado por outro elemento),
a ferramenta tenta automaticamente um click por JS no proprio elemento (pointerdown,
mousedown, pointerup, mouseup e el.click()) e relata 'via: js' no efeito. Nao precisa de
contornar a mao com avaliar js - so se o fallback tambem nao tiver efeito.

=== acao='ficheiro' QUANDO A PAGINA TEM VARIOS input[type=file] (2026-12-29) ===

Sem 'seletor', a ferramenta NAO pega no primeiro input da pagina: pontua todos os que casam
e escolhe o melhor - dentro de uma caixa de dialogo ([role=dialog]/dialog/[aria-modal]),
com accept a casar com a extensao do ficheiro, visivel. Se a pagina abriu o escolhedor do
Windows (o dialogo de "Adicionar ficheiros..." foi clicado), o ficheiro vai direto nesse
campo (backendNodeId). A resposta diz qual campo foi escolhido: "indice X de N; em caixa de
dialogo, accept='...', visivel". Quando a pagina tem mais do que um campo e o escolhido nao
foi o certo, passe 'seletor' (o #id, uma classe ou o accept, ex.: 'input[type=file][accept*="video"]').

=== SELETOR: CSS PURO, ID REPETIDO E ALVO FORA DO ECRA (MEDIDO 29/12) ===

- O 'seletor' e CSS puro (document.querySelectorAll): ':has-text(...)' e os seletores estilo
  Playwright NAO existem (dao 'seletor invalido'). Use so CSS.
- Se o seletor casa VARIOS elementos (ex.: o YouTube Studio tem 2 '#close-button', o 1.o
  escondido num template), a ferramenta escolhe o primeiro PINTADO (com caixa); se nenhum
  estiver pintado, da o erro 'nao esta pintado'. Para escolher um em concreto, ponha um id
  temporario pelo avaliar js
  (Array.from(document.querySelectorAll(...)).find(e => e.offsetParent !== null && ...).id = 'axio-x')
  e clique por '#axio-x'.
- Se o elemento esta FORA DO ECRA (ex.: os paineis a direita do TikTok Studio, x maior que a
  largura da janela), o clicar faz scrollIntoView e volta a medir antes de clicar. Se o
  scrollIntoView nao o trouxer (scroll interno da propria pagina), clique por JS: avaliar com
  el.click().
- 'mostrar mais', 'Avancar', etc. que estao abaixo da dobra: o clicar nao desliza o viewport
  sozinho; se vier 'cai fora da area visivel', faca scrollIntoView({block:'center'}) num
  avaliar antes de clicar.

=== PRINT DE VISTA ESCONDIDA (2026-12-21) ===

Quando a vista do preview esta escondida (outra area/vista a frente), o canvas nao pinta e
o print sairia preto. A ferramenta mostra a vista durante a captura e volta a esconde-la
(nota no relato). O estado do preview diz 'vista ESCONDIDA' quando e o caso.

=== O QUE CADA PARAMETRO MEDE, POR QUE, E O QUE JA FOI MEDIDO ===
(a descricao curta de cada um, no esquema, diz o efeito e o formato; a prova e as armadilhas ficam aqui)

'acao' - 'clicar', 'escrever', 'teclar', 'arrastar' (traco continuo do rato entre pontos - desenhar, panoramizar, puxar um objeto), 'roda' (roda do rato por cima de um ponto: o zoom de um mapa ou de um desenho), 'roteiro' (varios gestos numa so chamada), 'carregar' (abrir endereco ou ficheiro), 'recarregar' (recarregar ignorando a cache), 'mostrar' (trazer o preview para a frente) ou 'ficheiro' (colocar um ficheiro do disco num campo de ficheiro da pagina, sem abrir a janela do Windows).

'seletor' - Seletor CSS do alvo a clicar ou do campo onde escrever. Prefira-o ao 'ponto': o alvo e recalculado no instante do gesto, mesmo que a pagina se tenha mexido, e o estado dele (classes e tamanho do valor) entra no relato do efeito.

'ponto' - Em 'clicar' e 'roda': 'x,y' em pixeis da janela do preview, como devolvido por tool_observar_preview. Em 'arrastar': o caminho do traco, com dois ou mais pontos separados por espaco ('x1,y1 x2,y2 ...'), o mesmo formato da ferramenta das janelas nativas.

'humano' - Em 'arrastar' com DOIS pontos: em vez da reta instantanea, o traco e gerado do lado da janela com aceleracao (ease-out), tremor vertical de ~2 px, um excesso de 1,4 px no fim com a correcao de volta e pausas aleatorias de 6 a 26 ms entre eventos - 42 a 45 movimentos. Medido: o ultimo ponto cai exatamente no alvo. E o que um slider de captcha exige, porque uma reta com todos os eventos no mesmo instante e recusada pela analise de comportamento. Com mais de dois pontos, o caminho dado e respeitado tal e qual e 'humano' so acrescenta as pausas.

'alvo' - Em 'carregar': o endereco (localhost:5000, http://..., uma letra de unidade ou um caminho a partir da raiz do projeto). Em 'ficheiro': o caminho do ficheiro a colocar no campo de ficheiro da pagina (relativo a raiz do projeto, ou absoluto).

'texto' - Em 'escrever': o texto a inserir no campo. Em 'roda': quantos pixeis rolar (negativo aproxima, positivo afasta; por omissao -240).

'limpar' - Em 'escrever': true substitui o que ja esta no campo (seleciona tudo antes de inserir); sem 'texto', esvazia o campo.

'tecla' - Em 'teclar': a tecla a premir (Enter, Tab, Escape, Backspace, Delete, Space, Home, End, PageUp, PageDown, ArrowUp, ArrowDown, ArrowLeft, ArrowRight).

'passos' - Em 'roteiro': os gestos, na ordem. DOIS formatos, os dois validos: (a) lista JSON, cada gesto um objeto - [{"acao":"clicar","seletor":"#btn-x"},{"acao":"escrever","seletor":"#campo","texto":"oi","limpar":true},{"acao":"teclar","tecla":"Enter"}]; (b) um gesto POR LINHA, com o alvo a seguir a acao - 'clicar #btn-x', 'escrever #campo | oi', 'teclar Enter', 'esperar 500', 'recarregar'. Vale a acao 'esperar' com os milissegundos. Corre tudo numa so chamada e para no primeiro gesto que falhar. Cada passo aceita tambem 'espera' em milissegundos (ate 5000), aguardada ANTES do gesto: use quando o passo anterior abre ou fecha algo com animacao, para o gesto seguinte agir na pagina ja parada.

'largura' - LARGURA EM PIXEIS em que a pagina e disposta antes do gesto (emulacao de viewport pelo CDP): use 390 para agir e medir como num telemovel. Sem isto, a largura real da janela. Vale em 'clicar', 'escrever', 'teclar', 'arrastar' e 'roda'; a emulacao e desfeita no fim do pedido.

'altura' - Altura em pixeis da emulacao de viewport (por omissao 844, a de um telefone). So tem efeito com 'largura'.

'mobile' - Com 'largura': true emula um TELEMOVEL a serio (respeita o viewport meta); false (por omissao) forca a disposicao exatamente na largura pedida.

'repetir' - Em 'clicar': por omissao UM gesto e UM evento - se nada mudar, a ferramenta espera de novo e diz que nao mudou, sem repetir o clique (um botao que grava nao pode ser disparado duas vezes as escuras). Com repetir=true, e disparado uma segunda vez quando a primeira nao provocou mudanca observavel - use so quando souber que o botao nao grava nada.

'manter' - Em 'teclar': true prime a tecla e DEIXA-A PREMIDA (manda o keydown e nao o keyup). E o unico caminho para testar o controlo de um jogo ou de um canvas, que le a tecla enquanto ela esta em baixo: manter=true, medir o efeito, e depois acao='largar' com a mesma tecla.

'tela' - ONDE agir: 'preview' (a pagina aberta no visualizador, por omissao) ou 'janela' (a propria interface do Axio - o mesmo clique, texto, teclas e roteiro, mas no Chromium que desenha a aplicacao). Use 'janela' para exercitar a interface do proprio Axio, com o mesmo relato de efeito.