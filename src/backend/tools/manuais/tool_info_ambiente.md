# tool_info_ambiente

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Retorna metadados do ambiente: caminho do venv em uso, versões de Python, Mempalace e ChromaDB, diretórios de leitura permitidos e estado do palace do mempalace. Traz também o relatório de CAPACIDADES por família de formato (imagem, PDF, OCR, IFC/BIM, CAD/DXF, CAD 3D/STEP, malhas 3D, planilha, documento, áudio) — é aqui que se responde "eu consigo ler/criar este formato?" antes de dizer que não: cada família mostra OK com a versão ou FALTA com o pacote pip candidato. E traz o PODER DA MAQUINA medido (CPU com nucleos e threads, RAM com pentes e velocidade, placa de video com VRAM total e livre, driver, compute capability, temperatura, discos, e se o Python que corre o Axio tem aceleracao por GPU) mais o veredito do que cabe nesta maquina — é aqui que se responde "esta maquina aguenta isto?" antes de propor um modelo de IA, uma dependencia pesada ou mais poder de interface, sem ter de adivinhar nem pedir ao utilizador para medir.
