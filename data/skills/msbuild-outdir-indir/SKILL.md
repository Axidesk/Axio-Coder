---
name: msbuild-outdir-indir
description: Define OutDir e IntDir num projeto Visual Studio sem quebrar o build, e explica porque um .targets nao serve. Usar quando for preciso mudar onde o build grava.
author: Axio Coder
---
MEDIDO A 2026-10-11 (Tibia74, VS Community 2026 / toolset v145) e provado com build a 0 avisos, 0 erros.

PERGUNTA: onde definir OutDir/IntDir num .vcxproj para os objetos e o binario ficarem na MESMA
pasta, e porque.

- `Directory.Build.props` -> importado CEDO (dentro do Microsoft.Common.props). VALE.
- `Directory.Build.targets` -> importado TARDE (Microsoft.Common.targets). Aqui o OutDir MUDA,
  mas o TargetPath NAO: o Microsoft.Cpp.props calcula o TargetPath a partir do OutDir ANTES de o
  targets correr, e o linker escreve em `$(TargetPath)`
  (`Microsoft.CppCommon.targets:2174`: `<OutputFile>$(TargetPath)</OutputFile>`, lido do VC
  instalado em D:/Programas/Microsoft Visual Studio/18/Community/MSBuild/Microsoft/VC/v180/).
  Medido com o targets: `OutDir = ...\Solution\Tibia74\Release\` mas
  `TargetPath = ...\Solution\Release\Tibia74.exe` - o build escrevia no sitio errado.
  CONCLUSAO: num projeto C++, OutDir/IntDir vao no .props, NUNCA no .targets.

RECEITA QUE FICOU (`Solution/Directory.Build.props`, ao lado do .vcxproj):

    <IntDir>$(MSBuildProjectName)\$(Configuration)\</IntDir>
    <OutDir>$(MSBuildProjectDirectory)\$(IntDir)</OutDir>

- Nenhum nome de pasta escrito a mao: `$(MSBuildProjectName)` e `$(Configuration)` sao do MSBuild,
  logo isto segue o projeto se ele mudar de nome ou de sitio.
- O IntDir tem de reproduzir EXATAMENTE o default do VS (`NomeDoProjeto\Configuracao\`), senao os
  .obj existentes deixam de ser reaproveitados e o build recompila tudo.

COMO MEDIR SEM COMPILAR (o build completo do Tibia74 custa ~7 min):
    MSBuild.exe <projeto>.vcxproj -p:Configuration=Release -p:Platform=Win32
      -getProperty:OutDir -getProperty:IntDir -getProperty:TargetPath -nologo
Le os valores FINAIS da avaliacao e apanhou o TargetPath preso. E o caminho para responder
"onde e que o build vai escrever" em segundos, sem gastar o build.

EFEITO LATERAL OBSERVADO no build seguinte: as pastas do OutDir antigo (`Solution\Release` e
`Solution\Debug`) desapareceram sozinhas, levando os `.pdb` velhos que la estavam. Quem tiver
simbolos antigos a guardar, copia-os ANTES de recompilar depois desta mudanca.

PROVA DO DIA: `Solution\Tibia74\Release\Tibia74.exe` (1.54 MB) + `Tibia74.pdb` (23 MB) gerados
pelo build; `Solution\Release` e `Solution\Debug` deixaram de existir.
