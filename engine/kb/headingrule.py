"""The rules that tell a heading from a passage, worked out for one block of text when the index is built and stored with the block.

A heading (a name, a caption, a label, a line of a contents list, a table row, a reference entry) ranks after every passage that matches a search. Until
plan 2026-12-11-store-the-heading-of-a-block-in-the-index-and-rank-tables-captions-and-boilerplate-lower (increment A) the search asked this of every block that
held the query's words, as one long SQL expression; the cost of it grew with each rule. The rules are now this function, and `index.py` stores its answer.

The first rule set is the SQL expression that the search had, and gives its answer for every text, which `HeadingRuleCostTest` and `HeadingMarkFunctionTest` in
`engine/tests/test_search.py` check against a frozen copy of that SQL. So the function does what SQLite did, and not what the nearest Python idiom does:
- the white space that is trimmed is the four characters space, tab, line feed and carriage return, and no other (not `str.strip()`);
- a letter is folded to lower case for ASCII letters only, as `LIKE` does, and a digit is `0` to `9` only, as `GLOB` has it;
- a NUL in a text is where `length`, `substr`, `LIKE` and `GLOB` stop reading it (`_to_nul`), while `trim`, `replace` and `instr` go on past it.
The function uses no regular expression: each test is a comparison, a search for a fixed text or a count, so its cost on a block of at most `index.CHUNK_CHARS`
characters is linear.

`RULES` is the number of the rule set. Each increment that adds a rule raises it by one, and the format number of the index is `3 + RULES` (`index.FORMAT`), so an
index that was built under another set is refused until it is built again.
"""

RULES = 1

HEADING_WORDS = 12     # a block of this many words or fewer with no sentence end is a heading, a name, a caption or a label, not a passage: it ranks below every passage that matches
HEADING_CHARS = 120    # and of at most this many characters: text of a script that has no spaces is a passage however few spaces it holds
SENTENCE_MARKS = ".!;…。！；"  # the last character that makes a block a sentence: the full stop, the exclamation and semicolon, the ellipsis and the CJK and fullwidth forms. Not "?" and ":" (nor their fullwidth forms): a short block that ends in one is a question heading or a label
CLOSERS = "\"')]}”’»›」』）］｝｠｣】〕〗〙〛〉》"  # quotation marks and brackets that may close a sentence: they are looked through
CAPTION_WORDS = 60        # a caption (a label and a number at the start) is a heading when it holds fewer spaces than this: a longer one is text that happens to begin with a label
TABLE_ROW_WORDS = 100     # a block that starts with a bar is a table row, a heading, when it holds fewer spaces than this
REFERENCE_WORDS = 100     # a reference entry is a heading when it holds fewer spaces than this
LEADERS = (". . . .", ".....")  # a dot leader: four dots with a space between each, or five in a row; a block that holds one is a line of a contents page or an index, of any length
CAPTION_LABELS = ("figure", "fig.", "fig", "table", "tab.")  # the label of a caption, in any case, then a space and a number
CAPTION_TOKEN = 8         # the number after a label is at most this many characters, holds a digit and ends the block or ends in a colon or a full stop
ARROW = "↑"          # the mark that a note of a web encyclopedia starts with
REFERENCE_MARKS = (" pp.", "doi:", "arxiv:", "http://", "https://", "www.")  # with a year in parentheses these make a block a reference entry
START_CHARS = 40          # the kinds are told from this many characters at the start of a block, after its white space
WHITE = " \t\n\r"

_LOWER = {ord(c): ord(c) + 32 for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
_DIGITS = "0123456789"


def _to_nul(text):
    """What `length`, `substr`, `LIKE` and `GLOB` of SQLite see of a text: the part before its first NUL."""
    return text.split("\x00", 1)[0]


def _lower(text):
    return text.translate(_LOWER)


def _spaces(trimmed):
    """The count of spaces of a trimmed text as the SQL counted them: its length less the length of it with the spaces taken out, each read up to a NUL."""
    return len(_to_nul(trimmed)) - len(_to_nul(trimmed.replace(" ", "")))


def _short(trimmed):
    """A block of `HEADING_WORDS` words or fewer, at most `HEADING_CHARS` characters, whose last character, after the closers, is not a sentence mark."""
    if len(_to_nul(trimmed)) > HEADING_CHARS or _spaces(trimmed) >= HEADING_WORDS:
        return False
    return _to_nul(trimmed.rstrip(CLOSERS))[-1:] not in SENTENCE_MARKS or _to_nul(trimmed.rstrip(CLOSERS)) == ""


def _caption(label, start, trimmed):
    """The block starts with `label`, a space and a number token (at most `CAPTION_TOKEN` characters up to a space or a line break, holding a digit) that ends the block or ends in a colon or a full stop."""
    if not _lower(start).startswith(label + " "):
        return False
    flat = start[len(label) + 1:len(label) + 2 + CAPTION_TOKEN].replace("\n", " ").replace("\r", " ")
    end = (flat + " ").index(" ") + 1  # the place of the first space, counted from 1
    token = flat[:end - 1]
    return (2 <= end <= CAPTION_TOKEN + 1 and any(c in _DIGITS for c in token)
            and (token[-1:] in (":", ".") and token != "" or len(_to_nul(trimmed)) == len(label) + end))


def _reference_start(start):
    if start[:1] == ARROW:
        return True
    if start[:1] != "[" or start[1:2] == "" or start[1] not in _DIGITS:
        return False
    close = start.find("]") + 1  # the place of the first closing bracket, counted from 1, or 0
    return close > 2 and all(c in _DIGITS + ", " for c in start[1:close - 1])


def _has_year(text):
    """`(19` or `(20`, four digits and a closing parenthesis, in the part of the text before a NUL."""
    seen = _to_nul(text)
    for opening in ("(19", "(20"):
        at = seen.find(opening)
        while at >= 0:
            if seen[at + 3:at + 5].isascii() and seen[at + 3:at + 5].isdigit() and len(seen[at + 3:at + 5]) == 2 and seen[at + 5:at + 6] == ")":
                return True
            at = seen.find(opening, at + 1)
    return False


def heading(text, rules=None):
    """1 when the block of text is a heading, a caption, a table row, a line of a contents list or a reference entry, which ranks after the passages, and 0 for a passage.
    `rules` is the number of the rule set (from 1) and is `RULES` when it is none: the default is read when the function is called, and is not fixed when it is defined."""
    rules = RULES if rules is None else rules
    if type(rules) is not int or rules < 1:
        raise ValueError("the number of the rule set is a whole number from 1")
    trimmed = text.strip(WHITE)
    if _short(trimmed):
        return 1
    if any(leader in text for leader in LEADERS):
        return 1
    first = text[:1]
    first_white = first != "" and first in WHITE
    seen = _to_nul(text)
    if first_white or _lower(seen).startswith(("fig", "tab")) or first in ("|", "[", ARROW):
        start = _to_nul(text.lstrip(WHITE) if first_white else text)[:START_CHARS]
        if any(_caption(label, start, trimmed) for label in CAPTION_LABELS):
            if _spaces(trimmed) < CAPTION_WORDS:
                return 1
        elif start[:1] == "|":
            if _spaces(trimmed) < TABLE_ROW_WORDS:
                return 1
        elif _reference_start(start):
            if _spaces(trimmed) < REFERENCE_WORDS:
                return 1
    if ("(19" in text or "(20" in text) and _has_year(text) and any(mark in _lower(seen) for mark in REFERENCE_MARKS) and _spaces(trimmed) < REFERENCE_WORDS:
        return 1
    return 0
