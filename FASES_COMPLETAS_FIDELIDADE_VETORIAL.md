# Fases completas da evolução PNG -> SVG

Este documento consolida o histórico da análise e das fases planejadas para
evoluir o conversor PNG -> SVG. A intenção é permitir leitura direta, sem
depender do histórico da conversa.

## 1. Propósito validado

O conversor tem como propósito transformar PNGs em SVGs vetoriais editáveis,
com processamento local e foco em:

- logotipos;
- ícones;
- ilustrações com cores sólidas;
- artes com fundo transparente;
- artes brancas sobre transparência.

O projeto não busca recriar o PNG pixel a pixel. A meta é gerar um SVG
visualmente limpo, editável e adequado para uso vetorial.

Limitações aceitas:

- texto em PNG vira contorno vetorial, não texto editável;
- não há OCR nem identificação de fonte;
- fotografias, degradês, sombras suaves e texturas não são o melhor cenário;
- transparências graduais são simplificadas;
- a fidelidade visual depende da resolução e da qualidade do PNG original.

## 2. Arquitetura revisada

A arquitetura atual está separada por responsabilidade:

- `converter_png_svg.py`: entrada CLI e abertura da GUI.
- `png_svg/gui.py`: interface Tkinter, seleção de arquivos e progresso.
- `png_svg/service.py`: execução isolada em subprocesso, timeout e erros.
- `png_svg/worker.py`: ponte JSON entre serviço e motor de conversão.
- `png_svg/images.py`: leitura do PNG, validações e descoberta de paleta.
- `png_svg/profiles.py`: perfis de fidelidade e parâmetros de traçado.
- `png_svg/vectorizer.py`: separação de máscaras, chamada ao VTracer e relatório
  de cores.
- `png_svg/svg_files.py`: validação estrutural e gravação segura do SVG.
- `scripts/fidelity_report.py`: comparação visual opcional e métricas auxiliares.
- `tests/`: testes automatizados com `unittest`.

Conclusão arquitetural:

- A separação entre GUI, CLI, serviço e motor está adequada.
- Os perfis são o melhor ponto para evoluir fidelidade sem quebrar o uso atual.
- O relatório `.colors.json` é o caminho natural para diagnosticar ruído,
  transições e possíveis merges.
- A próxima evolução deve ser incremental e protegida por testes sintéticos.

## 3. Melhorias já aplicadas

### 3.1 Perfis de fidelidade

Foram estabelecidos perfis técnicos:

- `limpo`: padrão conservador, gera SVGs mais simples.
- `equilibrado`: preservação intermediária.
- `fiel`: preserva mais cores pequenas e usa traçado mais conservador.

Esses perfis são usados pela CLI, GUI e motor de conversão.

### 3.2 Relatório de cores expandido

Toda conversão bem-sucedida gera `.colors.json` ao lado do SVG.

O relatório registra:

- cor aplicada;
- pixels de origem;
- quantidade de paths;
- `bbox`;
- papel da cor: `dominant`, `minor` ou `transition`;
- `reason`;
- `suggested_merge`, quando uma cor estreita parece transição de borda.
- `schema_version`, para evoluir o formato do relatório de forma compatível.

Nos perfis `equilibrado` e `fiel`, transições estreitas com área mínima podem
receber `applied_merge`, e o SVG usa a cor dominante sugerida para reduzir ruído
de borda. Detalhes pequenos que não têm forma estreita continuam preservados.

### 3.3 Perfil de fidelidade na GUI

A interface passou a permitir escolha de perfil de fidelidade, mantendo `limpo`
como padrão para evitar mudança silenciosa de comportamento.

### 3.4 Relatório visual com thresholds

O script `scripts/fidelity_report.py` passou a aceitar limites opcionais:

- `--max-changed-percent`;
- `--max-mean-abs-rgba`.

Quando algum limite é ultrapassado, o script retorna código de falha.

### 3.5 Roadmap de fidelidade vetorial

Foi criado `PLANO_FIDELIDADE_VETORIAL.md` com o plano técnico de evolução para:

- reduzir ruído de borda;
- suavizar contornos;
- preservar cantos intencionais;
- controlar microformas;
- aproximar o resultado de um SVG mais limpo e editável.

### 3.6 Baseline automatizado de qualidade vetorial

Foi iniciada a Fase 1 com:

