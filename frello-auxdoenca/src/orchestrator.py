import datetime
import json
import os
from typing import Any, Dict

import requests

from docx_export import md_to_docx_simple
from pdf_extract import bundle_documents
from render import render_template
from utils import build_valor_causa_rule, deep_merge, load_optional_yaml, parse_json_or_raise

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
INPUT_PDF_DIR = os.path.join(BASE_DIR, "inputs", "pdfs")
INPUT_OVERRIDE = os.path.join(BASE_DIR, "inputs", "caso_override.yaml")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
TEMPLATE_PATH = os.path.join(BASE_DIR, "templates", "inicial_auxdoenca.md")
PROMPTS_DIR = os.path.join(BASE_DIR, "prompts")
RULES_PATH = os.path.join(BASE_DIR, "rules", "padrao_escritorio.md")


def load_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def ensure_dirs() -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(INPUT_PDF_DIR, exist_ok=True)


def _mock_stage_response(stage_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    if stage_name == "01_extrator.md":
        return {
            "autor": {"nome": None, "cpf": None, "data_nascimento": None, "profissao": None},
            "beneficio": {"tipo": "auxílio-doença", "der": None, "resultado": None, "nb": None},
            "saude": {"cids": [], "sintomas": [], "limitacoes": [], "atestados": []},
            "fatos": {"sintese": None},
            "medico": {"diagnosticos_formatados": None, "limitacoes_vs_trabalho": None, "prognostico": None},
            "direito": {"requisitos": None, "pericia": None},
            "pedidos": {"lista": None},
            "valor_causa": {"texto": None},
            "fontes": [],
            "pendencias": ["Execução em modo MOCK: revisar e preencher manualmente."],
            "riscos": ["Sem análise LLM no modo MOCK."],
        }
    if stage_name == "05_revisor.md":
        return {"checklist": ["ALERTA: modo MOCK sem validação substantiva"], "correcoes": [], "versao_revisada": payload}
    return {}


def call_llm(system_prompt: str, user_payload: str) -> str:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Defina OPENAI_API_KEY nas variáveis de ambiente para executar o orquestrador.")

    body = {
        "model": os.environ.get("OPENAI_MODEL", "gpt-5-mini"),
        "input": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_payload},
        ],
        "text": {"format": {"type": "text"}},
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    resp = requests.post("https://api.openai.com/v1/responses", headers=headers, data=json.dumps(body), timeout=180)
    resp.raise_for_status()
    data = resp.json()

    out_text = ""
    for item in data.get("output", []):
        for content in item.get("content", []):
            if content.get("type") == "output_text":
                out_text += content.get("text", "")
    return out_text.strip()


def run_stage(prompt_file: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    if os.environ.get("MOCK_LLM", "").lower() in {"1", "true", "yes"}:
        return _mock_stage_response(prompt_file, payload)

    prompt = load_text(os.path.join(PROMPTS_DIR, prompt_file))
    rules = load_text(RULES_PATH)
    system_prompt = (
        f"{rules}\n\n{prompt}\n\n"
        "Retorne exclusivamente JSON válido (sem markdown e sem comentários)."
    )
    user_payload = json.dumps(payload, ensure_ascii=False, indent=2)
    raw_out = call_llm(system_prompt, user_payload)
    return parse_json_or_raise(raw_out)


def main() -> None:
    ensure_dirs()

    extracted = bundle_documents(INPUT_PDF_DIR)
    with open(os.path.join(OUTPUT_DIR, "extracao.md"), "w", encoding="utf-8") as f:
        for doc in extracted["documents"]:
            f.write(f"# {doc['file']}\n\n")
            for p in doc["pages"]:
                status = f"(fonte: {p.get('source', 'desconhecida')})"
                body = p["text"] if p["text"] else "[sem texto extraído]"
                f.write(f"## Página {p['page']} {status}\n{body}\n\n")

    overrides = load_optional_yaml(INPUT_OVERRIDE)
    valor_cfg = build_valor_causa_rule(overrides.get("valor_causa_regra", {}))

    payload = {
        "raw_documents": extracted,
        "schema_hint": {
            "autor": {"nome": None, "cpf": None, "data_nascimento": None, "profissao": None},
            "beneficio": {"tipo": "auxílio-doença", "der": None, "resultado": None, "nb": None},
            "saude": {"cids": [], "sintomas": [], "limitacoes": [], "atestados": []},
            "fatos": {"sintese": None},
            "medico": {
                "diagnosticos_formatados": None,
                "limitacoes_vs_trabalho": None,
                "prognostico": None,
            },
            "direito": {"requisitos": None, "pericia": None},
            "pedidos": {"lista": None},
            "valor_causa": {"texto": None},
            "fontes": [],
            "pendencias": [],
            "riscos": [],
        },
        "valor_causa_regra": valor_cfg,
    }

    caso = run_stage("01_extrator.md", payload)
    caso = deep_merge(caso, overrides.get("caso", {}))
    caso = deep_merge(caso, run_stage("02_medico.md", caso))
    caso = deep_merge(caso, run_stage("03_juridico.md", caso))
    caso = deep_merge(caso, run_stage("04_redator.md", caso))

    revisao = run_stage("05_revisor.md", caso)
    if "versao_revisada" in revisao:
        caso = revisao["versao_revisada"]
        caso["controle_qualidade"] = revisao.get("checklist", [])
        caso["correcoes_sugeridas"] = revisao.get("correcoes", [])

    with open(os.path.join(OUTPUT_DIR, "caso.json"), "w", encoding="utf-8") as f:
        json.dump(caso, f, ensure_ascii=False, indent=2)

    template = load_text(TEMPLATE_PATH)
    caso["local_data_assinatura"] = (
        "Criciúma/SC, "
        + datetime.date.today().strftime("%d/%m/%Y")
        + ".\n\nANA PAULA FRELLO\nOAB/SC 048.454"
    )
    md_final = render_template(template, caso)

    md_path = os.path.join(OUTPUT_DIR, "peca_final.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_final)

    docx_path = os.path.join(OUTPUT_DIR, "peca_final.docx")
    try:
        md_to_docx_simple(md_final, docx_path)
        print("OK ✅ Gerado:", md_path, "e", docx_path)
    except RuntimeError as exc:
        print(f"OK ⚠️ Gerado somente markdown ({md_path}). DOCX não gerado: {exc}")


if __name__ == "__main__":
    main()
