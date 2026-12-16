"""Tiny text-language check used to pick the speaking voice (English vs Swahili)."""

from __future__ import annotations

import re

_SW = frozenset("na ya wa kwa ni la za katika kuwa hii huu hiyo hizi yako wako yangu wangu sana lakini pia au kama sasa "
                "habari asante karibu tafadhali samahani ndiyo hapana nzuri mimi wewe yeye sisi nyinyi wao leo kesho jana "
                "nini gani wapi lini kwamba naweza unaweza tunaweza nataka unataka sijui najua unajua nina una ana tuna "
                "hapa pale huko hivyo bado tu kila mtu watu kitu vitu rafiki siku".split())
_EN = frozenset("the and you your is are to of in it that this for with what how can i my me not do have be will".split())


def looks_swahili(text: str) -> bool:
    """True only when the text is clearly Swahili. Anything else is spoken with the English voice."""
    words = re.findall(r"[a-zA-Z']+", text.lower())
    if len(words) < 2:
        return False
    sw = sum(w in _SW for w in words)
    en = sum(w in _EN for w in words)
    return sw >= 2 and sw / len(words) >= 0.25 and sw > en
