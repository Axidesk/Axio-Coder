---
name: publicar-instagram-em-lote
description: Publica varias imagens no Instagram pela API oficial, com o loop de publicacao sem chamar o LLM. Usar quando for publicar um lote de posts.
author: Axio Coder
---
INVESTIGACAO VERIFICADA (2026-09-28, fonte primaria: developers.facebook.com/docs/instagram-platform/content-publishing), AMPLIADA A 2026-10-01 com as decisoes de arquitetura da rodada do "tray". Nenhum codigo escrito: existe para nao repetir a pesquisa nem a discussao quando o utilizador decidir avancar.

A PERGUNTA QUE ISTO RESPONDE: "consegues correr em loop a gerar e publicar no Instagram, mesmo com o Axio minimizado para o tray, com uma opcao nas configuracoes?". A resposta de arquitetura, que e o que interessa guardar.

=== 1) REGRA CENTRAL - O LOOP NAO CONTEM O MODELO ===
Publicar "uma foto as 9h" nao e um problema de IA, e um cron. Se o ciclo for um agendador a acordar o agente, CADA acordar gasta o contexto inteiro (system prompt + memorias + glossario + trechos, dezenas de milhares de tokens) para executar um passo que uma linha de Python faz de graca. O modelo entra na CRIACAO do conteudo (em lote: 7 legendas de uma vez) e na ANALISE do que rendeu (1x por semana), nunca no caminho critico da publicacao.
COROLARIO (2026-10-01): nem a legenda precisa do agente. Uma chamada DIRETA a API com prompt pequeno (descricao da imagem + tom da marca) custa uma fracao de centimo; pedir a mesma legenda ao agente com o contexto completo custa milhares de vezes mais. O gerador de legendas e um script magro, nao o agente.

=== 2) O QUE A API OFICIAL DA (Content Publishing, conta profissional) ===
- Endpoints: POST /<ig-user-id>/media (cria container e envia a midia) -> GET /<container>?fields=status_code (EXPIRED/ERROR/FINISHED/IN_PROGRESS/PUBLISHED) -> POST /<ig-user-id>/media_publish (publica).
- Hosts: graph.instagram.com (Instagram Login, token Instagram User) ou graph.facebook.com + rupload.facebook.com para video resumivel (Facebook Login, token de Page).
- Permissoes (Instagram Login): instagram_business_basic + instagram_business_content_publish.
- RATE LIMIT: 100 posts publicados por API em 24h (carrossel conta como 1); GET /<ig-user-id>/content_publishing_limit consulta o consumo. Carrossel limitado a 10 itens.
- Formatos: JPEG e o unico de imagem; filtros e shopping tags NAO sao suportados.
- Suporta posts, carrossel, REELS e STORIES, e is_ai_generated=true para autodeclaracao de conteudo de IA.

=== 3) O QUE A API EXIGE E NAO TEMOS (os bloqueios) ===
1. CONTA PROFISSIONAL (Business ou Creator) ligada a uma Pagina do Facebook, mais um app Meta com as permissoes acima e token de longa duracao. O utilizador (rodrigosalomao_arq) tem conta PESSOAL e disse que converte para profissional quando for divulgar - a API nao publica em conta pessoal.
2. MIDIA EM SERVIDOR PUBLICO: a Meta faz cURL ao image_url/video_url, logo a imagem tem de estar acessivel por URL publica no momento da publicacao. Falta o destino publico (bucket: Supabase Storage / Cloudinary / S3) - e a unica peca de infraestrutura em falta.

=== 4) O QUE NAO USAR PARA PUBLICAR ===
Automatizar a interface web do Instagram (o que fazemos com o preview) serve para EU operar ao vivo, nao para publicar sozinho: e fragil (o DOM muda e quebra em silencio), exige app aberta e sessao viva (cookies expiram, o 2FA volta a pedir codigo ao telemovel), e a Meta deteta e penaliza automacao da interface web - com risco de bloqueio da conta. Para um negocio, perder a conta e o custo maior do que qualquer economia.