- `vector_quality_metrics()` em `scripts/fidelity_report.py`;
- testes sintéticos em `tests/test_vector_quality_baseline.py`.

As métricas atuais incluem:

- total de paths;
- total de cores;
- tamanho do SVG em bytes;
- cores de transição;
- regiões estreitas;
- micro regiões;
- merges sugeridos.
- falhas por limites vetoriais configuráveis.

## 4. Fase 1: Diagnóstico visual e vetorial

Status: iniciada.

Objetivo: medir o estado atual antes de alterar o algoritmo.

### 4.1 Casos de referência

Criar ou ampliar testes sintéticos para:

- borda serrilhada;
- antialias e transparência parcial;
- canto reto intencional;
- linha fina real;
- detalhe pequeno colorido;
- ruído de borda indesejado.

### 4.2 Conversão por perfil

Para cada caso:

- converter com `limpo`;
- converter com `equilibrado`;
- converter com `fiel`;
- registrar cores, paths, bytes e relatório `.colors.json`.

### 4.3 Medição visual

Quando CairoSVG estiver disponível:

- renderizar o SVG de volta para PNG;
- medir `changed_percent`;
- medir `mean_abs_rgba`;
- identificar diferença por borda, cor, forma ou transparência.

### 4.4 Medição vetorial

Medir:

- paths excessivos;
- microformas;
- cores de transição;
- regiões estreitas de antialias;
- merges sugeridos;
- crescimento do SVG.

### 4.5 Critérios de aceite

O baseline deve permitir avaliar se:

- bordas parecem pixeladas;
- antialias virou cor principal;
- microformas estão crescendo;
- cantos intencionais foram preservados;
- detalhes reais permanecem no perfil `fiel`;
- `limpo` continua simples;
- `fiel` preserva mais detalhes.

## 5. Fase 2: Melhoria de fidelidade

Status: iniciada.

Objetivo: reduzir ruído e melhorar aparência vetorial, usando o baseline da
Fase 1 como proteção contra regressão.

### 5.1 Suavização de máscara

Aplicar suavização leve antes do VTracer.

Cuidados:

- intensidade por perfil;
- evitar deformar cantos retos;
- não apagar linhas finas reais.

Execução atual:

- `limpo` mantém suavização desativada;
- `equilibrado` aplica suavização leve;
- `fiel` aplica suavização leve um pouco maior;
- há testes cobrindo microburaco de 1 pixel, ausência de suavização em `limpo`
  e progressão entre perfis.

### 5.2 Redução de ruído de borda

Identificar faixas estreitas de transição e decidir quando mesclar com a cor
dominante mais próxima.

Cuidados:

- não remover detalhes intencionais;
- não transformar o perfil `fiel` em simplificação agressiva;
- manter relatório do que foi sugerido ou aplicado.

Execução atual:

- `limpo` não aplica merge automático;
- `equilibrado` e `fiel` aplicam merge em transições estreitas com área mínima;
- o relatório registra `suggested_merge` e `applied_merge`;
- detalhes muito pequenos continuam preservados como cor própria.

### 5.3 Preservação de cantos

Diferenciar serrilhado de canto geométrico.

Objetivo:

- suavizar borda irregular;
- preservar cantos de logos, ícones e formas retas.

### 5.4 Simplificação inteligente de paths

Reduzir excesso de pontos e curvas quando isso melhorar:

- editabilidade;
- tamanho do SVG;
- aparência vetorial.

Sem deformar a silhueta visual.

### 5.5 Controle por perfil

Direção esperada:

- `limpo`: menos ruído, menos paths, mais simplicidade.
- `equilibrado`: suavização moderada e boa fidelidade.
- `fiel`: preservação maior de detalhes, com redução de ruído óbvio.

## 6. Fase 3: Preset "logo limpo"

Status: implementada.

Objetivo: aproximar a experiência de ferramentas visuais como CorelDRAW, no
sentido de oferecer um preset orientado ao resultado, não apenas parâmetros
técnicos.

### 6.1 Preset orientado ao usuário

Criar um modo com foco em:

- bordas suaves;
- cores sólidas;
- poucos artefatos;
- menos microformas;
- SVG mais editável;
- visual mais profissional para logos.

### 6.2 Mapeamento técnico

O preset pode controlar internamente:

- qualidade;
- quantidade de cores;
- suavização;
- merge de transições;
- tolerância a microformas;
- precisão do traçado.

