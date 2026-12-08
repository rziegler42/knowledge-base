"""The converter of a repository's documentation: the README and the documentation files of a repository's archive as blocks.

    python -I -S extract_repo.py INPUT_DIR OUTPUT_DIR

It reads INPUT_DIR/repo.tar.gz and writes OUTPUT_DIR/blocks.json, the form the HTML extractors write. It runs inside the sandbox of
the tool runner, so it imports nothing from the engine. It loads two files from its own folder by their exact paths, which its approval
pins with it and the runner checks before every run: the scan tool (`scan_tool.py`), whose reader it reads the archive with, and the
text extractor (`extract_text.py`), whose rules it makes the blocks with. So it reads exactly the members, the documentation files, the
order and the caps that the scan read, and refuses, with no output, an archive that the crawl always holds (`REFUSE`); it never uses
another tar reader. Each documentation file becomes a heading of level 1 that names its path below the top folder, then the file's
blocks, its headings one level down. Code and every other file give nothing, and nothing is unpacked to disk. The book keeps its own
title (owner/repo)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
INPUT = "repo.tar.gz"
# the scan's kinds that refuse an archive: those the crawl always holds (`crawlsteps.ALWAYS_HOLD`, which a test holds equal)
REFUSE = frozenset({"archive_unsafe_path", "archive_outside_top", "archive_special_member", "archive_too_many_members", "archive_too_large", "archive_ratio",
                    "archive_header_too_large", "archive_bad_gzip", "archive_bad_tar", "archive_unfinished"})
MAX_BLOCKS = 150_000  # for the whole repository, as `extract_text.MAX_BLOCKS` is for one file
MAX_PATH = 1_000      # the longest path heading: a pax path may be 64 KB, and 200 of them would pass the output's cap


def _load(name):
    """The module in HERE/<name>.py, compiled from its source (never from a cached file) into a module of its own."""
    path = os.path.join(HERE, name + ".py")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        source = f.read()
    module = type(sys)(name)
    module.__file__ = path
    exec(compile(source, path, "exec"), module.__dict__)
    return module


scan_tool = _load("scan_tool")
extract_text = _load("extract_text")


class Refused(Exception):
    """The archive is one the crawl always holds; `kinds` says why."""

    def __init__(self, kinds):
        super().__init__(", ".join(kinds))
        self.kinds = kinds


def _path_text(rel):
    """A path as text: a byte that was not UTF-8 (kept by the reader as a lone surrogate) becomes U+FFFD, control characters go, white space becomes one space, and the text is cut to `MAX_PATH`."""
    text = rel.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
    text = "".join(c for c in text if c.isspace() or not (ord(c) < 32 or 0x7F <= ord(c) < 0xA0))
    return " ".join(text.split())[:MAX_PATH]


def extract(f):
    """The blocks.json object for the archive that the file object `f` reads, or `Refused`."""
    docs = []
    caveats = scan_tool.scan_archive(f, on_doc=lambda rel, doc, data: docs.append((rel, doc, data)))
    refused = sorted({c["kind"] for c in caveats} & REFUSE)
    if refused:
        raise Refused(refused)
    blocks, truncated = [], False
    for rel, doc, data in docs:
        made = extract_text.extract(data, doc == "markdown")
        truncated = truncated or made["truncated"]
        own = [dict(b, level=min(b["level"] + 1, 6)) if b["kind"] == "heading" else b for b in made["blocks"]]     # the file's headings one level below its path
        for block in [{"kind": "heading", "level": 1, "text": _path_text(rel)}] + own:
            if len(blocks) >= MAX_BLOCKS:
                return {"format": 1, "truncated": True, "blocks": blocks}
            blocks.append(block)
    return {"format": 1, "truncated": truncated, "blocks": blocks}


def main(argv):
    inp, out = argv[1], argv[2]
    if INPUT not in os.listdir(inp):
        sys.stderr.write("the input must hold repo.tar.gz\n")
        return 2
    fd = os.open(os.path.join(inp, INPUT), os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        try:
            result = extract(f)
        except Refused as e:
            sys.stderr.write(f"the archive is refused by the scan's rules: {e}\n")
            return 3
    with open(os.path.join(out, "blocks.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
