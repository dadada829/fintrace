"""逐字截取已定位的开发样本源表，形成可离线回归的真实输入。"""

import hashlib
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Capture(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.source = source
        self.offsets = [0]
        for line in source.splitlines(keepends=True):
            self.offsets.append(self.offsets[-1] + len(line))
        self.stack = []
        self.ordinal = 0
        self.tables = {}

    def absolute_position(self):
        line, col = self.getpos()
        return self.offsets[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.stack.append((self.ordinal, self.absolute_position()))
            self.ordinal += 1

    def handle_endtag(self, tag):
        if tag == "table" and self.stack:
            ordinal, start = self.stack.pop()
            end = self.source.index(">", self.absolute_position()) + 1
            self.tables[ordinal] = self.source[start:end]


def main() -> int:
    for source_path, ordinals in (
        ("html/msft-10k.htm", [18, 23, 25, 26]),
        ("html-new/gs-10k.htm", [232]),
    ):
        path = ROOT / "backend/var/samples" / source_path
        data = path.read_bytes()
        capture = Capture(data.decode("utf-8"))
        capture.feed(capture.source)
        for ordinal in ordinals:
            name = f"{path.stem}-{ordinal}.json"
            fixture = {
                "source": str(path.relative_to(ROOT)).replace("\\", "/"),
                "source_sha256": hashlib.sha256(data).hexdigest(),
                "table_ordinal": ordinal,
                "html": capture.tables[ordinal],
            }
            target = ROOT / "backend/tests/fixtures/p1" / name
            target.write_text(
                json.dumps(fixture, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(
                json.dumps(
                    {
                        "fixture": name,
                        "source_sha256": fixture["source_sha256"],
                        "ordinal": ordinal,
                        "html_sha256": hashlib.sha256(fixture["html"].encode()).hexdigest(),
                    },
                    ensure_ascii=False,
                )
            )
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
