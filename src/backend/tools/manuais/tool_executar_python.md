# tool_executar_python

A descricao curta do registo diz o efeito e o formato; esta e a receita completa, que antes ia inteira no prompt a cada chamada.

## O que faz e quando usar

Corre um trecho de codigo Python NUM PROCESSO NOVO (no venv do projeto aberto, quando ele tiver um; na pasta do Axio, no interpretador que corre o Axio) e devolve stdout, stderr e o codigo de saida. O trecho vai para um ficheiro temporario do sistema e e apagado no fim, por isso nada fica na pasta do projeto. E o caminho para PROVAR comportamento (um assert sobre a funcao real, um calculo, um resultado do despacho) em vez de criar scripts de prova na raiz. Nao substitui as ferramentas nativas: ler/editar/buscar/validar sintaxe tem ferramenta propria e a app Flask a responder tem tool_auditar_rotas. O cabecalho traz correr() e processos() - sem nome devolve {imagem: [pids]} de tudo o que corre; com um nome devolve uma LISTA de pids (iterar direto, sem .items()) das imagens que o contem, imagens que o contem - para correr um comando do sistema ou saber se um build esta a correr, sem escrever subprocess.run a mao - que perde a saida INTEIRA quando ela nao e UTF-8. correr() aceita a linha como texto ('git status') ou como lista de argumentos, e devolve (saida, codigo de saida): codigo -1 quer dizer que o comando nem chegou a arrancar e nesse caso a 'saida' traz o motivo - confira-o antes de ler o texto como resultado. Quando a saida for grande e so uma parte interessar, passe 'filtro' (um ou mais termos, um por linha): voltam so as linhas do stdout/stderr que contem algum deles, com a contagem do que casou - e o caminho para a resposta nao vir cortada a meio. Quando a saida vier mesmo cortada entre as duas pontas, o proprio aviso diz o numero exato a passar em 'teto_saida' para o texto vir inteiro.

## Parametros

- `codigo` (STRING) - Codigo Python a executar (varios imports e asserts sao bem-vindos). Pode ficar vazio quando usa 'trechos'.
- `trechos` (STRING) - VARIOS trechos numa so chamada, cada um no seu processo - o que rebentar nao impede os seguintes. Cada trecho abre com uma linha '### nome' e o codigo vem por baixo (ex: '### leitura\nprint(1)\n### despacho\nprint(2)'). Sem nenhuma linha '###' o texto todo corre como um trecho so. Use em vez de repetir esta ferramenta cinco vezes para cinco provas independentes.
- `timeout` (INTEGER) - Segundos maximos (default 60, teto 300)
- `rotulo` (STRING) - Nome curto do que este trecho faz, para o card do terminal (ex: 'Bluesky: criar a app password'). Sem ele o card mostra a primeira linha com conteudo - e como quase todos os trechos comecam por imports iguais, probes distintos ficam com o mesmo nome e parecem o mesmo a repetir-se.
- `filtro` (STRING) - Um ou mais termos, um por linha: volta so as linhas do stdout/stderr que contem algum deles, com a contagem do que casou. Use quando a saida for grande e so uma parte interessar (so os erros, so os nomes de uma pasta, so o que sobrou).
- `teto_saida` (INTEGER) - Teto em caracteres para a saida devolvida (0 = o padrao, que corta entre as duas pontas). Passe o numero que o aviso de corte indicar quando precisar de ver o texto inteiro - ex: um censo, uma listagem longa.
- `interpretador` (STRING) - Caminho do python.exe a usar. Sem isto, o trecho corre no venv do PROJETO aberto quando ele tiver um (.venv/venv/env) e, na pasta do Axio, no interpretador que corre o Axio. Passe o caminho quando o projeto tiver mais do que um ambiente. O interpretador usado vem dito na resposta.

