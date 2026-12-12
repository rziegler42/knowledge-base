"""The British and American spellings that the keyword search takes for one word, and how a block is weighed for them.

The list is written out, form by form. A rule by the ending of a word would join words that are not one (`filled` and `filed`, `suffices` and `suffixes`). A form is
joined only with the same form of the other spelling. A word that is true of both spellings only in one of its senses is left out (`meter` and `metre`, `programme`,
`grey`), and so are the plurals in -yses, which are the plurals of the -ysis words too.

The index weighs a word by how few blocks hold it, so two spellings joined by OR would put the rarer one first. `adjustments` weighs them as one word."""
import math
import unicodedata

_ISE_STEMS = ("optim maxim minim general character organ real normal regular initial special decentral central recogn util serial token parameter priorit "
              "summar synthes emphas visual standard custom categor formal local stabil linear discret memor synchron author capital harmon individual ideal "
              "modern rational symbol vector").split()
_ISE_ENDINGS = "ise ised ises ising isation isations iser isers".split()
_OUR = ("behaviour behaviours behavioural behaviourally colour colours coloured colouring favour favours favoured favouring favourable favourably favourite favourites "
        "neighbour neighbours neighbouring neighbourhood neighbourhoods labour labours rigour flavour flavours honour honours honoured harbour harbours harboured humour "
        "rumour rumours vigour endeavour endeavours armour armoured odour odours tumour tumours vapour vapours").split()
_DOUBLED_L = ("modelled modelling modeller modellers labelled labelling signalled signalling travelled travelling traveller travellers cancelled cancelling "
              "levelled levelling channelled channelling tunnelled tunnelling fuelled fuelling").split()
_YSE = "analyse analysed analysing analyser analysers catalyse catalysed catalysing paralyse paralysed paralysing".split()
_OTHERS = """centre/center centres/centers centred/centered centring/centering fibre/fiber fibres/fibers litre/liter litres/liters theatre/theater theatres/theaters
calibre/caliber analogue/analog analogues/analogs catalogue/catalog catalogues/catalogs catalogued/cataloged cataloguing/cataloging dialogue/dialog dialogues/dialogs
defence/defense defences/defenses offence/offense offences/offenses licence/license licences/licenses artefact/artifact artefacts/artifacts judgement/judgment
judgements/judgments ageing/aging sceptic/skeptic sceptics/skeptics sceptical/skeptical aluminium/aluminum sulphur/sulfur haemoglobin/hemoglobin
paediatric/pediatric oestrogen/estrogen manoeuvre/maneuver manoeuvres/maneuvers""".split()

PAIRS = tuple(  # (British, American)
    [(stem + end, stem + "iz" + end[2:]) for stem in _ISE_STEMS for end in _ISE_ENDINGS]
    + [(word, word.replace("our", "or")) for word in _OUR]
    + [(word, word.replace("ll", "l")) for word in _DOUBLED_L]
    + [(word, word.replace("ys", "yz")) for word in _YSE]
    + [tuple(pair.split("/")) for pair in _OTHERS])
_BY_FORM = {form: pair for pair in PAIRS for form in pair}


def pair_of(word):
    """The pair that `word` is a form of, or None. The word is compared as the index folds it: in lower case, its accents removed."""
    folded = unicodedata.normalize("NFKD", word).casefold()
    return _BY_FORM.get("".join(c for c in folded if not unicodedata.combining(c)))


def idf(total, count):
    """The index's own weight of a word that `count` of `total` blocks hold (FTS5's bm25): at least a very small number, also for a count over the total, as on a damaged index."""
    found = math.log((max(total - count, 0) + 0.5) / (count + 0.5))
    return found if found > 0 else 1e-6


def adjustments(total, british, american):
    """What to add to the index's measure of each block that holds one of a pair, so that the two spellings count as one word. `british` and `american` are
    `{row: the measure the index gives the row for that spelling alone}` (smaller is better), and `total` is the number of blocks of the index. The measure of a
    spelling is scaled from the weight of its own rarity to that of the blocks holding either, and a block that holds both takes the better of the two."""
    either = idf(total, len(british.keys() | american.keys()))
    scaled = [(scores, either / idf(total, len(scores))) for scores in (british, american) if scores]
    return {row: min(scores[row] * factor for scores, factor in scaled if row in scores) - sum(scores.get(row, 0.0) for scores, _factor in scaled)
            for row in british.keys() | american.keys()}