### 6.3 Exposição na CLI e GUI

Execução atual:

- CLI: `--preset logo-limpo`;
- GUI: seletor de preset;
- mapeamento interno: qualidade `alta`, `8` cores e perfil `equilibrado`;
- perfis técnicos continuam existindo para ajustes manuais.

## 7. Fase 4: Relatório de qualidade

Status: planejada.

Objetivo: tornar visíveis os ganhos e riscos da conversão.

### 7.1 Expandir `.colors.json`

Registrar:

- cores dominantes;
- cores minoritárias;
- cores de transição;
- merges sugeridos;
- merges aplicados;
- microformas detectadas.
- versão do schema do relatório.

### 7.2 Métricas vetoriais

Evoluir as métricas atuais para acompanhar:

- paths;
- cores;
- bytes;
- microformas;
- regiões estreitas;
- transições removidas;
- transições preservadas;
- merges aplicados.
- classificação textual: `limpo e editavel`, `fiel mas pesado`, `ruidoso`,
  `achatado` ou `aproximacao limitada`.

### 7.3 Comparação visual

Evoluir o fluxo para comparar:

- PNG original;
- SVG renderizado;
- diferença visual;
- thresholds de aceitação.

## 8. Fase 5: Testes automatizados

Status: iniciada parcialmente.

Objetivo: proteger a evolução de fidelidade e qualidade vetorial.

### 8.1 Testes sintéticos

Cobrir:

- bordas serrilhadas;
- antialias;
- cantos retos;
- linhas finas;
- micro ruídos;
- detalhes pequenos reais.

### 8.2 Testes por perfil

Garantir:

- `limpo` simplifica;
- `equilibrado` preserva e limpa em nível intermediário;
- `fiel` preserva detalhes reais;
- ruído de borda não vira artefato dominante.

### 8.3 Não regressão

Toda alteração deve manter:

- CLI funcionando;
- GUI funcionando;
- overwrite seguro;
- validação SVG;
- testes de entrada inválida;
- preservação de arquivos existentes;
- relatórios de cores.

## 9. Fase 6: Documentação e validação

Status: iniciada.

Objetivo: documentar claramente o que o conversor faz, o que não faz e como a
qualidade será medida.

### 9.1 README

Manter explicações sobre:

- propósito visual;
- perfis;
- limitações;
- diferença entre fidelidade pixel a pixel e qualidade vetorial;
- relatório de cores;
- relatório visual opcional.

### 9.2 VALIDACAO.md

Registrar:

- número de testes;
- cenários cobertos;
- métricas;
- limites conhecidos;
- evolução planejada.

### 9.3 Documentos de planejamento

Documentos atuais:

- `PLANO_FIDELIDADE_VETORIAL.md`: roadmap técnico da evolução.
- `FASES_COMPLETAS_FIDELIDADE_VETORIAL.md`: visão consolidada desde o início.

## 10. Situação atual

Estado mais recente validado:

- suíte automatizada com testes de conversão, fidelidade, relatório visual e
  baseline vetorial;
- baseline vetorial iniciado e ampliado com canto reto, ruído estreito de borda
  e thresholds de métricas;
- algoritmo de conversão recebeu suavização leve de máscara nos perfis
  `equilibrado` e `fiel`;
- merge controlado de cores de transição foi implementado para `equilibrado` e
  `fiel`;
- o preset `logo-limpo` foi exposto na CLI e na GUI;
- o relatório de cores recebeu `schema_version`;
- o relatório vetorial ganhou thresholds por perfil e classificação textual;
- o relatório opcional passou a expor modo CLI `--vector`, com thresholds por
  perfil via `--perfil`;
- o modo vetorial aceita `--color-report` para usar relatórios de cores em
  caminhos não padronizados;
- simplificação adicional de paths ainda não foi implementada.

## 11. Próximo passo recomendado

Próxima proposta técnica:

1. ampliar o baseline da Fase 1 com mais casos sintéticos de cantos e ruído;
2. definir thresholds mínimos de qualidade vetorial;
3. implementar suavização leve de máscara controlada por perfil;
4. validar se `limpo`, `equilibrado` e `fiel` continuam com comportamentos
   distintos;
5. documentar ganhos e limites.

Essa sequência reduz risco antes de qualquer mudança visual no SVG gerado.
