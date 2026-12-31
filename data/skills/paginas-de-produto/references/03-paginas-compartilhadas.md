# Topo e rodape montados por um modulo so

- SITES COM MAIS DE UMA PAGINA: O QUE SE REPETE VIVE NUM MODULO SO.
- Cabecalho/menu, rodape, modal e transicao entre paginas NUNCA se copiam de HTML em HTML - sao montados por UM modulo (ex: js/topo.js) e cada pagina tem apenas o alojamento vazio (`<header id="topo"></header>`) mais o import.
- Motivo pratico: ele pediu "para sempre serem iguais" e "n syncronizar pra n ter q ficar trocando um e outro" - com o markup duplicado, o menu do login ficou com titulos diferentes do da home e ele viu isso na hora.
- Corolario: se um botao do menu precisa de agir (abrir um modal, por exemplo), o handler tem de ser por DELEGACAO no document (closest("[data-...]")), senao o que nasce depois do import fica sem acao.
- TRANSICAO ENTRE PAGINAS e padrao em qualquer site multi-pagina: fade-out curto (~220ms) antes de navegar e fade-in na chegada, num modulo unico (js/transicao.js + css/pagina.css).
- O fade de entrada precisa de um script inline no head que poe a classe - e de um setTimeout de seguranca, para uma falha de JS nunca deixar a pagina invisivel.
- Paginas de painel/app que desenham por JS chegam sem fade-in de proposito (evita piscar antes do conteudo), mas levam o fade-out.
- CACHE EM PROJETO LOCAL: servir os estaticos com `Cache-Control: no-store, must-revalidate` (middleware no FastAPI/Flask).
- O `?v=` no HTML NAO cobre os imports internos dos modulos ES (`import "./x.js"`), e o resultado e ele a ver versoes antigas e a repetir o mesmo pedido por varias rodadas.
- Custou 3 rodadas no Vitrine.
