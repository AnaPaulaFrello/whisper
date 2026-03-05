try:
    from docx import Document
except Exception:  # pragma: no cover - depende de pacote opcional
    Document = None


def md_to_docx_simple(md_text: str, out_path: str):
    """
    Conversão simples: quebra por linhas.
    (Se quiser algo mais sofisticado, dá para evoluir para markdown parser.)
    """
    if Document is None:
        raise RuntimeError(
            "python-docx não está disponível. Instale as dependências com `pip install -r requirements.txt`."
        )

    doc = Document()
    for line in md_text.splitlines():
        line = line.rstrip()
        if not line:
            doc.add_paragraph("")
            continue
        if line.startswith("# "):
            doc.add_heading(line[2:], level=1)
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=2)
        elif line.startswith("### "):
            doc.add_heading(line[4:], level=3)
        else:
            doc.add_paragraph(line)
    doc.save(out_path)
