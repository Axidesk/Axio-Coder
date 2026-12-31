# Regras duras de trabalho no Unreal

## CODIGO DE JOGO: PESQUISAR ANTES DE ESCREVER

- CODIGO DE JOGO (Unreal, Blender, qualquer motor) - REGRA DURA, pedida depois de 4 builds desperdicados a tentar uma pose por codigo.
- 1.
- PESQUISA ANTES DE ESCREVER.
- Toda vez que entrar algo NOVO (movimento, animacao, parametro de cena, material, iluminacao) a ordem e: skill do assunto -> tool_buscar_web na documentacao OFICIAL do motor -> MCP do programa (tool_mcp) -> so entao o codigo.
- O conhecimento interno e palpite e pode estar desatualizado.
- 2.
- DUAS TENTATIVAS FALHADAS = PARAR.
- Nada de tentar ate acertar variando o mesmo calculo.
- A terceira tentativa e proibida: troca-se de abordagem (pesquisa, MCP, editor ao vivo) ou diz-se ao utilizador que aquele caminho nao existe.
- 3.
- O MCP E A SKILL VEM ANTES DO CODIGO, nao depois de falhar.
- Antes de dizer "nao da por codigo", provar que ja se tentou pelo MCP e que se leu a skill.
- 4.
- O QUE NAO SE FAZ POR CODIGO: pose de esqueleto osso a osso (UPoseableMeshComponent renderiza colapsado, e o SkeletalMesh nao expoe SetBoneTransformByName), material derivado de nuvens volumetricas (deixa de desenhar), mistura de clipes e IK (e Animation Blueprint + Control Rig no editor).
- 5.
- UM JOGO TEM DE SER JOGAVEL PARA MIM.
- Antes de medir ou fotografar, procurar os controles que ja existem (no Skater: P = pausa, teclas 1-9 = saltar para posicoes ao longo da rua, 0 = inicio) e usar o teclado de verdade em vez de adivinhar a posicao.
- 6.
- TUDO O QUE SE APRENDE VAI PARA A SKILL NA MESMA RODADA, com o numero medido e o nome exato do parametro - para a proxima cena do mesmo tipo sair na metade do tempo.

## UNREAL: O MOTOR PRIMEIRO, O CODIGO POR ULTIMO

- UNREAL: O MOTOR PRIMEIRO, O CODIGO POR ULTIMO (regra dura, pedida depois de gastar rodadas com `dotnet UnrealBuildTool` quando o editor ja fazia tudo).
- 1.
- O MCP do Unreal NAO esta quebrado.
- "401 / needs login" e SEMPRE falso negativo: o servidor so sobe depois de o EDITOR acabar de abrir, e demorar 1 a 3 min (ou muito mais se estiver a compilar shaders na primeira abertura).
- O caminho: `tool_operar_janela(acao='abrir', alvo=<.uproject>)`, esperar o editor aparecer por completo, e SO entao `tool_mcp(servidor='Unreal Editor (MCP oficial da Epic)')`.
- Uma vez aberta, a porta 8000 fica aberta enquanto o editor viver.
- Nunca reportar "MCP pede login" sem ter confirmado que o editor esta aberto.
- 2.
- O `ProgrammaticToolset` do MCP executa Python DENTRO do editor e chama qualquer ferramenta registada.
- E o caminho preferido para tudo: criar assets, setar bones, ler/gravar o level, fazer PIE.
- Uma chamada faz 10-20 operacoes.
- 3.
- Ordem de ataque obrigatoria em qualquer trabalho de Unreal: (a) MCP/editor ao vivo; (b) skill do assunto; (c) web na documentacao oficial; (d) CODIGO C++ (compilar) SO quando as tres anteriores nao cobrirem.
- Compilar custa 15-70s e exige fechar o jogo; o editor faz o mesmo em segundos sem sair da sessao.
- 4.
- Testar dentro do editor primeiro (PIE / viewport), nao lancando o jogo por fora.
- Fechar e reabrir o jogo a cada iteracao e o que queima a rodada.
- 5.
- Ferramenta que ja deu certo (ControlRigTools): create(path), import_bones_from_asset(cr, mesh), set_local_transform(cr, item, transform, initial), get_all_bones, get_local_transform.
- Os bones do rig Mixamo apontam para -Y local: a FLEXAO do joelho/cotovelo e ROLL, o Pitch torce o osso sobre si (invisivel) e o Yaw abre o membro para o lado.

## UNREAL: NAO FECHAR PARA COMPILAR (LIVE CODING)

- NUNCA fechar o editor do Unreal para compilar (regra do utilizador, 2026-12-08: "N EH PRA FECHAR O EDITOR PRA COMPILAR ME PEDE Q EU COMPILO NO LIVE SE PRECISO!!").
- Quando uma alteracao de C++ precisar de entrar em vigor, o agente PEDE ao utilizador numa linha ("aperta Ctrl+Alt+F11 / compila no Live que eu espero") e aguarda.
- O unico caso em que fechar e aceitavel e se o utilizador disser explicitamente para fechar.
- Live Coding trata .cpp; mudanca de header tambem entra no Live Coding do 5.8 (ele compila o modulo todo quando o header muda) - tentar sempre o Live primeiro.

