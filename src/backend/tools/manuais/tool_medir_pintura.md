# tool_medir_pintura

A descricao curta do registo diz o efeito e o formato; esta e a receita completa, que antes ia inteira no prompt a cada chamada.

## O que faz e quando usar

Renderiza HTML num Electron fora do ecra e le os PIXEIS do que foi pintado: desenho traco a traco de uma cor (colunas e linhas, com lacunas), paleta de cores com a caixa de cada uma, e a geometria real dos elementos (clienteRect + ::before/::after computados). Com 'ficheiro' mede um ficheiro HTML do PROJETO aberto (o markup sai do disco com os CSS que ele liga e sem os scripts dele) - e o caminho para medir uma pagina real sem a copiar para o pedido; sem 'ficheiro' carrega o CSS do frontend do Axio. Usa quando a duvida e o que o browser PINTA (linha de 1px cortada, tom diferente, elemento deslocado), e nao o que o CSS diz. TEXTO NA PALETA VEM COM FRANJAS DE SUBPIXEL (duas cores lado a lado nas mesmas coordenadas, tipicamente um par azul/vermelho) porque o Chromium desenha glifos com antialiasing subpixel: nao leia a cor do glifo como se fosse a cor do elemento. Para medir a OPACIDADE de um texto, compare a cor pintada com a MISTURA esperada - opacidade*cor_do_texto + (1-opacidade)*fundo; ex: --text-suave #9ca3af a 40% sobre #1e1e1e da #505358 (0.4*156+0.6*30=80=0x50). A paleta serve para FORMAS (fundos, bordas, linhas); o mapa de uma cor (parametro 'cor') tambem.

## Parametros

- `html` (STRING) - Markup a medir (o corpo da pagina de teste). Alternativa a 'ficheiro'.
- `ficheiro` (STRING) - Ficheiro HTML do projeto a medir: o markup sai do disco, com os CSS que ele liga e sem os scripts dele. Dispensa copiar a pagina para o pedido.
- `estilo` (STRING) - Texto de CSS extra, injetado depois dos ficheiros (ex: ':root{--border-suave:#ff0000}').
- `css` (STRING) - CAMINHOS de ficheiros CSS do projeto, separados por virgula (ex: 'src/frontend/css/dock.css') e nao o texto das regras - o texto vai no 'estilo'; vazio = style.css + css/*.css do frontend.
- `cor` (STRING) - Cor alvo do mapa de desenho, em hex sem # (ex: 'ff0000'). Aceita VARIAS separadas por ';' (ex: 'ff0000;00ff00') - cada uma sai com o seu mapa e entra SEMPRE na paleta, mesmo com poucos pixels. Vazio = so paleta e geometria.
- `fundo` (STRING) - Cor de fundo a ignorar na paleta, hex sem # (padrao '1e1e1e').
- `seletores` (STRING) - Seletor CSS dos elementos cuja geometria medir (padrao '[class]'); aceita VARIOS, um por linha ou separados por virgula.
- `largura` (INTEGER) - Largura da janela em px (padrao 460).
- `altura` (INTEGER) - Altura da janela em px (padrao 900).
- `manter_png` (BOOLEAN) - Nao apagar o temporario (o caminho do PNG fica no resultado).

