# tool_gerenciar_cofre

A descricao curta do registo diz o efeito e o formato; esta e a receita completa, que antes ia inteira no prompt a cada chamada.

## O que faz e quando usar

Le e escreve o cofre de credenciais do utilizador (data/cofre.json): identidade, cartoes de pagamento, email, contas de sites e chaves de API. O cofre e o que me deixa trabalhar sem interromper o utilizador - abrir uma conta num site, gerar uma chave, entrar num email para ler o codigo de confirmacao. Acoes: 'listar' devolve tudo o que existe com os valores sensiveis MASCARADOS (comprimento a vista, conteudo nao); 'escrever' cria ou atualiza uma entrada (campos no formato 'nome=valor', um por linha); 'revelar' devolve o valor em claro - use so quando precisar mesmo dele; 'remover' apaga uma entrada. PARA USAR um valor SEM O VER: escreva '{{cofre:<id>.<campo>}}' no texto de tool_operar_preview(acao='escrever') ou tool_operar_janela(acao='escrever') - o backend troca a referencia pelo valor guardado no instante do gesto. E o caminho preferido para senhas: o segredo chega ao ecra sem passar pelo seu contexto nem pelo log da conversa. A chave de API vive DENTRO do cartao da conta que a gerou (categoria='site', campo 'chave'): com ela preenchida voce usa-a direto; em branco, entre pela conta e va busca-la ou gera-la no painel do servico. Se o servico RECUSAR a chave guardada (revogada, expirada), nao pare: entre pela conta, gere outra e grave por CIMA do mesmo campo. Ao criar uma chave nova, guarde-a no cartao dessa conta para as proximas sessoes. Numa conta de site o login vive no campo 'usuario', que aceita email e nome de utilizador como o site aceitar - e um campo so, porque o site tem uma caixa so.

## Parametros

- `acao` (STRING) (obrigatorio) - listar | escrever | revelar | remover Valores: `listar`, `escrever`, `revelar`, `remover`.
- `id` (STRING) - Identificador da entrada (ex: 'gmail', 'openai'). Em branco no 'escrever' gera-se a partir do titulo.
- `titulo` (STRING) - Nome legivel da entrada (ex: 'Gmail pessoal').
- `categoria` (STRING) - identidade | pagamento | email | site | servidor Valores: `identidade`, `pagamento`, `email`, `site`, `servidor`.
- `campos` (STRING) - Campos no formato 'nome=valor', um por linha. Ex: 'endereco=eu@gmail.com\nsenha=segredo\nservidor_imap=imap.gmail.com'
- `campo` (STRING) - Com acao='revelar', qual campo revelar. Em branco devolve a entrada inteira em claro.

