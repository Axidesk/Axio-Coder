# tool_transferir

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Copia, move (recorta) ou MEDE uma transferencia de ficheiros ou pastas, sempre com o custo MEDIDO antes de comecar: conta os ficheiros, sonda a velocidade real de leitura na origem e de escrita no destino e - se o destino estiver dentro de uma pasta sincronizada (Dropbox, OneDrive) - sonda tambem o caminho por uma area de passagem no mesmo disco, e escolhe por MEDICAO o mais barato. COMECE POR acao='medir' (e barata e evita a espera cega). Se o previsto passar 2 minutos, a ferramenta RECUSA copiar sozinha e diz o que fazer a mao (arrastar no Explorador, que copia com varios fios); com forcar=True corre mesmo assim. A copia aparece como card do terminal, com a barra de progresso a encher e a falta de tempo escrita linha a linha, e um 'mover' so apaga a origem depois de a copia inteira ter sido CONFERIDA ficheiro a ficheiro.
