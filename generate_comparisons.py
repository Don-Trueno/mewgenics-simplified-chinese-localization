import csv
import re
from typing import List, Dict
from pathlib import Path

P = Path(__file__).parent

INPUT_NAME= ["combined.csv", "butchquests_dlc.csv"]
OUTPUT_NAME= ["sections", "butchquests_dlc"]

def parse_encoding(path: Path) -> str:
    raw = path.read_bytes()
    encodings = ["gb18030", "utf-8-sig", "utf-8", "cp936", "latin-1"]
    for enc in encodings:
        try:
            text = raw.decode(enc)
            if "\ufffd" not in text:
                return text
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def sanitize_cells(value: str) -> str:
    if value is None:
        return ""
    # 处理 BOM、制表符、ZWSP、字连接符
    text = value.strip().replace("\ufeff", "")
    text = text.replace("\r", "").replace("\u200b", "").replace("\u2060", "")
    return text


def section_title(raw_comment: str) -> str:
    value = raw_comment.strip()
    if not value:
        return ""
    value = value.lstrip("/")
    value = value.strip(" ")
    value = value.replace("_", " ")
    return f"## {value}"


def item_group(key: str) -> str:
    # 例：
    #     ABILITY_BLOCK_NAME -> ABILITY_BLOCK
    #     ABILITY_BLOCK_DESC -> ABILITY_BLOCK
    #     ABILITY_BLOCK2_DESC -> ABILITY_BLOCK
    #     NPC_BEANIES_INTRO_1 -> NPC_BEANIES_INTRO
    # 可以把相关的条目放在同个“块”里

    if not key:
        return ""

    normalized = key.strip()
    normalized = re.sub(
        r"(?:_NAME|_DESC|_\d+|\d+_DESC|\d+_NAME)$", "", normalized)
    normalized = re.sub(
        r"(?:_NAME|_DESC|_\d+|\d+_DESC|\d+_NAME)$", "", normalized)
    return normalized


def parse_csv_rows(path: Path) -> List[Dict]:
    text = parse_encoding(path)
    rows = list(csv.reader(text.splitlines()))
    if not rows:
        return []

    header = rows[0]
    index = {name.strip(): idx for idx, name in enumerate(header)}
    key_idx = index.get("KEY")
    en_idx = index.get("en")
    zh_idx = index.get("zh-cn")

    if key_idx is None:
        raise ValueError("CSV header is missing the KEY column.")

    sections = []
    current_section = {"title": "general", "entries": []}

    for row in rows[1:]:
        if not row or all(sanitize_cells(cell) == "" for cell in row):
            continue

        first_cell = sanitize_cells(row[0]) if row else ""
        if first_cell.startswith("//"):
            if current_section["entries"]:
                sections.append(current_section)
            current_section = {"title": sanitize_cells(
                first_cell).lstrip("/"), "entries": []}
            continue

        if key_idx >= len(row):
            continue

        key = sanitize_cells(row[key_idx])
        if not key:
            continue

        en = sanitize_cells(
            row[en_idx]) if en_idx is not None and en_idx < len(row) else ""
        zh = sanitize_cells(
            row[zh_idx]) if zh_idx is not None and zh_idx < len(row) else ""

        if not en:
            continue

        current_section["entries"].append({
            "key": key,
            "en": en,
            "zh": zh,
        })
    if current_section["entries"]:
        sections.append(current_section)

    return sections


def render_single_entry(entry: Dict[str, str]):
    key = entry["key"]
    en = entry["en"]
    zh = entry["zh"]
    return [
        f"""`{key}`\n
English: {en or '—'}\n
简体中文: {zh or '—'}\n""",
    ]


def render_section(section_title_text:str, entries: List[Dict[str,str]]):
    lines = [f"# {section_title_text}", ""]
    last_group = None

    for idx, entry in enumerate(entries):
        key = entry["key"]
        group = item_group(key)

        if idx > 0:
            lines.append("")
        if last_group is not None and group != last_group:
            lines.append("----")

        lines.extend(render_single_entry(entry))
        last_group = group

    return "\n".join(lines).rstrip() + "\n"


def build_filename(title: str, used_names: dict) -> str:
    base = re.sub(r"[^A-Za-z0-9_\-\.]+", "_",
                  title.strip()).strip("._") or "section"
    index = used_names.get(base, 0)
    used_names[base] = index + 1
    if index == 0:
        return base + ".md"
    return f"{base}_{index}.md"


def main():
    for input_name, output_name in zip(INPUT_NAME, OUTPUT_NAME):
        INPUT_FILE = P / input_name
        OUTPUT_DIR = P / output_name

        sections = parse_csv_rows(INPUT_FILE)
        OUTPUT_DIR.mkdir(exist_ok=True)
        used_names = {}

        for section in sections:
            title = section["title"]
            file_name = build_filename(title, used_names)
            output_path = OUTPUT_DIR / file_name
            content = render_section(title, section["entries"])
            output_path.write_text(content, encoding="utf-8")
            print(f"Generated: {output_path}")


if __name__ == "__main__":
    main()
