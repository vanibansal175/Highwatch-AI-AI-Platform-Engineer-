from io import BytesIO
from subprocess import run, PIPE
from docx import Document


def command(args, data):
    return run(
        args, input=data, stdout=PIPE, stderr=PIPE, check=True, timeout=60
    ).stdout


def extract(data, kind):
    if kind == "docx":
        d = Document(BytesIO(data))
        lines = [p.text for p in d.paragraphs]
        for table in d.tables:
            rows = [[c.text for c in row.cells] for row in table.rows]
            for row in rows[1:]:
                lines.append(", ".join(f"{k}: {v}" for k, v in zip(rows[0], row)))
        return "\n".join(lines)
    if kind == "txt":
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return data.decode("latin1")
    pages = command(["pdftotext", "-layout", "-", "-"], data).decode().split("\f")
    if not pages[-1].strip():
        pages.pop()
    for i, page in enumerate(pages, 1):
        if not page.strip():
            png = command(
                [
                    "pdftoppm",
                    "-f",
                    str(i),
                    "-singlefile",
                    "-scale-to",
                    "2200",
                    "-png",
                    "-",
                ],
                data,
            )
            pages[i - 1] = command(["tesseract", "stdin", "stdout"], png).decode()
    return "\n".join(pages)
