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
index that was built under another set is refused until it is built again. A set keeps every rule of the sets before it.

Set 2 (increment B of the plan) adds four rules for what the library holds as blocks and no reader takes for a passage. They are new, so there is no SQL to match: each
was sampled on the real library (100 blocks flagged, taken at random; at most 5 of 100 may be prose) and the tests of `HeadingRuleSetTwoTest` hold blocks from it.
- a row of numbers: six words or more, at most `NUMBER_CHARS` characters, at least 6 of 10 words hold a digit;
- a caption that sits inside a block of numbers (the text of a table that has been run together with its caption): at most `INNER_CHARS` characters, six words or more, at least 2 of 10 words hold a digit, and
  a label, a number and a colon, then a capital letter, that does not follow a sentence end or a word like `in` or `see`;
- a caption with its text: a label, a number and then text, of fewer than `CAPTION_WORDS` spaces and at most `CAPTION_CHARS` characters, where the first word of the text is not a verb (`Table 2.4 shows ...` is a passage);
- a note that starts with a caret and a space, of fewer than `REFERENCE_WORDS` spaces: the note of a web encyclopedia that has lost its link.

Set 3 (increment C) adds one rule for the boilerplate of a page: a block of at most `BOILER_CHARS` characters that holds one of `BOILER_PHRASES` (a cookie notice, a sign-up line, a preview wall, sales copy or
a copyright line), in any case, with white space run together and no letter right before or after. It knows only the block's own text, so a line that a site repeats is named only if a phrase of the list is in it.
Sampled: 241 passages flagged of the library, 100 taken at random, about 3 of them real content.
"""

RULES = 3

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
NUMBER_CHARS = 600        # set 2: a row of numbers is at most this many characters
NUMBER_SHARE = (6, 10)    # set 2: and at least this share of its words (6 of 10) hold a digit
INNER_CHARS = 400         # set 2: a block with a caption inside it is at most this many characters
INNER_SHARE = (2, 10)     # set 2: and at least this share (2 of 10) of its words hold a digit
MIN_WORDS = 6             # set 2: a row of numbers, or a block with a caption inside it, holds at least this many words
CAPTION_CHARS = 700       # set 2: a caption with its text is at most this many characters
CARET = "^ "              # set 2: a note starts with this
INNER_LABELS = ("table", "figure", "fig.", "fig", "tab.")  # set 2: the label of a caption inside a block, in any case
PROSE_AFTER = frozenset("""shows show showed shown is are was were be can could may might will would should must has have had gives give given lists list
summarizes summarises presents present illustrates illustrate depicts depict describes describe contains contain reports report compares compare provides provide displays
display demonstrates demonstrate indicates indicate plots plot reveals reveal specifies specify evaluates evaluate defines define identifies identify and or but of in to for
with from at on by as that which where when while if see compare also gives reads read refers refer represents represent lists""".split())  # the first word of a text that follows a label and a number in a sentence, not in a caption
FUNCTION_BEFORE = frozenset("in of to see and from by with for at on the shown given as that than or are is its this these those per a an".split())  # a word before an inner label that makes it part of a sentence
BOILER_CHARS = 300       # set 3: boilerplate is at most this many characters
BOILER_PHRASES = ("we use cookies", "uses cookies", "accept cookies", "accept all cookies", "cookie policy", "cookie preferences", "cookie settings", "subscribe to our", "sign up for free", "sign up to",
                  "create a free account", "you have full access", "preview is currently unavailable", "download the app", "download today", "free to play", "all rights reserved", "all right reserved", "drm free",
                  "loading free ebooks", "download research papers for free", "privacy policy", "click here", "add to cart", "buy now", "free shipping", "follow us on")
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


def _digit_words(words):
    return sum(1 for word in words if any(c in _DIGITS for c in word))


def _caption_text(trimmed):
    """Set 2: `trimmed` starts with a label, a space, a number token (an optional letter, a digit, digits, full stops and hyphens, an optional lower case letter) and a white space (a line break in the index, often), and the word after it is not one of `PROSE_AFTER`."""
    low = _lower(trimmed[:START_CHARS])
    for label in CAPTION_LABELS:
        if not low.startswith(label + " "):
            continue
        rest = trimmed[len(label) + 1:len(label) + 1 + CAPTION_TOKEN + 1]
        at = 1 if rest[:1].isascii() and rest[:1].isalpha() else 0
        if rest[at:at + 1] == "" or rest[at] not in _DIGITS:
            continue
        end = at + 1
        while end < len(rest) and (rest[end] in _DIGITS or rest[end] in ".-"):
            end += 1
        if end < len(rest) and rest[end].isascii() and rest[end].islower():
            end += 1
        if rest[end:end + 1] == "" or rest[end] not in WHITE or rest[end - 1] == ".":   # a token that ends in a full stop is a sentence end: set 1 decides it
            continue
        after = trimmed[len(label) + 1 + end + 1:].split(None, 1)
        if not after or after[0].lower().strip(".,;:()") in PROSE_AFTER:
            return False
        return True
    return False


def _inner_caption(text):
    """Set 2: a label between two white spaces (the cells of a table are set apart by line breaks), a number that starts with a digit, a colon, one white space and a capital letter, not after a sentence end or a function word."""
    low = _lower(text)
    for label in INNER_LABELS:
        at = low.find(label)
        while at >= 0:
            i = at + len(label) + 1
            if at > 0 and text[at - 1] in WHITE and text[at + len(label):i] != "" and text[i - 1] in WHITE:
                j = i
                while j < len(text) and (text[j] in _DIGITS or text[j] in ".-" or (j > i and text[j].isascii() and text[j].islower())):
                    j += 1
                if j > i and text[i] in _DIGITS and text[j:j + 1] == ":" and text[j + 1:j + 2] in WHITE and "A" <= text[j + 2:j + 3] <= "Z":
                    before = text[:at].split()
                    prev = before[-1].lower().strip(".,;:()") if before else ""
                    if before and before[-1].rstrip(CLOSERS)[-1:] not in SENTENCE_MARKS and prev not in FUNCTION_BEFORE:
                        return True
            at = low.find(label, at + 1)
    return False


def _set_two(text, trimmed):
    """The four rules that set 2 adds. Counts are of the whole text: there is no SQL for these to match."""
    if trimmed.startswith(CARET) and trimmed.count(" ") < REFERENCE_WORDS:
        return True
    if len(trimmed) <= CAPTION_CHARS and trimmed.count(" ") < CAPTION_WORDS and _caption_text(trimmed):
        return True
    if len(text) <= INNER_CHARS or len(text) <= NUMBER_CHARS:
        words = text.split()
        if len(words) >= MIN_WORDS:
            digits = _digit_words(words)
            if len(text) <= NUMBER_CHARS and digits * NUMBER_SHARE[1] >= NUMBER_SHARE[0] * len(words):
                return True
            if len(text) <= INNER_CHARS and digits * INNER_SHARE[1] >= INNER_SHARE[0] * len(words) and _inner_caption(text):
                return True
    return False


def _boilerplate(trimmed):
    """Set 3: a short block that holds a phrase of `BOILER_PHRASES` that no letter touches."""
    if len(trimmed) > BOILER_CHARS:
        return False
    low = " ".join(_lower(trimmed).split())
    for phrase in BOILER_PHRASES:
        at = low.find(phrase)
        while at >= 0:
            if (at == 0 or not low[at - 1].isalpha()) and not low[at + len(phrase):at + len(phrase) + 1].isalpha():
                return True
            at = low.find(phrase, at + 1)
    return False


def heading(text, rules=None):
    """1 when the block of text is a heading, a caption, a table row, a line of a contents list or a reference entry, which ranks after the passages, and 0 for a passage.
    `rules` is the number of the rule set (from 1) and is `RULES` when it is none: the default is read when the function is called, and is not fixed when it is defined."""
    rules = RULES if rules is None else rules
    if type(rules) is not int or rules < 1 or rules > RULES:
        raise ValueError(f"the number of the rule set is a whole number from 1 to {RULES}")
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
    if rules >= 2 and _set_two(text, trimmed):
        return 1
    if rules >= 3 and _boilerplate(trimmed):
        return 1
    return 0