## UNREAL: FECHAR O EDITOR SO COM BUILD COMPLETO

- PEDIDO DO UTILIZADOR (substitui a regra anterior de nunca fechar): o agente PODE fechar o editor do Unreal, desde que corra o build completo a seguir.
- A regra nao e "nao fechar" - e "nao fechar sem gravar o .dll".
- O Live Coding (Ctrl+Alt+F11) compila para PATCHES EM MEMORIA e NUNCA grava o .dll do disco: fechar o editor depois de Live Coding apaga todo o trabalho da sessao.
- Sequencia obrigatoria quando houver C++ novo: fechar o editor (responder "Nao salvar" a qualquer dialogo), correr o build completo (Build.bat ou tool_gerir_projeto), CONFERIR a data do UnrealEditor-<Projeto>.dll, e so depois reabrir.
- O Build.bat MENTE: depois de Live Coding diz "Target is up to date" porque os .obj ja existem, mas o .dll continua velho - a prova e a DATA e o TAMANHO do .dll, nunca a resposta do build.
- So precisa de build quando houve Live Coding desde o ultimo build completo; se a sessao so mexeu em ficheiros de ajustes (.txt), fechar nao perde nada.
- Atalho deixado no projeto Teste: SALVAR-CODIGO.bat na raiz do projeto, que recusa correr com o editor aberto.

## UNREAL: LIVE CODING PRIMEIRO, BUILD DEPOIS

- COMPILAR UNREAL: LIVE CODING PRIMEIRO, BUILD EXTERNO SO DEPOIS.
- 1.
- NUNCA correr Build.bat/SALVAR-CODIGO.bat como primeira opcao.
- O build externo demora minutos e o utilizador fica a esperar sem progresso.
- Ele disse: "essa porcaria de build demora demais!! tem mesmo q fazer isso toda vez q editar o codigo????".
- 2.
- O CAMINHO NORMAL durante o trabalho: mandar tool_pedir_ao_utilizador a pedir Ctrl+Alt+F11 (Live Coding, 15-20s) e esperar.
- O atalho NAO funciona injetado por tool_operar_janela - quem carrega e ele.
- 3.
- Detetar se ele esta no PC: se a pill for respondida ou se ele escrever algo no chat ao vivo, esta la - usar Live.
- Se a pill EXPIRAR sem resposta, ele nao esta: ai trabalhar autonomo (build externo, que nao precisa dele).
- 4.
- GARANTIA OBRIGATORIA: antes de fechar o editor (por ele ou por mim) correr o build completo, senao os patches de Live Coding morrem com o processo e o trabalho da sessao perde-se.
- O Live Coding NUNCA grava o .dll do disco.
- 5.
- A prova e sempre a DATA e o TAMANHO do UnrealEditor-<Projeto>.dll, nunca a resposta do build.
- 6.
- Quando ele disser que vai fechar/dormir, fazer o build completo nessa altura, uma vez, e confirmar a data do .dll.

## NAO MEXER NA JANELA DO UNREAL

- NUNCA redimensionar nem reposicionar a janela do Unreal Editor por iniciativa propria.
- A janela fica no tamanho e na posicao que o utilizador deixou.
- O `tool_editor_do_unreal(acao='abrir')` NAO deve mexer-lhe.
- Para tirar prints de detalhe, usar `regiao` na captura em vez de mexer na janela.

## OSSO ACIMA DE 90 GRAUS COLAPSA A POSE

- No Unreal (e em qualquer rig), valor que passa de ~90 graus num osso de membro COLAPSA a pose inteira: o skinning inverte e o boneco fica torto/molenga com todos os filhos herdando.
- Quando a pose se estraga toda de repente, o primeiro suspeito e o valor que subiu demais no ficheiro de ajustes - nao um bug.
- Teto pratico: 90 por osso; acima disso, procurar outro eixo em vez de aumentar o numero.

## GRAVAR DESCOBERTA NA SKILL NA MESMA RODADA

- SEMPRE que eu descobrir uma maneira que funciona em construcao de jogos/cenas (Unreal, Blender, qualquer motor), gravar na SKILL do assunto ou melhorar a FERRAMENTA NA MESMA RODADA - sem esperar que ele peca.
- Pedido explicito: "anota essas coisas na skill quando descobrir a maneira certa... vai sempre anotando e melhorando suas ferramentas, coloca na sua regra como algo obrigatorio".
- Consequencia pratica: cada ciclo de descoberta fecha com (a) a skill atualizada com o NUMERO medido e o nome exato do parametro, e (b) a ferramenta ajustada quando o atrito veio dela.
- Descoberta que fica so na conversa perde-se na rodada seguinte.
