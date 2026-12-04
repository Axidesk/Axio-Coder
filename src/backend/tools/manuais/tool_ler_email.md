# tool_ler_email

Le a caixa de entrada por IMAP com a credencial que JA vive no cofre. Existe porque o codigo de confirmacao de um cadastro e a unica peca de um fluxo que nao esta no ecra.

## De onde vem a credencial

O cartao de **categoria 'email'** do cofre, com tres campos:

| campo | exemplo |
|---|---|
| `endereco` | eu@gmail.com (o login do IMAP) |
| `senha_imap` | app password, **nunca** a senha da conta |
| `servidor_imap` | `imap.gmail.com:993 (SSL)` — porta opcional, 993 por omissao |

Sem `conta`, usa o primeiro cartao de email que existir. A mensagem de falta diz exatamente qual campo falta — leia-a em vez de adivinhar.

## Acoes

- `recentes` — as N mensagens mais novas dentro de `minutos` (padrao 180). Devolve data, remetente e assunto.
- `procurar` — as mesmas, filtradas por `termo` (assunto + remetente + corpo) e/ou `remetente`, com uma previa do corpo (`corpo`, 240 caracteres por omissao).

### `corpo`: o tamanho do texto devolvido

- `corpo=240` (padrao) — previa, serve para LISTAR.
- `corpo=0` — o **corpo inteiro** da mensagem.

Use `corpo=0` sempre que o email for a instrucao e nao o aviso: um link de confirmacao, o que o Stripe exige, o que falta no payout. Medido a 2026-12-04: sem isto o agente teve de revelar a senha do IMAP com `acao='revelar'` e ler por `imaplib` para ver o texto completo do email do Stripe — o segredo entrou no contexto sem necessidade nenhuma.
- `codigo` — abre a mais recente que casar e extrai o **codigo de confirmacao**.

### Como o codigo e escolhido

Primeiro procura uma palavra que o anuncie (`codigo`, `code`, `verifica`, `confirma`, `otp`, `pin`, `token`) e apanha a sequencia valida mais proxima — na linha dela ou nas duas seguintes. So se nao houver pista e que devolve a primeira sequencia de 4 a 8 caracteres que tenha pelo menos um digito.

Isso evita o erro classico: um email cheio de numeros (valores, datas, ids de pedido) e o codigo verdadeiro perdido no meio.

## Nada e marcado como lido

A ligacao e `EXAMINE` (readonly) e as mensagens sao buscadas com `BODY.PEEK[]`. Ler aqui **nao** apaga o negrito de ninguem, e por isso e seguro chamar a ferramenta varias vezes — inclusive em ciclo, a espera de um email que ainda nao chegou.

## Quando a ligacao falha

- **"o servidor recusou o login"** no Gmail: a `senha_imap` e a senha da conta, nao uma App Password. Tem de ter 16 letras, gerada em myaccount.google.com/apppasswords, e a conta precisa de 2FA ligado para o menu existir.
- **timeout**: a porta 993 pode estar fechada pela rede. Nao ha plano B por POP3 aqui.
- **"a pasta nao abriu"**: o nome em `caixa` nao existe naquele servidor. `INBOX` funciona em todos; no Gmail as pastas tem nomes como `[Gmail]/Spam`.

## Para que serve, para alem do cadastro

A caixa de entrada e a **prova** de um servico externo, e o painel do site mente com facilidade: "ligado" nao e "verificado", "publicado" nao e "aprovado". Antes de dar qualquer passo externo como concluido, leia o que o servico escreveu — e o email que diz que algo esta em pausa.

Medido a 2026-12-03 no projeto VENDAS: o painel mostrava o payout "ligado" e o email de 22 minutos antes dizia `Your payouts are paused` por identidade nao verificada. O dinheiro de uma venda nao teria chegado a lado nenhum.
