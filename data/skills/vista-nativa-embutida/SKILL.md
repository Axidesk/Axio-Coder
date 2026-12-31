---
name: vista-nativa-embutida
description: Janela nativa embutida numa app (webview/vista sobreposta de uma pagina de terceiros): nao tocar durante animacao, largura unica para todas as abas, CSS/JS injetado antes dos scripts e o que o Tauri 2 nao deixa fazer. Usar quando a app embutir uma pagina de terceiros numa vista nativa.
---

# Janela nativa embutida

- Janela nativa sobreposta de uma página de terceiros (webview, vista embutida) - regras medidas, corrigidas, e a do phpMyAdmin medida:
- 1.
- Durante uma animação a janela nativa NÃO se toca: cada redimensionamento custa um set_size mais um relayout da página lá dentro, e o efeito cai para 30fps.
- Esconde-se no INÍCIO (ao recolher) e reposiciona-se UMA vez no FIM da transição.
- 2.
- A guarda não se põe por relógio adivinhado: usa-se o evento REAL da transição (transitionrun/transitionend da propriedade que anima - flex-basis, min-width, width), com um relógio só como rede de segurança.
- 3.
- A LARGURA DA VISTA É UMA SÓ PARA TODAS AS ABAS - não há mínimo por aba.
- O mínimo por aba custava espaço em TODAS as abas para servir uma - por isso o campo `larguraMinima` e a classe `vista-larga` deixaram de existir.
- 4.
- PÁGINA DE TERCEIROS ABAIXO DE 768px MUDA DE LAYOUT - e a cura NUNCA é mexer na largura da vista.
- O caminho é injetar CSS/JS na página ANTES de os scripts dela correrem: `WebviewWindowBuilder::initialization_script` no Tauri 2 (roda depois de o objeto global existir e antes de o HTML ser lido), guardado por `window.location`.
- CASO MEDIDO E CORRIGIDO (phpMyAdmin 5.2.1, painel do Tibia74, 2026-10-09): em `js/dist/navigation.js`, `setWidth(pos)` com `$(window).width() <= 768` faz QUALQUER `pos > 0` valer a JANELA INTEIRA (`$('#pma_navigation').width(windowWidth)`, body margin 0, resizer 0) - é o menu lateral que "preenche a janela toda como se fosse celular", e ele volta a encher em toda chamada de setWidth.
- A deteção antiga (`nav < 40px` = colapsada) FALHA neste caso: no estado cheio a nav mede a janela toda, logo o guard nunca dispara.
- O QUE VALE AGORA: medir o conteúdo nós mesmos e escrever a largura - varrer `#pma_navigation_tree a.hover_show_full`, tirar a MAIOR direita do nome em relação à nav e somar 40 (20 do olho `span.navItemControls`, que é `float: right`, mais 15 da barra de rolagem mais folga), com piso de 240.
- É esse wrap que se lê como "o texto pula" ao passar o mouse - quem acende o olho é o hover (`#pma_navigation_tree.highlight` põe `activePointer` no `li`).
- Fechar o menu (largura 0) é do utilizador: não voltar a abrir depois do arranque.
- NUNCA por `localStorage` da própria página: a preferência do servidor (`data-config-navigation-width`) reescreve-a de volta.
- 5.
- O que faz a vista DESLIZAR na troca de aba é a largura ser diferente entre elas: com uma largura só não há flex-basis para animar e a troca sai limpa.
- Se um dia houver duas larguras a sério, a partida é a mesma para ambas.
- 6.
- A JANELA NATIVA NÃO SE PODE ESMAECER.
- O Tauri 2 não expõe set_opacity; no Windows isso exigiria WS_EX_LAYERED mais SetLayeredWindowAttributes na janela do WebView2, com risco real de a página ficar PRETA.
- Consequência prática: o que se anima é o que está POR BAIXO - a janela esconde-se no início da troca e o esmaecer do quadro (opacity do contêiner) cobre o intervalo, com uma mensagem de espera que entra e sai por fade.
- Nunca esconder a nativa ANTES de a espera ter começado a aparecer, senão a área fica vazia de golpe.
