# Micro-atividades de fidelidade PNG -> SVG

Esta lista registra a evolucao em passos pequenos, verificaveis e seguros para
o conversor. Cada item deve produzir uma mudanca testavel ou uma evidencia
objetiva para decidir a proxima melhoria.

## Executadas

- [x] M01 - Criar diagnostico RGBA da entrada com dimensoes, pixels visiveis,
  quantidade de valores alfa e bandas `opaque`, `midtone`, `edge_antialias` e
  `transparent`.
- [x] M02 - Medir componentes conectados e maior componente por banda de alfa,
  permitindo distinguir massa tonal coerente de lascas de antialias.
- [x] M03 - Persistir o diagnostico da entrada em `source_analysis` dentro do
  `.colors.json` gerado a cada conversao.
- [x] M04 - Expor `has_tonal_alpha`, `midtone_alpha_pixels` e
  `midtone_alpha_components` em `vector_quality_metrics()` para gates futuros.
- [x] M05 - Cobrir as micro-atividades M01 a M04 com testes automatizados.
- [x] M06 - Usar o diagnostico de alfa para separar camadas tonais reais em
  grupos SVG com `opacity`, sem alterar antialias de borda.
- [x] M07 - Filtrar componentes pequenos por faixa de alfa antes da
  vetorizacao, preservando apenas massas grandes e coerentes.
- [x] M08 - Adicionar testes que rejeitem uma imagem com meio-tom grande
  convertida como um unico `fill` opaco.
- [x] M09 - Expandir `.colors.json` com contagem de componentes por cor, maior
  componente, area relativa e classificacao de risco `tonal_flattening`.
- [x] M10 - Gerar preview de conferencia em fundo quadriculado e fundo escuro
  quando houver renderizador SVG disponivel.
- [x] M11 - Normalizar comparacao visual zerando RGB onde alfa e zero antes de
  medir diferencas.
- [x] M12 - Separar metricas de diferenca visual por borda, interior,
  transparencia e camada tonal.
- [x] M13 - Versionar o schema do `.colors.json` com `schema_version` para
  permitir evolucao compativel do relatorio.
- [x] M14 - Definir thresholds vetoriais por perfil para `limpo`,
  `equilibrado` e `fiel`.
- [x] M15 - Criar classificacao final do SVG: `limpo e editavel`,
  `fiel mas pesado`, `ruidoso`, `achatado` ou `aproximacao limitada`.
- [x] M16 - Expor um preset de produto `logo-limpo` na CLI e na GUI,
  mapeando intencao de uso para perfil, cores e qualidade.
- [x] M17 - Expor metricas vetoriais no `scripts/fidelity_report.py` pela CLI
  com `--vector`, sem exigir renderizacao SVG ou PNG original.
- [x] M18 - Aplicar thresholds vetoriais por perfil no modo `--vector` usando
  `--perfil`, com codigo de falha quando limites forem excedidos.
- [x] M19 - Documentar o uso de `scripts/fidelity_report.py --vector` com
  thresholds por perfil para validacao vetorial sem renderizacao.
- [x] M20 - Permitir informar o `.colors.json` explicitamente no modo
  `scripts/fidelity_report.py --vector` com `--color-report`.
- [x] M21 - Documentar `--color-report` no modo vetorial e atualizar a
  validacao para 60 testes automatizados.

## Restantes

Nenhuma micro-atividade pendente nesta lista.
