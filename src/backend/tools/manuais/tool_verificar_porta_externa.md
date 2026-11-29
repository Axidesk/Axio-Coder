# tool_verificar_porta_externa

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Responde 'esta porta esta aberta para quem vem da internet?' - a pergunta de qualquer servidor que tenha de receber ligacoes de fora (um jogo, um site, uma API). Pergunta a nos espalhados pelo mundo (check-host) se conseguem ligar ao IP:porta e, por omissao, abre um ouvinte temporario na propria maquina para PROVAR se as ligacoes de fora chegam mesmo la dentro - a diferenca entre 'o roteador nao encaminha' e 'a maquina recusa'. Diz tambem o IP publico medido e, quando nada chega, se existe regra no firewall do Windows a permitir essa porta de entrada (sem regra, a culpa pode ser do firewall e nao do roteador). Nao substitui o servidor: para testar a aplicacao a correr, com o servidor no ar, use escutar=false.
