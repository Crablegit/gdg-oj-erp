from pathlib import Path


def read_env_file(path):
    """Đọc các dòng KEY=VALUE trong tệp .env, bỏ qua dòng trống, chú thích và giá trị trống."""
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return {}
    # Notepad and PowerShell on Windows may save UTF-8 with a BOM, or UTF-16.
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig", "replace")
    values = {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].strip()
        if key and value:
            values[key] = value
    return values
