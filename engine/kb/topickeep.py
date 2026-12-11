"""The judge's second test, for the books of an agent topic (the decision `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically`; the plan of the same date, Increment C).

A book that an agent topic brought in and that no shelf is close enough to is kept when it is close enough to **its topic**: the cosine of the embedding of its title and first 1,500 characters (the vector the
shelf test already made) with the embedding of the topic's text or of one of its test questions, whichever is nearest, reaches the plan's `topic_keep_closeness`. The key is empty by default, and **with it empty
nothing here is read or called**. It is the cut-off of this test alone and is not `loaded_closeness`: that is a cosine of a test question against a card, in the card-embed space.

`load(index_root, now)` reads the agent topics store once per run, read only and never upgraded, and returns a `Keeper` or `(None, a fixed sentence)` when the store cannot be read. A row is an **agent row** when
`agenttopics.key_of` of the topic on its `crawl_found` event is the key of a topic in the store, whether or not the topic has since ended or been removed; a seed topic, an unknown text and a book with no topic are not.
The topic's embeddings (its text and its questions, each made plain and cut to 300 characters) are made once per run, in one call of the entry of `place-embed`, and kept for it. This module makes no call of its own:
the judge gives it the function that embeds."""
import math

from . import KbError, agenttopics

CUT = 300                                  # characters of a topic's text or of a question that are embedded
UNREADABLE = "the store of agent topics could not be read, so no row is judged by its topic in this run"


class Keeper:
    """The agent topics of one run, with their embeddings made when first needed. `cut` is the plan's `topic_keep_closeness`; `floor` is the plan's `topic_floor_closeness` (None when empty): a book of an agent
    topic under it is weeded, whatever shelf would keep it (the decision `2026-12-10-an-agent-topic-book-must-also-reach-a-floor-closeness-to-its-topic`). `keeps` is False when only the floor is set: then `cut`
    holds the floor, is never compared, and the floor never keeps a book, it only weeds one."""

    def __init__(self, cut, topics, floor=None, keeps=True):
        if type(cut) not in (int, float) or isinstance(cut, bool) or not math.isfinite(cut) or not 0 <= cut <= 1:
            raise KbError("the cut-off of the topic test is a number from 0 to 1")
        if floor is not None and (type(floor) not in (int, float) or isinstance(floor, bool) or not math.isfinite(floor) or not 0 <= floor <= 1):
            raise KbError("the floor of the topic test is a number from 0 to 1")
        self.cut = float(cut)
        self.floor = None if floor is None else float(floor)
        self.keeps = bool(keeps)
        self.topics = topics                # {key: (text, [questions])}
        self._vectors = {}

    def key(self, topic):
        """The key of a topic text that is an agent topic of the store, or None."""
        if not isinstance(topic, str) or not topic:
            return None
        key = agenttopics.key_of(topic)
        return key if key in self.topics else None

    def closeness(self, key, vector, embed_texts, plain):
        """The nearest cosine of `vector` (a unit vector of the book's text) to the topic `key` and its questions. `embed_texts(texts)` returns one unit vector for each text; `plain(text, limit)` makes a text plain."""
        vectors = self._vectors.get(key)
        if vectors is None:
            text, questions = self.topics[key]
            texts = [plain(t, CUT) for t in [text] + list(questions)]
            vectors = self._vectors[key] = embed_texts([t for t in texts if t])
        best = max(sum(a * b for a, b in zip(vector, v)) for v in vectors)
        return max(-1.0, min(1.0, best))


def load(index_root, cut, now, floor=None):
    """`(Keeper, None)` for the agent topics of the store, `(None, None)` when the cut-off and the floor are both empty, and `(None, UNREADABLE)` when the store cannot be read. With only the floor set the keeper does not keep
    (`keeps` is False) and its `cut` is the floor. `rejudge-rejected` and `topic-sample` give the cut-off and no floor."""
    if cut is None and floor is None:
        return None, None
    try:
        rows = agenttopics.listing(index_root, now=now, upgrade=False)
    except Exception:                          # whatever a damaged store does, it never stops the judge
        return None, UNREADABLE
    topics = {}
    for row in rows:
        topic = row.get("topic")
        if isinstance(topic, str) and topic:
            entry = topics.setdefault(agenttopics.key_of(topic), (topic, []))      # a topic added again is one topic: its questions are joined
            entry[1].extend(q for q in row.get("questions", []) if isinstance(q, str) and q not in entry[1])
    return Keeper(floor if cut is None else cut, topics, floor=floor, keeps=cut is not None), None
