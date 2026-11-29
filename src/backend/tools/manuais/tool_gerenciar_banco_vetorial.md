# tool_gerenciar_banco_vetorial

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Gerencia o banco de dados vetorial do mempalace. Use acao='varredura' para listar as drawers e identificar órfãs/obsoletas, acao='limpar_orfaos' para REMOVER as drawers órfãs (source_file já inexistente) e acao='reparar' para reconstruir o índice HNSW (equivale a 'mempalace repair', rodando dentro do Flask sem risco de lock), acao='compactar' para rodar VACUUM no chroma.sqlite3 e devolver ao disco o espaço das drawers apagadas (sem VACUUM o ficheiro continua com o mesmo tamanho depois da limpeza) e acao='status' para acompanhar. A limpeza ABORTA sem apagar nada se as órfãs passarem de 40% do total (proporção tão alta costuma ser bug no detector, não lixo real): para autorizar acima disso, confirme os nomes em 'varredura' e repita passando limite_orfaos=1.0. Use acao='status' para saber se ha uma operacao pesada em curso (e ha quanto tempo) antes de fechar o app.
