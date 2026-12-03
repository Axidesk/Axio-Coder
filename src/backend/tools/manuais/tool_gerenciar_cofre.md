# tool_gerenciar_cofre

A descricao curta do registo diz o efeito e o formato; esta e a receita completa, que antes ia inteira no prompt a cada chamada.

## O que faz e quando usar

Le e escreve o cofre de credenciais do utilizador (data/cofre.json): identidade, cartoes de pagamento, email, contas de sites e chaves de API. O cofre e o que me deixa trabalhar sem interromper o utilizador - abrir uma conta num site, gerar uma chave, entrar num email para ler o codigo de confirmacao. Acoes: 'listar' devolve tudo o que existe com os valores sensiveis MASCARADOS (comprimento a vista, conteudo nao); 'escrever' cria ou atualiza uma entrada (campos no formato 'nome=valor', um por linha); 'revelar' devolve o valor em claro - use so quando precisar mesmo dele; 'remover' apaga uma entrada. PARA USAR um valor SEM O VER: escreva '{{cofre:<id>.<campo>}}' no texto de tool_operar_preview(acao='escrever') ou tool_operar_janela(acao='escrever') - o backend troca a referencia pelo valor guardado no instante do gesto. E o caminho preferido para senhas: o segredo chega ao ecra sem passar pelo seu contexto nem pelo log da conversa. A chave de API vive DENTRO do cartao da conta que a gerou (categoria='site', campo 'chave'): com ela preenchida voce usa-a direto; em branco, entre pela conta e va busca-la ou gera-la no painel do servico. Se o servico RECUSAR a chave guardada (revogada, expirada), nao pare: entre pela conta, gere outra e grave por CIMA do mesmo campo. Ao criar uma chave nova, guarde-a no cartao dessa conta para as proximas sessoes. Numa conta de site o login vive no campo 'usuario', que aceita email e nome de utilizador como o site aceitar - e um campo so, porque o site tem uma caixa so.

## Documentos do titular (acao='documentos')

Devolve o caminho de cada documento que o dono anexou em Configuracoes -> Cofre (entrada de
identidade): passaporte, cartao de identidade, comprovativo de morada. Os ficheiros vivem em
`data/cofre_documentos/` (no .gitignore, nunca vao para o repositorio) e a ferramenta devolve o
caminho absoluto, pronto a passar a `tool_operar_preview(acao='ficheiro')`.

A ordem NAO se inverte, porque anexar identidade a um site e um ato irreversivel:

1. **Olhe para o documento primeiro** - `tool_ver_imagem` no caminho (PDF com `pagina=1`) -, para
   confirmar que e o documento certo e que o texto se le. O nome do ficheiro mente.
2. **Confirme o que o campo pede**: 'passport' nao e 'identity card'; 'proof of address' e uma conta
   ou fatura com morada, nunca um documento de identidade. Anexar o errado atrasa ou fecha a
   verificacao.
3. **So em plataformas conhecidas** (Gumroad, Stripe, bancos, servicos publicos). Nunca num site
   duvidoso, num formulario que chegou por email, nem numa pagina alcancada por link de terceiros. Na
   duvida, pare e pergunte ao dono - ele decide a quem entrega os documentos.
4. **Documento que falta nao se inventa**: comprovativo de morada em falta, selfie ao vivo, codigo do
   cartao - diga exatamente o que falta e onde ele carrega.

O que a ferramenta NAO faz: apagar ou substituir documentos (isso e na janela), e enviar o ficheiro
para o site (isso e o gesto do preview).

## Parametros

- `acao` (STRING) (obrigatorio) - listar | escrever | revelar | remover | documentos Valores: `listar`, `escrever`, `revelar`, `remover`, `documentos`.
- `id` (STRING) - Identificador da entrada (ex: 'gmail', 'openai'). Em branco no 'escrever' gera-se a partir do titulo.
- `titulo` (STRING) - Nome legivel da entrada (ex: 'Gmail pessoal').
- `categoria` (STRING) - identidade | pagamento | email | site | servidor Valores: `identidade`, `pagamento`, `email`, `site`, `servidor`.
- `campos` (STRING) - Campos no formato 'nome=valor', um por linha. Ex: 'endereco=eu@gmail.com\nsenha=segredo\nservidor_imap=imap.gmail.com'
- `campo` (STRING) - Com acao='revelar', qual campo revelar. Em branco devolve a entrada inteira em claro.

