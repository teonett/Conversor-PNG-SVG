# Plano de fidelidade vetorial PNG -> SVG

Este plano orienta a evolução do conversor para produzir SVGs visualmente mais
limpos, com aparência vetorial mais profissional, sem prometer cópia literal de
pixels. O foco principal é logos, ícones e ilustrações de cores sólidas.

Texto em PNG continua sendo tratado como contorno vetorial. Não há OCR,
identificação de fonte ou recriação de texto editável.

## Objetivo

Converter PNG em SVG com:

- bordas suaves e menos pixeladas;
- menos ruído de borda;
- menos microformas geradas por antialias;
- cores sólidas e bem agrupadas;
- preservação de cantos, linhas e detalhes intencionais conforme o perfil;
- SVG menor, mais limpo e mais fácil de editar quando isso não sacrificar a
  intenção visual da imagem.

## Princípios de abordagem

- Medir antes de alterar o algoritmo.
- Diferenciar fidelidade pixel a pixel de qualidade vetorial.
- Preservar o perfil `limpo` como caminho conservador e simples.
- Usar `equilibrado` e `fiel` para ganhos progressivos de preservação visual.
- Evitar que antialias, franjas e ruído virem cores ou formas principais.
- Não suavizar cantos geométricos que pareçam intencionais.
- Manter testes automatizados como proteção contra regressão.

## Fase 1: Diagnóstico visual e vetorial

### 1.1 Criar casos de referência

- PNG com borda serrilhada.
- PNG com antialias e transparência parcial.
- PNG com canto reto intencional.
- PNG com linha fina real.
- PNG com detalhe pequeno colorido.
- PNG com ruído de borda indesejado.

### 1.2 Converter por perfil

- Rodar conversão com `limpo`.
- Rodar conversão com `equilibrado`.
- Rodar conversão com `fiel`.
- Registrar cores, paths, tamanho do SVG e relatório `.colors.json`.
- Comparar comportamento entre perfis.

### 1.3 Medir qualidade visual

- Renderizar SVG de volta para PNG quando CairoSVG estiver disponível.
- Medir `changed_percent`.
- Medir `mean_abs_rgba`.
- Classificar a diferença por borda, cor, forma ou transparência.

### 1.4 Medir qualidade vetorial

- Contar paths excessivos.
- Detectar microformas.
- Detectar cores de transição.
- Detectar regiões estreitas geradas por antialias.
- Avaliar se o SVG ficou editável e limpo.

### 1.5 Definir critérios de aceite

- Bordas não devem parecer pixeladas.
- Cores de antialias não devem virar cores principais.
- Microformas devem ser reduzidas.
- Cantos intencionais devem ser preservados.
- Linhas e detalhes reais devem permanecer no perfil `fiel`.
- `limpo` deve gerar SVG mais simples.
- `fiel` deve preservar mais detalhes.
- O arquivo não deve crescer de forma desproporcional.

## Fase 2: Estratégia de melhoria de fidelidade

### 2.1 Suavização de máscara

- Aplicar suavização leve antes do VTracer.
- Testar intensidade por perfil.
- Evitar deformar cantos retos.

### 2.2 Redução de ruído de borda

- Identificar pixels e faixas estreitas de transição.
- Mesclar transições com a cor dominante mais próxima quando for seguro.
- Evitar remover detalhes intencionais.

### 2.3 Preservação de cantos

- Diferenciar canto geométrico de serrilhado.
- Manter cantos mais rígidos em logos e ícones.
- Evitar suavização excessiva de formas retas.

### 2.4 Simplificação inteligente de paths

- Reduzir pontos e curvas excessivas.
- Manter a silhueta visual.
- Melhorar editabilidade do SVG.

### 2.5 Controle por perfil

- `limpo`: menos ruído, menos paths, mais simplicidade.
- `equilibrado`: suavização moderada e boa fidelidade.
- `fiel`: preservação maior de detalhes, com redução de ruído óbvio.

## Fase 3: Preset "logo limpo"

### 3.1 Criar preset orientado ao usuário

- Objetivo: resultado parecido com vetor profissional.
- Priorizar cores sólidas, bordas suaves e poucos artefatos.

### 3.2 Mapear preset para parâmetros técnicos

- Qualidade.
- Cores.
- Suavização.
- Merge de transições.
- Tolerância de microformas.
- Precisão do traçado.

### 3.3 Expor na CLI e na GUI

