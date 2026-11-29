# tool_aguardar_confirmacao

A descricao curta do registo diz o efeito e o formato; esta e a receita completa, que antes ia inteira no prompt a cada chamada.

## O que faz e quando usar

Espera, com teto de tempo, que uma CONFIRMACAO que depende do utilizador aconteca - e devolve a EVIDENCIA de que aconteceu. Use quando o servico interromper o trabalho a pedir algo a ele: segundo fator (2FA), codigo de confirmacao no email, consentimento/OAuth no site, ou um processo que fica a espera de autenticacao (ex: firebase login, gcloud auth login). A ferramenta TRAZ A JANELA DO PREVIEW PARA A FRENTE e avisa no ecra o que se espera, para o utilizador poder agir. Diga o que espera com uma condicao de evidencia: 'url_contem' (o endereco passa a conter isto - tipico de um login que avanca), 'seletor' (um elemento aparece; com 'sumir'=true, desaparece - tipico do formulario de 2FA a fechar), 'js' (uma expressao que fica verdadeira), ou 'pid' (+'saida_contem' para esperar um texto na saida, ou sozinho para esperar o processo terminar). Pode combinar condicoes: devolve a PRIMEIRA que chegar, dizendo qual foi. 'segundos_max' limita a espera (padrao 180s, maximo 600): escolha um valor curto quando o utilizador estiver a espera de algo que ja pediu. QUANDO O TEMPO ESGOTAR, nao insista nem repita a espera: siga com todo o trabalho que nao dependa desse passo e reporte no fim o que ficou pendente. NAO use para esperar um carregamento de pagina seu (para isso, recarregue e leia 'estado').

## Parametros

- `motivo` (STRING) - O que se espera, em palavras (ex: 'confirmacao de dois fatores no Google', 'o codigo de confirmacao no email'). Aparece no ecra e no retorno.
- `url_contem` (STRING) - Condicao: o endereco do preview passa a conter este texto (ex: 'dashboard', 'accounts.google.com/signin/oauth').
- `seletor` (STRING) - Condicao: um seletor CSS aparece na pagina (ex: '#painel'). Com 'sumir'=true espera que ele DESAPARECA (ex: o formulario de 2FA).
- `sumir` (BOOLEAN) - Inverte a condicao do 'seletor': espera que ele saia da pagina em vez de aparecer.
- `js` (STRING) - Condicao: uma expressao JavaScript na pagina que fica verdadeira (ex: 'document.querySelectorAll(".erro").length === 0').
- `pid` (STRING) - Condicao de PROCESSO: o pid devolvido por tool_executar_processo(modo='segundo_plano'). Sem 'saida_contem', espera o processo terminar.
- `saida_contem` (STRING) - Com 'pid': espera este texto na saida do processo (ex: 'Success! Logged in as', 'Authorized').
- `segundos_max` (INTEGER) - Teto da espera em segundos. 0 = padrao (180). Maximo aceite: 600.