=== 5) PERSISTENCIA: O TRAY (decidido 2026-10-01) ===
O Axio e app Electron. MEDIDO no codigo: NAO EXISTE TRAY (busca por 'Tray' = 0 ocorrencias). O ponto de intervencao e app.on('window-all-closed') em src/main.js:802, que hoje chama app.quit() - e onde passara a ser "esconde para o tray se a opcao estiver ligada". O caminho do quit A SERIO ja existe e esta completo: app.on('quit') (src/main.js:808) faz taskkill /T /F da arvore do Flask e killProcessOnPort(5000).
ONDE O WORKER TEM DE VIVER: no BACKEND (thread Python), nunca no frontend. MOTIVO: o renderer morre a cada Ctrl+R (que fazemos constantemente); uma thread Python sobrevive ao reload da janela. O tray fica so com duas funcoes: o interruptor e o stay-alive. PRECEDENTE no projeto: agendar_manutencao (src/backend/memory/manutencao.py:251) - thread daemon + lock + fire-and-forget; NAO e um agendador generico, mas e o molde do estilo.
O INTERRUPTOR JA TEM SITIO: #settings-modal (src/frontend/index.html:619) tem uma barra de abas a esquerda e hoje so tem UMA aba ('apis', data-settings-tab em src/frontend/index.html:626). A segunda aba segue o que ja esta construido - nao e UI nova.

O QUE O TRAY PROMETE E O QUE NAO PROMETE (dizer ao utilizador sem adornos): tray = app viva; app viva = PC ligado + app aberta + ninguem a matou. Para "enquanto trabalhamos noutras coisas isto corre por baixo" e perfeito. Para "publica todos os dias as 9h, aconteca o que acontecer" NAO chega - no dia em que o PC estiver desligado nao publica e nao avisa. ASSIMETRIA QUE DECIDE: gerar e pesado e lento (raster, encode de video) - e exatamente o que se quer em segundo plano; publicar sao 3 chamadas HTTP - nao precisa de segundo plano, precisa de um relogio.

=== 6) GERAR CONTEUDO: O MOTOR JA ESTA CA DENTRO (verificado 2026-10-01) ===
IMAGEM: src/backend/geometry/raster.py e um rasterizador de software completo com z-buffer (numba/njit com fallback vetorizado em numpy) que pinta geometria em pixels SEM Chromium e SEM GPU. Com vista.py (camara e vistas) da planta, alçado e perspetiva 3D do proprio modelo parametrico (catalogo do tool_gerar_modelo). Isto e o conteudo unico: "o desenho + a vista" do mesmo modelo, com DXF/IFC/STEP (exportador_ifc.py, exportador_step.py) como material de carrossel.
VIDEO: ffmpeg-python ja esta nas dependencias e as vistas dao os angulos - um modelo a rodar 360 (turntable) vira Reel. PLANO, NAO FACTO: nunca foi feito neste projeto.
CAPTURAS DE ECRAN do proprio Axio: tool_capturar_print.
O QUE NAO SE GERA: fotografia, pessoas, design grafico generico - nao ha modelo de imagem no projeto. O conteudo e ARQUITETURA; assumir isso vale mais do que prometer cartazes.

=== 7) DESENHO PROPOSTO (3 pecas, por esta ordem) ===
(A) GERADOR de conteudo (render + video + legenda em lote) - e o que da valor e o que o tray corre melhor;
(B) PUBLICADOR deterministico - ficheiro PLANEADO, AINDA NAO EXISTE: src/backend/services/publicador.py (a pasta services/ tem hoje busca_texto, cache_modelos, diff, etiquetas, file_service, file_watcher, imagem, notas, persistencia, process_manager, session, settings, sugestoes, traducao - publicador.py NAO esta la). Drena a fila pela API, com retry e respeito ao limite de 100/24h;
(C) RELOGIO - quem acorda o publicador. Decisao recomendada: COMECAR PELO TRAY (simples, honesto, cobre o descrito); passar a cron cloud (funcao + cron Supabase/Firebase) so no dia em que "publica mesmo com o PC desligado" virar promessa a serio. Alternativa intermedia: Agendador de Tarefas do Windows a chamar script do projeto (gratis, exige PC ligado).

DOIS CUIDADOS DE ENGENHARIA (ditados nesta rodada): (a) FILA IDEMPOTENTE - marcar o estado ANTES de publicar, senao um crash a meio com retry cego gera post duplicado na conta; (b) WORKER SEM SUPERVISAO MORRE CALADO - log em ficheiro + estado da fila visivel na interface.

=== 8) LIMITE ABSOLUTO (a unica pergunta cuja resposta nao esta no codigo) ===
Publicar no Instagram nao e o que faz dinheiro: e LOGISTICA. O publicador garante "saiu no horario, sem falhas"; o que vende e o modelo e o desenho. Se o conteudo for bom, o limite de 100 posts/24h sobra; se for fraco, nenhuma automacao salva. A automaÃ§Ã£o serve o material, nao o substitui.
