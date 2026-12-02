import argparse
from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class Chunk:
    source: str
    section: str
    number: int
    text: str


def load_chunks(directory: Path, limit: int = 320) -> list[Chunk]:
    """Load the UTF-8 Markdown files in the knowledge directory."""
    if limit < 1:
        raise ValueError("limit must be positive")

    chunks = []
    for path in sorted(directory.glob("*.md")):
        text = path.read_text(encoding="utf-8").strip()
        sections = re.split(r"(?m)^##[ \t]+([^\n]+)\n?", text)
        number = 0
        for section, content in zip(["正文", *sections[1::2]], sections[::2]):
            pending = ""
            for paragraph in re.split(r"\n[ \t]*\n", content.strip()):
                if not paragraph.strip():
                    continue
                for offset in range(0, len(paragraph), limit):
                    part = paragraph[offset:offset + limit]
                    if pending and len(pending) + 2 + len(part) > limit:
                        number += 1
                        chunks.append(Chunk(path.name, section.strip(), number, pending))
                        pending = ""
                    pending = f"{pending}\n\n{part}" if pending else part
            if pending:
                number += 1
                chunks.append(Chunk(path.name, section.strip(), number, pending))
    return chunks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="加载并预览制造业知识库分片")
    parser.add_argument("directory", type=Path, nargs="?", default=Path(__file__).parent / "knowledge")
    args = parser.parse_args()
    chunks = load_chunks(args.directory)
    if not chunks:
        parser.error(f"{args.directory} 中没有可用于分片的 Markdown 内容")
    for chunk in chunks:
        print(f"{chunk.source} · {chunk.section} · #{chunk.number} · {len(chunk.text)} 字符")
        print(chunk.text)
        print()
