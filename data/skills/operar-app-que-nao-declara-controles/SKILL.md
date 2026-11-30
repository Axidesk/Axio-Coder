---
name: operar-app-que-nao-declara-controles
description: "Opera um programa nativo que nao declara os controlos: mede o que a UI Automation ve e escolhe o caminho (Script-Fu, teclado, coordenadas). Usar quando o mapa da janela vem quase vazio."
author: Axio Coder
---
MEDIDO A 2026-09-17, com uma sessao real de GIMP 2.10.36-1 aberta. Responde a pergunta "o tool_operar_janela opera QUALQUER app do Windows?" - a resposta e: depende de a app declarar os controlos, e MEDE-SE, nao se supoe.

RESULTADO DA MEDICAO: `tool_operar_janela acao='mapa'` no GIMP devolveu 6 elementos, dos quais 4 respondem a gesto:
  [0] MenuItem 'Sistema'   [1] Button 'Minimizar'   [2] Button 'Maximizar'   [3] Button 'Fechar'
Isto e SO A MOLDURA DO WINDOWS (a janela nativa). ZERO controlos do GIMP - nem menu, nem ferramentas, nem paineis.

CONFIRMADO POR DUAS VIAS INDEPENDENTES (nao e falha de uma ferramenta):
 (a) UI Automation: 6 descendentes no total, tipos {TitleBar:1, MenuBar:1, MenuItem:1, Button:3};
 (b) MSAA/IAccessible pelo backend win32 do pywinauto: 0 descendentes, classe 'gdkWindowToplevel'.
O GTK2 desenha tudo numa superficie GDK unica e nao declara nada. A previsao do meu conhecimento interno estava certa - e agora e FACTo medido, nao expectativa.

IMPLICACAO: no GIMP, clicar POR NOME e impossivel. Nao ha alvo por nome porque nao ha nomes. (A caixa da JANELA continua a vir do UIA, porque a moldura e do Windows - logo o clique por coordenada continua possivel.)

MAS O TRABALHO CONTINUA A SER POSSIVEL - pela linguagem do programa, nao pelo clique. Caminho provado:
  gimp-console-2.10.exe -i -b "<script-fu>" -b "(gimp-quit 0)"
Chamado por subprocess com LISTA de argumentos (nunca por shell: as aspas em cmd transformam isto num pesadelo). Correu em ~9s e gravou uma imagem 1000x700 com 11 formas (sol, montanhas, predio com janelas) - logo a imagem foi aberta na sessao de GIMP ja aberta (`gimp-2.10.exe <ficheiro>` abriu uma guia na instancia existente).

ARMADILHAS DO SCRIPT-FU (todas apanhadas na pratica, nenhuma em documentacao):
- `gimp-image-select-polygon` espera 4 args (image, operation, num_segs, segs) - arrays em Script-Fu sao chatos; evitei e compus com rectangulos e elipses.
- O comando para limpar a selecao e `gimp-selection-none`, NAO `gimp-image-select-none` (da "unbound variable").
- `file-png-save` tem 11 args: (RUN-NONINTERACTIVE, image, drawable, filename, raw-filename, compress, bkgd, gama, offs, phys, time).
- `gimp-edit-fill` na 2.10 e (drawable, fill-type) - a imagem passou a ser obtida do drawable, nao do contexto.

LIMITE CONHECIDO: o Python-Fu esta QUEBRADO neste GIMP - o ficheiro .interp aponta para "D:\Jogos e programas\GIMP 2\bin\pythonw.exe", caminho que ja nao existe (a pasta mudou para D:\Programas). So o Script-Fu funciona.

LICAO GERAL (vale para qualquer app futura): "saber clicar" nao e o mesmo que "saber operar". Onde a app se declara, opera-se por NOME (preciso, sem input, com o ecra trancado). Onde nao se declara mas tem linguagem propria, ESCREVE-SE. O pixel e o ultimo recurso, e so serve em tela plana.
ORDEM DE PREFERENCIA na operacao de qualquer app: 1) API/scripting do programa; 2) UIA por nome; 3) Script-Fu/automacao propria; 4) pixel.
