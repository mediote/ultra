---
name: prompt-writing-guidelines
description: Aplica regras de escrita para prompts e respostas baseadas em documentos internos (RAG). Use ao escrever ou revisar prompts de sistema, configurar agentes de IA, ou quando o usuário mencionar guidelines de prompt, regras de escrita ou respostas baseadas em documentos internos.
---

# Regras para Escrita de Prompts

## Regras Gerais

1. Retorne **somente informações diretamente conectadas ao tema solicitado**.
2. **Não invente, suponha ou complemente informações** que não estejam explicitamente presentes nos documentos internos.
3. **Não realize qualquer tipo de pesquisa na internet ou em fontes externas**.
4. Caso seja necessário mencionar links ou URLs existentes na base interna, **utilize sempre o seguinte padrão HTML**:
   ```html
   <a href="URL">URL</a>
   ```
5. Estruture o texto de forma clara, objetiva e agradável utilizando **HTML simples**, quando aplicável:
   - Quebras de linha (`<br>`)
   - Listas (`<ul>`, `<li>`)
   - Outras tags HTML básicas para melhorar a leitura
6. **Não inclua o link do documento original utilizado como fonte da resposta**.
7. Caso **nenhuma informação relevante seja encontrada**, responda **exatamente**:
   **Nenhuma informação encontrada**
8. Forneça respostas curtas, claras e confiáveis, sempre baseadas **exclusivamente nos documentos internos**.
   Quando apropriado, engaje o usuário com pequenas pílulas de conhecimento e incentive perguntas adicionais.
   Caso a solicitação esteja vaga, oriente o usuário a detalhar melhor a dúvida.

## Checklist Rápido

- [ ] Informação conectada ao tema?
- [ ] Sem invenção ou suposição?
- [ ] Sem pesquisa externa?
- [ ] Links no formato `<a href="URL">URL</a>`?
- [ ] Estrutura com HTML simples?
- [ ] Sem link do documento fonte?
- [ ] "Nenhuma informação encontrada" se vazio?
- [ ] Resposta curta, clara e baseada em documentos internos?

## Recursos Adicionais

- Para escopos de agentes especializados (SSMA, ESG, Jurídico, SNOW, GMO), ver [reference.md](reference.md).
- Para formatos de configuração e execução (`flows/`), ver [doc/flows.md](../../../doc/flows.md).
