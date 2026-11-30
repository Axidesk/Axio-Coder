---
name: dom-falso-no-harness-js
description: Monta um DOM falso para provar JavaScript de browser sem stub manual (criarDomFalso no tool_executar_js). Usar ao testar codigo de interface que toca document/window.
author: Axio Coder
---
2026-09-16, corrigido a 2026-09-20 (o caminho do ficheiro) e AMPLIADO A 2026-10-16 (o que faltava e falhava em silencio). O cabecalho do tool_executar_js injeta criarDomFalso() e os auxiliares de leitura do disco. Vive em src/backend/tools/harness.py (constantes _CABECALHO_JS e _DOM_FALSO_JS, concatenadas por _snippet_js) - NAO em tools/process.py.

O criarDomFalso resolve em codigo as cinco armadilhas que ja obrigaram a reescrever harness a mao: (1) insertBefore/appendChild SOLTAM o no do pai; (2) className e classList sao a MESMA fonte; (3) classList.toggle respeita o 2o argumento (forca); (4) getBoundingClientRect e CALCULADO a cada pedido a partir de offset*/dom.medir; (5) dispatchEvent propaga captura->alvo->bolha com o target no elemento fundo, e um erro dentro do listener NAO e engolido. Faz tambem parse E serializacao de innerHTML (ida e volta), seletores com descendente, > e :not(), dataset ligado a data-*, style ligado ao getComputedStyle (com as variaveis de tema passadas em {css:{...}}), scrollTop limitado ao conteudo, localStorage e uma fila de rAF que so corre a pedido. NAO tem TreeWalker/NodeFilter nem MutationObserver; replaceWith/before/after existem desde 2026-09-20.

## O QUE FALTAVA NO DOM FALSO (achado a 2026-10-16, ao testar o painel do Tibia74)
Tres pecas de web API que o codigo real usa, todas a falhar em SILENCIO (o erro aparecia longe da causa, dentro do catch da funcao testada):
1. `CSS.escape` NAO existia -> qualquer `querySelector('.x[data-y="' + CSS.escape(k) + '"]')` rebentava com ReferenceError. Agora ha um `CSS.escape` a serio (algoritmo do CSSOM: digito no inicio vira '\3x ', caracteres especiais '\x', controlo '\x ' hexadecimal) e um `CSS.supports` que responde false.
2. O `outerHTML` nao mostrava os `data-*` (vivem em `_dados`, e o serializador so lia `_atributos`). Passou a emitir os `_dados` como data-*.
3. O `__domAnalisar` dividia o seletor por ESPACOS sem respeitar `[...]`: `[data-grupo="Bans e avisos"]` era partido em tres pedacos e NENHUM casava - e o `[data-grupo]` sem valor continuava a funcionar, o que tornava o defeito invisivel. Passou a usar o `__domDividir`, que respeita o nivel de [] e ().
PROVA (harness do DISCO, por _correr_trecho num processo novo): CSS.escape('Bans e avisos') = 'Bans\ e\ avisos'; CSS.escape('4') = '\34 '; `[data-grupo="Bans e avisos"]` acha o grupo; `[data-grupo="\34 "]` acha o grupo '4'; o outerHTML mostra o data-*; o dataset le o que veio do markup.
LICAO DE METODO: as tres so apareceram ao correr codigo REAL do painel (index.html a serio + modulos do disco), nunca num caso de teste inventado.

## API
dom.el(tag,{id,class,texto,html,style,dataset,attrs},...filhos), dom.porId/sel/selTodos, dom.medir(el,{...}), dom.estilo(el,{...}), dom.disparar(tipo,alvo,props) (cria E entrega - aceita as duas ordens de argumentos desde 2026-09-20), dom.evento(...) (so cria), dom.serializar(el) / el.outerHTML, dom.agora(), await dom.aguardar(), dom.remover(). Nomes dos auxiliares: criarDomFalso, funcaoDoDisco, funcoesDoDisco, declaracoesDoDisco (RECUSA declaracoes de varias linhas - para mapas de dados, declara-os no proprio teste), funcaoMudou, gitDoDisco, importarProjeto.

## LEITURA DA FUNCAO REAL DO DISCO
O cabecalho traz funcaoDoDisco(rel, nome) e funcoesDoDisco(rel, ...nomes), que devolvem o corpo EXATO da funcao (com o `async` a frente quando existe). Usar new Function('DEP1','DEP2', funcoesDoDisco(...) + 'return {a,b};')(dep1,dep2) - um eval nao serve: no modo estrito cada eval cria o seu proprio escopo. ATENCAO ao padrao ARMAZEM: `new Function(..., corpo + return f)` devolve SEMPRE a FABRICA - e preciso chamar a fabrica primeiro e so depois usar o resultado (esquecer o segundo passo faz o teste "passar" sem nunca correr a funcao). As CONSTANTES de topo que a funcao le (NIVEIS, HORAS...) passam-se como PARAMETROS do new Function.

## ARMADILHA DE VERIFICACAO
Provar uma alteracao ao harness com o proprio tool_executar_js NAO funciona enquanto o Flask nao reiniciar: o processo em execucao injeta o cabecalho antigo, e o sintoma e um `ReferenceError` de um auxiliar que parece bug do harness. VIA RAPIDA (provada a 2026-10-16): num tool_executar_python, `from src.backend.tools import harness` e `harness._correr_trecho("javascript", codigo, timeout, rotulo)` - o processo novo le o harness do DISCO, corre o node e devolve o relato ja formatado: string, NAO tupla (chaves de _correr_trecho: "python", "javascript", "php").

## OUTRA ARMADILHA DO CABECALHO
O _CABECALHO_JS e uma string NORMAL do Python (nao raw): um escape de quebra de linha escrito dentro dele vira uma quebra REAL no .mjs e parte TODOS os tool_executar_js, com um SyntaxError a apontar para uma linha do temporario que ninguem escreveu. Regra: dentro do cabecalho, nunca escrever escapes que o Python interpreta.
