"""The converter of plain text and Markdown: `kb-text`, the extractor `extract_text.py` run as an approved tool in the sandbox.

It reads `text.md` or `text.txt` from the input folder and writes `blocks.json`, which `convert` checks as it checks the HTML tools'.
Run `python3 -m kb describe-tool kb-text` to print the entry to review and paste into `approved_tools` in the config. The engine never
approves anything itself."""
import os

from . import approvals

NAME = "kb-text"
VERSION = "0.0.1"  # the label of extract_text.py: raised, with a line in the history of ToolVersionTest, whenever the script changes
HERE = os.path.dirname(os.path.abspath(__file__))


def entry():
    """The approved-list entry for the text extractor, run by the interpreter that runs the engine."""
    exe, prefix = approvals.python_runtime()
    script = os.path.join(HERE, "extract_text.py")
    # -I and -S as for the scan and the plain HTML extractor: no environment, no user site and no `site` module. It needs only the standard library.
    return approvals.describe(NAME, VERSION, [exe, "-I", "-S", script, "{input}", "{output}"], reads=[prefix],
                              formats=["text"], timeout=120, max_output=60_000_000, pin=[script])
