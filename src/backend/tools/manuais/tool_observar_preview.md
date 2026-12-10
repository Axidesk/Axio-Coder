Olha para uma pagina do Axio e devolve o que ela diz de si propria, sem depender dos olhos do utilizador e sem capturar o ecra. O alvo e o preview (por omissao) ou a PROPRIA JANELA do Axio, com 'tela'='janela' - e nessa que se mede a fluidez dos efeitos (acao='quadros', devolve fps, mediana, p95 e quantos quadros passaram dos 32 ms) e se le a consola de JS da interface. acao='mapa' e o INDICE DA PAGINA: devolve de uma so vez todos os botoes, ligacoes e campos ao alcance de um gesto, com o seletor, o que dizem e a coordenada - comece por aqui, em vez de perguntar elemento a elemento; 'estado' diz o que esta carregado; 'consola' devolve os erros e avisos da pagina com ficheiro e linha (e a primeira coisa a ver quando um botao nao responde); 'rede' devolve os pedidos que falharam (404/500/ligacao recusada, com a URL e o tipo) - e o que explica uma pagina que aparece sem estilo ou sem os scripts; 'elemento' localiza um botao/campo por seletor CSS ou pelo texto visivel e devolve a coordenada exata, se esta pintado e se esta dentro da janela; 'avaliar' corre uma expressao JavaScript na pagina e devolve o resultado - com 'durante' devolve a SERIE de amostras desse valor ao longo do tempo, que e como se ve uma transicao ou um carregamento a acontecer; 'estilo' devolve o RAI-X DO DESENHO - medidas, cores, arredondamentos, fontes e transicoes ja computados pelo browser - de um elemento (com o pai e os filhos) ou da pagina inteira (os blocos com mais area e os tokens por frequencia), e e o caminho para replicar um layout noutra pagina sem ler o HTML e o CSS a mao; 'canvas' le o QUADRO de um canvas (2D ou WebGL) pixel a pixel e devolve-o em NUMEROS e em grelha de luz, mais uma miniatura - e o unico caminho para julgar o que esta desenhado num canvas, onde o DOM nao chega (holograma, jogo, grafico, WebGL), e forca a leitura dentro de um frame para nao trazer o buffer ja descartado; 'print' entrega uma imagem da regiao pedida (do seletor ou de um retangulo x,y,largura,altura). PREFIRA 'mapa', 'elemento' e 'consola' ao 'print': o DOM responde com precisao e a imagem serve para confirmar. NAO confundir com tool_capturar_print, que tira um print do ecra do sistema e nao sabe nada do DOM.

=== O MAPA JA TRAZ OS CAMPOS DO FORMULARIO (medido a 2026-12-10) ===

acao='mapa' devolve, alem dos botoes, um bloco CAMPOS DO FORMULARIO com name, tipo,
valor, obrigatorio, desabilitado e se esta pintado/na janela - para cada input, select
e textarea. E inclui os DOIS casos que o indice de gestos descarta: campos SEM rotulo
visivel e campos FORA da janela (abaixo da dobra). Sao exactamente esses que fazem um
botao de enviar parecer morto, porque o navegador recusa o envio enquanto um campo
required estiver vazio e ninguem o ve.

No fim da lista vem a linha:

  OBRIGATORIOS VAZIOS QUE BLOQUEIAM O ENVIO: <nomes> - preencha-os primeiro; sem eles
  o botao de enviar nao reage e parece morto.

Se essa linha aparecer, NAO ha mais nada a investigar: preencha os campos e clique.
Caso real (2026-12-09, itch.io): o agente clicou 3 vezes num botao que nao reagia,
concluiu "botao morto", e a causa era um campo `full_name` obrigatorio, sem rotulo e
abaixo da dobra.

REGRA DE CUSTO: para um formulario, o caminho barato e mapa (1 chamada) + roteiro de
escritas (1 chamada). A rodada que ignorou o mapa gastou 56 'avaliar' com 20 mil
caracteres de JS escrito a mao para descobrir o que o mapa ja dizia.

=== O QUE CADA PARAMETRO MEDE, POR QUE, E O QUE JA FOI MEDIDO ===
(a descricao curta de cada um, no esquema, diz o efeito e o formato; a prova e as armadilhas ficam aqui)