- CLI futura: `--preset logo-limpo`.
- GUI futura: seletor simples de preset.
- Perfis técnicos permanecem como base interna.

## Fase 4: Relatório de qualidade

### 4.1 Expandir `.colors.json`

- Informar cores dominantes.
- Informar cores de transição.
- Informar merges sugeridos e aplicados.
- Informar microformas detectadas.

### 4.2 Criar métricas vetoriais

- Total de paths.
- Total de cores.
- Tamanho do SVG.
- Quantidade de microformas.
- Quantidade de transições removidas ou mescladas.

### 4.3 Comparação visual

- Usar `scripts/fidelity_report.py`.
- Comparar PNG original, SVG renderizado e diferença.
- Permitir thresholds para validação.

## Fase 5: Testes automatizados

### 5.1 Testes sintéticos

- Bordas serrilhadas.
- Antialias.
- Cantos retos.
- Linhas finas.
- Microrruídos.
- Detalhes pequenos reais.

### 5.2 Testes por perfil

- Garantir que `limpo` simplifica.
- Garantir que `fiel` preserva detalhes.
- Garantir que ruído de borda não vira artefato visual dominante.

### 5.3 Testes de não regressão

- Manter os testes atuais passando.
- Adicionar novos testes sem quebrar CLI, GUI, overwrite e validação SVG.

## Fase 6: Documentação e validação

### 6.1 Atualizar README

- Explicar o objetivo visual.
- Explicar diferença entre fidelidade pixel a pixel e qualidade vetorial.
- Documentar limitações.

### 6.2 Atualizar VALIDACAO.md

- Registrar novos casos.
- Registrar métricas.
- Registrar ganhos e limites.

### 6.3 Definir mensagem de uso

- O conversor busca SVG visualmente limpo, não cópia literal de pixels.
- Texto continua virando contorno.
- Fotos, sombras e degradês continuam fora do melhor cenário.

## Próxima proposta de implementação

Implementar primeiro a Fase 1 como baseline automatizado:

1. criar fixtures sintéticas em testes;
2. rodar conversão por perfil;
3. medir cores, paths, bytes e roles do `.colors.json`;
4. validar que detalhes intencionais são preservados em `fiel`;
5. identificar, sem alterar ainda o algoritmo, onde bordas serrilhadas,
   antialias e microrruídos geram artefatos.

Depois desse baseline, a Fase 2 pode alterar suavização, merge de transições e
simplificação com menor risco de regressão.

## Execução iniciada

A Fase 1 começou com um baseline automatizado em
`tests/test_vector_quality_baseline.py` e com a função
`vector_quality_metrics()` em `scripts/fidelity_report.py`.

Esse baseline cobre:

- contagem de paths, cores e bytes do SVG;
- contagem de cores de transição;
- contagem de regiões estreitas e micro regiões a partir do `.colors.json`;
- contagem de merges sugeridos;
- conversão de um caso sintético de borda com antialias nos perfis `limpo`,
  `equilibrado` e `fiel`;
- preservação de canto reto com cor sólida;
- detecção de ruído estreito de borda como transição mensurável;
- validação de limites vetoriais com `vector_threshold_failures()`;
- preservação de detalhe pequeno real no perfil `fiel`.

O baseline ainda não altera suavização, merge automático ou simplificação de
paths. Ele existe para medir o estado atual antes da Fase 2.

## Fase 2.1 executada: suavização leve de máscara

Foi adicionada suavização leve na preparação da máscara binária antes do VTracer:

- `limpo`: suavização desativada;
- `equilibrado`: suavização leve;
- `fiel`: suavização leve um pouco maior.

Essa etapa busca reduzir microdefeitos e aparência serrilhada sem aplicar merge
automático de cores ou simplificação adicional de paths. A proteção automatizada
cobre o preenchimento de microburacos de 1 pixel, preservação do modo `limpo` e
progressão de suavização por perfil.

## Fase 2.2 executada: merge controlado de transições

Foi adicionado merge automático apenas para cores classificadas como `transition`
quando o perfil permite e a região possui área mínima:

- `limpo`: merge automático desativado;
- `equilibrado`: merge automático ativado;
- `fiel`: merge automático ativado.

O relatório mantém `suggested_merge` e adiciona `applied_merge` quando o SVG
realmente usa a cor dominante sugerida. Detalhes muito pequenos continuam
preservados como cor própria, mesmo que recebam sugestão diagnóstica.
