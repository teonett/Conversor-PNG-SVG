# Validação realizada

Ambiente: Linux, Python 3.12, Pillow 12.3.0, NumPy 2.3.5 e VTracer 0.6.15.

- 60 testes automatizados aprovados (`python -m unittest discover -s tests -v`).
- Os quatro logotipos enviados foram convertidos pela CLI real do aplicativo.
- As dimensões originais, as duas cores e o fundo transparente foram mantidos.
- Cada resultado contém 28 caminhos SVG e nenhum elemento de imagem embutida.
- As saídas foram renderizadas com CairoSVG e inspecionadas visualmente.

| Entrada | Dimensões | Interseção/união da silhueta |
| --- | --- | --- |
| Horizontal_Azul.png | 2048 × 201 | 0,99065 |
| Horizontal_Branco.png | 2047 × 200 | 0,99022 |
| Vertical_Azul.png | 2048 × 610 | 0,99189 |
| Vertical_Branco.png | 2048 × 610 | 0,99012 |

A comparação usa máscaras de opacidade de pelo menos 50% na resolução original.
Essa métrica avalia sobreposição de silhuetas; não mede fidelidade de fontes,
exatidão colorimétrica nem garante equivalência em qualquer outra imagem.

Os testes cobrem PNG inválido, conteúdo renomeado, pastas com extensão PNG,
transparência total, APNG, limite de pixels, cores brancas e laranja, franjas de
antialias, saída vetorial, rejeição de SVG com imagem, nomes com acentos,
sobrescrita, preservação do arquivo anterior, limpeza de temporários, timeout,
código de saída de falha na CLI, perfis de fidelidade, perfil na interface
gráfica, relatório de cores, limites do relatório visual opcional e baseline
automatizado de qualidade vetorial.
Também cobrem a suavização leve de máscara por perfil.
Também cobrem merge controlado de cores de transição em perfis de maior
fidelidade, preservando detalhes muito pequenos como cor própria.
Também cobrem versionamento do `.colors.json`, thresholds vetoriais por perfil,
classificação textual de qualidade vetorial e o preset `logo-limpo` na CLI e na
interface gráfica.
Também cobrem o modo `--vector` do relatório opcional e a aplicação de
thresholds vetoriais por perfil sem depender de renderização SVG.

Os arquivos de imagem usados na validação não estão incluídos neste pacote.
A interface gráfica e os arquivos `.bat` não foram executados no Windows nesta
validação. Os testes de conversão foram executados pelo Python no Linux.

## Evolução planejada

O roadmap de fidelidade vetorial está em `PLANO_FIDELIDADE_VETORIAL.md`. Ele
define as próximas fases para medir e reduzir ruído de borda, suavizar contornos,
preservar cantos e detalhes intencionais, controlar microformas e aproximar o
resultado de um SVG visualmente mais limpo e editável.

A primeira execução desse roadmap adicionou métricas vetoriais ao relatório
opcional e testes sintéticos para borda com antialias, perfis de fidelidade e
preservação de detalhe pequeno real no perfil `fiel`. A ampliação seguinte
incluiu baseline de canto reto, ruído estreito de borda e limites vetoriais
configuráveis para paths, cores, bytes, transições e micro regiões.

A Fase 2.1 adicionou suavização leve de máscara antes do VTracer nos perfis
`equilibrado` e `fiel`, mantendo o perfil `limpo` sem suavização para preservar
o caminho mais conservador.

A Fase 2.2 adicionou merge controlado de cores de transição nos perfis
`equilibrado` e `fiel`. O SVG usa a cor dominante sugerida apenas para transições
estreitas com área mínima; detalhes menores permanecem preservados.

A fase seguinte adicionou `schema_version` ao relatório de cores, thresholds
vetoriais por perfil, classificação textual de qualidade e o preset `logo-limpo`,
exposto tanto pela CLI quanto pela interface gráfica.

A etapa atual expôs as métricas vetoriais pela CLI do `scripts/fidelity_report.py`
com `--vector` e permitiu aplicar thresholds por perfil com `--perfil`.
Também passou a aceitar `--color-report` para apontar explicitamente um
`.colors.json` fora da pasta do SVG.
