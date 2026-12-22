"""The owner's topics for the unattended crawl: the file is read strictly, and each topic gets its share of the day's queries
(`docs/specs/population.md`, "The crawl plan"). The topics are the owner's interests: a topic is a line of text, never a command.

The file, `key = value` having no part in it:

    # a comment: a line whose first character, after white space, is a hash
    [core weight=10]        a section: a name and a whole-number weight, one or more of them
    Control theory          a topic: one to a line, under the section above it

A hash inside a topic line stays in the topic (`C#`, `F#`)."""

import os
import re
import stat
from contextlib import closing

from . import KbError, textutil

MAX_BYTES = 256 * 1024
MAX_TOPICS = 5000
MAX_TOPIC = 300
_SECTION = re.compile(r"\[([A-Za-z][A-Za-z0-9_-]{0,39}) weight=([1-9][0-9]{0,5})\]")  # up to 999999: what `crawlqueue` takes as a weight


def _refuse(message):
    return KbError(f"the topics file: {message}")


def read_text(path, what="the topics file"):
    """The text of a small file of the owner's (the topics, the crawl plan), read without following a link or waiting on a pipe, as a
    plain file of at most 256 KB of UTF-8 with no NUL; anything else is a refusal that names `what` and the path."""
    refuse = lambda message: KbError(f"{what}: {message}")  # noqa: E731
    if not isinstance(path, (str, os.PathLike)) or not os.fspath(path):
        raise refuse("the path is not a path")
    shown = textutil.literal(os.fspath(path))
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError as e:
        raise refuse(f"it cannot be opened ({e.strerror}); a link is not followed: {shown}") from None
    except ValueError:  # a NUL character in the path
        raise refuse(f"the path cannot be opened: {shown}") from None
    try:
        info = os.fstat(fd)  # of the file that was opened, before anything is read from it
        if not stat.S_ISREG(info.st_mode):
            raise refuse(f"it is not a plain file: {shown}")
        if info.st_size > MAX_BYTES:
            raise refuse(f"it is over {MAX_BYTES // 1024} KB: {shown}")
        f = os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise
    with closing(f):
        data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise refuse(f"it is over {MAX_BYTES // 1024} KB: {shown}")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise refuse(f"it is not UTF-8 text: {shown}") from None
    if "\x00" in text:
        raise refuse(f"it holds a NUL character: {shown}")
    return text


def read_topics(path):
    """`[(topic, weight, section), ...]` in the order of the file. It is read as `read_text` reads a file, and anything that does not
    fit the form above is a refusal that names the line and does not repeat its text. A topic has control, invisible and direction
    characters removed and its white space made single; one that is empty then, over 300 characters, or the same as an earlier one (in
    any case) is refused; so is a topic before any section, a file with no topic, and one with over 5,000."""
    return parse_topics(read_text(path), textutil.literal(os.fspath(path)))


def parse_topics(text, shown="the topics file"):
    """The same from the text of a file that has been read already (so that what is approved is what is parsed)."""
    topics, seen, section, weight = [], set(), None, None
    for number, raw in enumerate(text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            found = _SECTION.fullmatch(line)
            if not found:
                raise _refuse(f"line {number}: a section line is [name weight=N], a name of up to 40 letters, digits, - or _, "
                              "and a whole number from 1 to 999999")
            section, weight = found.group(1), int(found.group(2))
            continue
        if section is None:
            raise _refuse(f"line {number}: a topic comes before any section")
        topic = textutil.clean(line, len(line))
        if not topic:
            raise _refuse(f"line {number}: the topic has nothing left once hidden characters are removed")
        if len(topic) > MAX_TOPIC:
            raise _refuse(f"line {number}: a topic is at most {MAX_TOPIC} characters")
        if topic.casefold() in seen:
            raise _refuse(f"line {number}: the topic is a repeat of an earlier one")
        if len(topics) >= MAX_TOPICS:
            raise _refuse(f"line {number}: there are over {MAX_TOPICS} topics")
        seen.add(topic.casefold())
        topics.append((topic, weight, section))
    if not topics:
        raise _refuse(f"it holds no topic: {shown}")
    return topics


def _checked(topics):
    if not isinstance(topics, (list, tuple)):
        raise _refuse("the topics are a list of (topic, weight, section)")
    for item in topics:
        if (not isinstance(item, (tuple, list)) or len(item) != 3 or not isinstance(item[0], str) or type(item[1]) is not int
                or item[1] < 1):
            raise _refuse("a topic is (topic, weight, section) with a whole-number weight of at least 1")
    return topics


def shares(topics):
    """`[(topic, share), ...]`: each topic's weight over the sum of the weights, in the order given (the shares add up to 1)."""
    topics = _checked(topics)
    total = sum(item[1] for item in topics)
    return [(item[0], item[1] / total) for item in topics]