'acao' - 'mapa' (indice de tudo o que responde a um gesto, com rotulo e coordenada - comece por aqui), 'estado' (o que esta carregado, e o ambiente: crossOriginIsolated e SharedArrayBuffer), 'consola' (erros e avisos da pagina), 'rede' (pedidos que falharam: 404, 500, ligacao recusada), 'elemento' (localizar por seletor ou texto), 'avaliar' (correr JS na pagina; com 'durante' devolve a serie de amostras ao longo do tempo), 'estilo' (o desenho de um elemento ou da pagina: medidas, cores, fontes, transicoes - para replicar um layout), 'canvas' (o quadro de um canvas em numeros e grelha de luz: a unica forma de julgar o que esta desenhado onde o DOM nao chega - 2D ou WebGL, com a vista a frente ou escondida), 'cena3d' (o retrato de uma cena three.js/WebGL em numeros: draw calls do renderer, triangulos, drawRange e atributos de cada malha, caixa, camera e crossOriginIsolated - e o caminho para diagnosticar uma tela preta sem tentativa e erro), 'print' (imagem de uma regiao).

'seletor' - Seletor CSS do alvo ('#btn-send', '.editor-tab'). Em 'elemento' devolve todos os que casam; em 'print' recorta a imagem ao primeiro; em 'estilo' devolve o desenho dele (com o pai e os filhos) - vazio devolve o desenho da pagina inteira; em 'canvas' escolhe o canvas (vazio le o maior da pagina).

'seletores' - VARIOS seletores numa so chamada, um por linha, em 'estilo' e 'elemento': devolve um bloco por alvo em vez de uma chamada por elemento - o caminho para medir uma lista de pecas (as linhas de uma tabela, os campos de um formulario) sem gastar uma chamada por peca. Ignorado nas outras acoes.

'texto' - Em 'elemento': o que esta escrito no elemento (texto visivel, value, aria-label, placeholder ou title). Alternativa ao seletor quando nao conhece a estrutura da pagina.

'regiao' - Em 'print': retangulo 'x,y,largura,altura' em pixeis da janela do preview. Vazio imprime a janela inteira. Regioes pequenas chegam nitidas ao modelo.

'grelha' - Em 'canvas': colunas da grelha de luz (padrao 48, teto 160). O numero de linhas sai da proporcao do canvas; 48x26 chega para ver onde esta a luz e onde esta o vazio.

'js' - Em 'avaliar': a expressao JavaScript a correr na pagina. Use 'document.querySelectorAll(...).length' ou 'document.title' para perguntas curtas. Com 'durante', tem de ser uma EXPRESSAO cujo valor se amostra (ex: 'document.querySelector(".x").getBoundingClientRect().height').

'durante' - Em 'avaliar': amostra o valor de 'js' ao longo deste tempo, em ms (0 = uma leitura unica, o normal). E o caminho para VER O QUE SE MEXE: uma transicao a acontecer, um carregamento a subir, um contador a avancar - 800 a 3000 apanha qualquer um. Teto de 8000.

'intervalo' - Em 'avaliar' com 'durante': ms entre amostras (padrao 50, minimo 10). 40 e o suficiente para uma transicao de 0.4s sair com 8 a 10 pontos.

'nivel' - Em 'consola' e 'rede': filtra por 'erro', 'aviso', 'log' ou 'depuracao'. Vazio devolve tudo.

'limite' - Maximo de elementos a listar em 'elemento' (padrao 20) e em 'mapa' (padrao 120). Aumente se a pagina for densa e faltarem botoes no retorno.

'tela' - ONDE olhar: 'preview' (a pagina aberta no visualizador, por omissao) ou 'janela' (a propria interface do Axio - o mesmo mapa, consola, JS, estilo e print, mas no Chromium que desenha a aplicacao). Use 'janela' para medir a fluidez dos efeitos, ler os erros de JS do proprio Axio ou conferir um elemento do ecra.

'largura' - LARGURA EM PIXEIS em que a pagina e disposta antes de medir (emulacao de viewport pelo CDP) - e o caminho para provar o CSS de telemovel: 390 para um telefone moderno, 360 para um pequeno, 768 para um tablet. Sem isto mede-se a largura real da janela. Vale em 'elemento', 'mapa', 'estilo', 'avaliar', 'canvas', 'quadros', 'print' e nos gestos. A medicao e desfeita no fim do pedido (a janela volta ao tamanho normal).

'altura' - Altura em pixeis da emulacao de viewport (por omissao 844, a de um telefone). So tem efeito com 'largura'.

'mobile' - Com 'largura': true emula um TELEMOVEL a serio (respeita o viewport meta da pagina - uma pagina sem meta fica com 980 px de layout, como num telefone). false (por omissao) forca a disposicao exatamente na largura pedida, que e o que faz disparar as media queries.

'espera' - Em 'avaliar': milissegundos a aguardar ANTES de correr a expressao (ate 10000). Use quando a pagina acabou de ser carregada ou de reagir a um clique e o elemento ainda nao existe.

'tempo' - Em 'avaliar': segundos de paciencia antes de desistir (por omissao 8, teto 45). Suba-o para uma expressao que percorre uma pagina grande ou espera pedidos; quando estoura, a resposta diz o que a pagina estava a fazer, em vez de culpar um leitor que nao existe.