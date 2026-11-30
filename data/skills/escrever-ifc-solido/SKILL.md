---
name: escrever-ifc-solido
description: "Escreve IFC solido por codigo com ifcopenshell e confere que ficou certo: as duas armadilhas medidas do create_shape e do kernel. Usar ao gerar IFC ou STEP por script."
author: Axio Coder
---
MEDIDO E PROVADO A 2026-09-18. Responde a "da para gerar IFC solido (perfis extrudados, revolucoes) por codigo, e como sei que ficou certo?".

ARMADILHA 1 - `ifcopenshell.geom.create_shape(settings, elemento)` DEVOLVE GEOMETRIA VAZIA (0 verts, 0 faces, log do kernel VAZIO, sem erro nenhum) neste binario. Testado nos 4 kernels (`geometry_library="opencascade"/"cgal"/"cgal-simple"/"hybrid-cgal-simple-opencascade"`) - 0 em todos. `ifcopenshell.geom.has_occ` e False (o wheel do pip nao traz PythonOCC/OCCT). O caminho que FUNCIONA e o ITERADOR do modelo inteiro:
  s = ifcopenshell.geom.settings(); it = ifcopenshell.geom.iterator(s, modelo)
  if it.initialize(): while True: f = it.get(); ... if not f: break; ... if not it.next(): break
Cada `f.geometry` traz verts/faces e `ifcopenshell.util.shape.get_volume(f.geometry)` da o volume EXATO (parede 3x3x0,2 -> 1.8000000003 m3). O que cria o elemento nao importa (api `add_wall_representation` OU entidade crua escrita a mao): o iterador mede os dois.

ARMADILHA 2 - `ifcopenshell.api.unit.assign_unit(modelo)` SEM argumentos cria o ficheiro em MILIMETROS. O `add_wall_representation` converte sozinho (3.0 m -> 3000 no ficheiro), mas as entidades escritas A MAO ficam no valor cru: 3.0 num ficheiro mm = 3 milimetros. O volume medido sai exatamente dividido por 10^9 (tronco analitico 10.390817702 m3 mediu 1.04e-8). Solucao: `assign_unit(m, length={"is_metric": True, "raw": "METERS"})` para escrever em metros. O iterador devolve SEMPRE em m3.

RECEITA DO SOLIDO (o referencial vai DENTRO do solido, nao no produto):
- `IfcExtrudedAreaSolid(perfil, Position, ExtrudedDirection, Depth)`: `Position` e o `IfcAxis2Placement3D` cujo Z local e a direcao de extrusao. Perfil desenhado no plano XY local.
- `IfcRevolvedAreaSolid(perfil, Position, Axis, Angle)`: `Axis` e um `IfcAxis1Placement` expresso no referencial de `Position`; o eixo tem de estar CONTIDO no plano do perfil. Perfil 2D local com X = eixo (altura) e Y = raio. Para o tronco ficar VERTICAL: `Position = IfcAxis2Placement3D(loc=(0,0,0), Axis=(-1,0,0), RefDirection=(0,0,1))` (Z local = -X mundo; X local = +Z mundo) e eixo de revolucao = direcao local (1,0,0). Angulo `math.tau` para 360 graus.
- `IfcArbitraryClosedProfileDef(.AREA., None, IfcPolyline([...pontos 2D...]))` funciona; o perfil fecha sozinho (nao repetir o primeiro ponto).
- Para medir: `assign_representation(model, product, rep)` ou atribuir `produto.Representation = IfcProductDefinitionShape(...)` dao o mesmo ao iterador.
- `ifcopenshell.api.geometry.edit_object_placement(model, product, matrix)` quer uma MATRIZ 4x4 ou um `mathutils.Matrix`, NAO um `IfcAxis2Placement3D` (passar a entidade da IndexError).

PRECISAO: o volume de uma revolucao lida do disco fica ~0,016% abaixo do analitico, porque o circulo e tesselado em facetas (~200 por defeito, deflection-driven). Extrusao de poliedro fecha EXATO ao ultimo digito. Comparar sempre com o analitico, nunca "a olho".

FAN-OUT DE FORMATOS (medido no mesmo dia): `cadquery.exporters.ExportTypes` = STEP, STL, DXF, SVG, BREP, AMF, THREEMF, TJS, VRML, VTP. NAO exporta OBJ nem glTF/GLB ("Unknown extensions"). Para Blender/SketchUp/3ds Max a malha sai por `trimesh` (5.1.0, instalado), que escreve glTF/OBJ/STL a partir da triangulacao. Cadeia: um modelo parametrico -> cadquery (kernel OpenCASCADE) -> STEP/STL/DXF + trimesh -> glTF/OBJ + ifcopenshell -> IFC.

INSTALADO A 2026-09-18 para fechar lacunas: trimesh 5.1.0 (Malhas 3D), openpyxl 3.1.5 (Planilha), python-docx 1.2.0 (Documento) + lxml 6.1.3 e et-xmlfile 2.0.0 de arrasto.
