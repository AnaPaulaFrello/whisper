# Frello – Gerador de Inicial Auxílio-Doença (PDF → Petição)

Fluxo completo para operar no Codex em modo agente:
- extração de texto de PDFs (com fallback OCR quando disponível),
- estruturação do caso em JSON,
- análise médico-funcional,
- estratégia jurídica,
- redação padronizada,
- revisão de consistência,
- saída final em Markdown + DOCX.

## Estrutura
- `inputs/pdfs/`: PDFs administrativos/médicos.
- `inputs/caso_override.yaml`: complemento manual opcional.
- `prompts/*.md`: especialistas por etapa.
- `rules/`: padrão do escritório e checklist.
- `templates/inicial_auxdoenca.md`: molde da petição.
- `src/orchestrator.py`: orquestrador ponta a ponta.

## Como usar
1. Instale dependências:
   ```bash
   pip install -r requirements.txt
   ```
2. Defina sua chave (ou use modo de teste sem LLM):
   ```bash
   export OPENAI_API_KEY="..."
   export OPENAI_MODEL="gpt-5-mini"  # opcional
   ```
3. Coloque os PDFs em `inputs/pdfs/`.
4. Rode:
   ```bash
   python src/orchestrator.py
   ```


### Modo de teste rápido (sem API)
Para validar o pipeline local sem chave/API, rode com mock:
```bash
MOCK_LLM=1 python src/orchestrator.py
```
Nesse modo, o fluxo gera `extracao.md`, `caso.json` e `peca_final.md` com placeholders e pendências explícitas.

## Saídas
- `outputs/extracao.md` (texto extraído por página)
- `outputs/caso.json` (dados estruturados e revisão)
- `outputs/peca_final.md`
- `outputs/peca_final.docx`

## Notas de compliance
- O pipeline força preenchimento com `null`/"não localizado" quando não há evidência.
- OCR depende de binário `tesseract` no sistema; se ausente, o fluxo segue e marca páginas sem texto.
- Se `python-docx` não estiver instalado, o fluxo conclui com Markdown e informa que o DOCX não foi gerado.
- Se `pyyaml` não estiver instalado, o arquivo `caso_override.yaml` é ignorado silenciosamente.
