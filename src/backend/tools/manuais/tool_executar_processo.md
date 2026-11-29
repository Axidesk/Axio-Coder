# tool_executar_processo

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Executa processos longos ou de bootstrap: criar venv, instalar dependências (pip/npm) e rodar servidores. Use modo='aguardar' (padrão) para venv/instalações e modo='segundo_plano' para servidores que não terminam (npm start, flask run). Para subir um SERVIDOR FLASK use 'python -m flask --app app run --port N' (a allowlist recusa 'python -c'). ATENÇÃO AO LEVANTAR UMA SEGUNDA INSTÂNCIA DO PRÓPRIO AXIO para testar o código do disco: ela arranca com o estado VAZIO (sem pasta de projeto), logo /preview/<p> responde 403 e tudo o que depende da pasta recusa — quem restaura a pasta no arranque é o frontend, e um servidor sem frontend não o faz. Nesse caso fixe a pasta de dentro da própria página, com um fetch relativo a POST /api/set_folder e {"folder":"<raiz>"}.
