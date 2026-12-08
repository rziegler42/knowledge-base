"""The converter of a repository's documentation: `kb-repo-docs`, the extractor `extract_repo.py` run as an approved tool in the sandbox.

It reads `repo.tar.gz` from the input folder and writes `blocks.json`, which `convert` checks as it checks the other tools'. The
extractor loads `scan_tool.py` and `extract_text.py` from its own folder, so the entry pins all three: a change to any of them stops it
until the owner approves it again. Run `python3 -m kb describe-tool kb-repo-docs` to print the entry to review and paste into
`approved_tools` in the config. The engine never approves anything itself."""
import os

from . import approvals

NAME = "kb-repo-docs"
VERSION = "0.0.1"  # the label of extract_repo.py with the two files it loads: raised, with a line in the history of ToolVersionTest, whenever any of the three changes
HERE = os.path.dirname(os.path.abspath(__file__))
LOADED = ("scan_tool.py", "extract_text.py")


def entry():
    """The approved-list entry for the repository extractor, run by the interpreter that runs the engine."""
    exe, prefix = approvals.python_runtime()
    script = os.path.join(HERE, "extract_repo.py")
    # -I and -S as for the scan and the text extractor; the sandbox lets it read its pinned files and nothing else of the engine
    return approvals.describe(NAME, VERSION, [exe, "-I", "-S", script, "{input}", "{output}"], reads=[prefix],
                              formats=["repository"], timeout=120, max_output=60_000_000, pin=[script, *(os.path.join(HERE, n) for n in LOADED)])
