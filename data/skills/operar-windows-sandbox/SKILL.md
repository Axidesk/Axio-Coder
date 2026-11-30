---
name: operar-windows-sandbox
description: "Abre e opera o Windows Sandbox: print da janela, clique por coordenada e a rede sem IP. Usar quando for preciso testar algo num Windows limpo."
author: Axio Coder
---
MEDIDO A 2026-10-04, com o Sandbox aberto no PC do utilizador (janela "Windows Sandbox", hwnd 20842122).

## COMO SE OPERA LA DENTRO (o UIA NAO ve nada)
O `mapa` da janela "Windows Sandbox" devolve so a moldura (minimizar/maximizar/fechar) e 3 "superficies de trabalho" — o desktop de dentro nao expoe um unico controlo. Mas:
- **`tool_operar_janela(acao='print', janela='Windows Sandbox')` MOSTRA o interior**, mesmo com a janela tapada. E o unico caminho para ver o que se passa la dentro.
- **`tool_operar_janela(acao='clicar', ponto='janela:x,y')` age la dentro** — o clique e injetado no session do Sandbox. Conta-se do canto superior esquerdo da janela (a moldura, nao a superficie).
- ARMADILHA MEDIDA: a imagem que me chega esta REDUZIDA (a janela tinha 1536x864 e a imagem veio em ~1080) — ler as coordenadas a olho na imagem que vejo erra o alvo. Use `grelha` no print para acertar, senao o clique cai no vazio (aconteceu: errei por 23px e o clique nao fez nada).
- O botao "Iniciar" da barra de tarefas NAO existe no mapa: para abrir programas la dentro, clique por coordenadas.

## A PORTA 7171 DO SANDBOX E ALCANCAVEL DO HOST
O Sandbox tem IP proprio na gama 172.19.x.x (rede NAT do host). Medido do host: `172.19.53.19:7171` abre em 0,00s enquanto o servidor de la corre. O `127.0.0.1` do host NAO chega la (e outra maquina) — por isso uma sonda do host ao 127.0.0.1 da 10061 "recusada", que nao quer dizer que o servidor esteja parado.

## O NO-IP NAO RESPONDE - NEM DO PROPRIO PC (medido)
`tibiaserv.ddns.net` e `95.92.233.154` dao TIMEOUT de 4s a partir do host, com o servidor a correr. O no-ip so serve para quem vem de FORA; de dentro (e do Sandbox, que sai pelo mesmo NAT) nao volta. Para testar no Sandbox, o cliente tem de apontar a `127.0.0.1` (ou `172.19.53.19`) - e assim que entra. O no-ip so entra na equacao quando o router tiver o encaminhamento da 7171, o que se confirma com o telemovel em dados moveis.
