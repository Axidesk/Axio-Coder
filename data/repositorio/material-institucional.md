# Material institucional do Axio Coder

Capturas e gravações da interface. Os originais grandes vivem fora do repositório, em
`D:/Dropbox/2 - Startup/CODER/outros/INSTITUCIONAL`; aqui ficam só as cópias que a página do
GitHub publica. O código do projeto vive em `../../coder`.

As descrições de cada vídeo foram confirmadas por fotograma — não pelo nome do ficheiro.

## O que está publicado hoje (agosto/2026 — versão 4.2)

| Ficheiro | O que mostra | Onde aparece |
|---|---|---|
| `hero.jpg` | Faixa de abertura 1280x400: a marca em neon sobre fundo escuro, o nome e a frase | topo do README |
| `site.jpg` | O AURORA, site cinematográfico de scroll, a correr no preview embutido | secção do site |
| `blender.jpg` | A cena do Blender aberta, com o agente a conduzir o programa | secção de programas nativos |
| `historico-tarefas.jpg` | O painel das tarefas do histórico, com os arquivos e ferramentas de cada rodada | secção do histórico |
| `raciocinio.jpg` | O raciocínio do agente com o log da sessão ao lado | secção do raciocínio |
| `social-preview.jpg` | Cartão de partilha 1280x640 | upload manual em Settings → Social preview |
| `axidesk-logo.jpg` | Monograma AD com a palavra AXIDESK, 1408x640 | fonte da faixa e do avatar |
| `axidesk-avatar.png` | Ícone quadrado 512x512 | avatar do perfil |

**Regra de tamanho.** Uma imagem que vai aparecer no README é composta para a largura em que é
mostrada, não guardada no tamanho do ecrã. Uma faixa de 1280 px aparece a ~480 px na página: um
painel de 1920 px inteiro fica com o texto a 4 px e não se lê. Foi o que aconteceu ao primeiro
`historico-tarefas.jpg`, refeito a 740x660 para o nome das tarefas se ler.

`hero.jpg` e `social-preview.jpg` são compostos com PIL sobre a marca real — nunca gerados por IA,
que deforma tipografia.

## O que saiu (limpeza de 2026-12-02)

Treze capturas de setembro saíram: a interface que mostravam já não existe, e publicá-las seria
mostrar um produto que não é este. `config.jpg`, `gimp.jpg`, `historico.jpg`,
`informacoes-do-projeto.jpg`, `modelo-ifc.jpg`, `navegador-no-preview-inspecionar.jpg`,
`notas.jpg`, `painel-de-git.jpg`, `paint-foguete.jpg`, `plano-visual.jpg`, `plano.jpg`,
`terminal-cards.jpg` e `visualizador-ifc.jpg` continuam recuperáveis na lixeira do Axio e os
originais seguem intactos na pasta institucional.

## Os vídeos

Ficam só fora do repositório, em `outros/INSTITUCIONAL`. O README aceita vídeo por upload (arrastar
para o editor no site), mas o limite do plano gratuito é 10 MB.

| Ficheiro | Duração | Tamanho | O que mostra |
|---|---|---|---|
| `refatorando modulo js com 5k de linhas.mp4` | 2,0 min | 103,3 MB | O Monaco com um módulo grande aberto, o log da sessão e o painel das ferramentas |
| `refatorando v2.mp4` | 3,3 min | 166,7 MB | O relatório final da divisão do `renderer.js` |
| `interagindo com preview.mp4` | 7,0 min | 152,2 MB | O preview a servir uma página local, com o agente a operá-la |
| `visualizadores de ifc etc.mp4` | 0,9 min | 31,0 MB | O visualizador com abas: IFC, DXF, XLSX, DOCX, PPTX e PNG |
| `foguete paint.mp4` | 2,3 min | 56,6 MB | O agente a desenhar no Paint por coordenadas |
| `mexendo no paint.mp4` | 1,3 min | 26,5 MB | Círculo e traços no Paint, com as armadilhas no raciocínio |
| `criando desenho gimp.mp4` | 1,9 min | 65,2 MB | Uma cena montada no GIMP por script, conferida por leitura da imagem |
| `configurando git.mp4` | 10,8 min | 1009,0 MB | A configuração da vitrine do repositório no GitHub |

## As lições que continuam valendo

**Nunca aparar uma captura.** O `backup git.jpg` foi aparado a 1200 px de altura porque a metade de
baixo «parecia vazia»; a metade não era fundo morto, era a janela com os divisores das colunas. Uma
captura do README não se apara.

**Cache de URL.** Quando uma imagem publicada «continua a antiga», o ficheiro publicado pode estar
certo e ser o endereço que guarda a versão velha. O remédio é mudar o nome do ficheiro — um endereço
novo não tem versão antiga para devolver.

**Cada imagem só se publica depois de ser olhada** (`tool_ver_imagem`). O nome do ficheiro mente com
frequência: um `social-preview.jpg` chegou a conter o modelo 3D de uma árvore de Natal e um
`interface.jpg` continha a janela vazia.
