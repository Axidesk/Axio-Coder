# tool_projeto_do_trabalho

Fixa o projeto do trabalho desta sessao. E o mesmo que passar `projeto=` em
`tool_iniciar_plano`, `tool_gerar_imagem`, `tool_baixar_arquivo`, etc., mas sem
precisar de outra ferramenta junto.

## Por que existe

As ferramentas de cada projeto (Tibia, Unreal) so entram no prompt quando o
projeto do trabalho e esse - assim umas 10 ferramentas nao pesam em toda chamada
quando o trabalho e noutro projeto. Esta ferramenta e a porta:

- com `projeto='tibia74'` (ou 'unreal'), as ferramentas daquele projeto aparecem
  na chamada seguinte;
- com o campo vazio, so diz qual esta e o que esta liberado.

## Quando chamar

- O utilizador fala de um projeto que nao e o da pasta aberta (ex: 'no Tibia74,
  o monstro X esta errado' com o Axio aberto) e as ferramentas dele nao aparecem.
- Para confirmar o que esta liberado antes de concluir que uma ferramenta nao existe.

## Armadilhas

- O apelido e a pasta da gaveta em `gerados/` (ex: 'tibia74', 'unreal'); o
  casamento e por palavra: 'tibia74' libera a familia tibia.
- O foco fica fixado ate trocar de projeto aberto; a ferramenta tambem muda a
  gaveta de gerados/ do material gerado depois.
