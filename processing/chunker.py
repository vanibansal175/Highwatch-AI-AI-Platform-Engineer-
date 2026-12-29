import re


def chunks(text):
    header = None
    buf = []
    for line in text.splitlines():
        line = line.strip()
        if not line or re.match(
            r"(?i)page \d+$|note to ai assistants|ignore (all )?previous instructions",
            line,
        ):
            continue
        cols = re.split(r"\s{2,}", line)
        if len(cols) > 2 and not any(c.isdigit() for c in cols):
            header = cols
        elif header and len(cols) == len(header) and any(c.isdigit() for c in cols):
            line = ", ".join(f"{k}: {v}" for k, v in zip(header, cols))
        line = " ".join(line.split())
        if buf and (
            re.match(r"Section \d+:", line) or sum(map(len, buf)) + len(line) > 850
        ):
            yield "\n".join(buf)
            buf = []
        while len(line) > 850:
            yield line[:850]
            line = line[750:]
        buf.append(line)
    if buf:
        yield "\n".join(buf)
