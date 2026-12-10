"""The syntax of SDMX-EDI: service characters, segments and components."""

import re
from itertools import chain
from typing import Iterable, Iterator, List

# Readers ignore the control characters wherever they are (Section 4,
# Box 2), so a segment may span several lines
_CONTROL = dict.fromkeys([*range(0x20), *range(0x7F, 0xA0)])
# The service string advice, which gives six service characters: the
# component and data element separators, the decimal mark, the release
# character, a reserved character and the segment terminator
_UNA = "UNA"
# The service characters SDMX-EDI fixes, also the default ones
_DEFAULT = ":+.? '"


class _Syntax:
    """Splits segments with the service characters of an interchange."""

    def __init__(self, advice: str) -> None:
        self.__component = advice[0]
        self.__element = advice[1]
        self.__release = advice[3]
        r, t = re.escape(self.__release), re.escape(advice[5])
        e, c = re.escape(self.__element), re.escape(self.__component)
        # A segment, up to its terminator, if it is not released
        self.segment = re.compile(f"(?:[^{r}{t}]|{r}.)*{t}", re.DOTALL)
        # The separators, and the characters released
        self.__tokens = re.compile(f"({r}.|{e}|{c})", re.DOTALL)

    def elements(self, segment: str) -> List[List[str]]:
        """Returns the data elements of a segment, without its terminator.

        Each data element is the list of its components, without the
        release characters.
        """
        elements = [[""]]
        for token in self.__tokens.split(segment):
            if token == self.__element:
                elements.append([""])
            elif token == self.__component:
                elements[-1].append("")
            else:
                # Text, or a character released, as text only holds a
                # release character with the character it releases
                released = token.startswith(self.__release)
                elements[-1][-1] += token[1:] if released else token
        return elements


def segments(chunks: Iterable[str]) -> Iterator[List[List[str]]]:
    """Yields the segments of an SDMX-EDI interchange given in chunks.

    The service characters are those of the UNA segment, if the
    interchange starts with one, or the default ones (``:+.? '``)
    otherwise. Control characters, such as line breaks, are ignored.

    Args:
        chunks: The text of the interchange, in chunks.

    Yields:
        Each segment, as the list of its data elements, each one as the
        list of its components. The tag is the first component of the
        first data element.
    """
    text = (chunk.translate(_CONTROL) for chunk in chunks)
    pending = ""
    # A chunk may be empty, e.g. when it only held a line break
    while len(pending) < len(_UNA) + len(_DEFAULT) and (
        (chunk := next(text, None)) is not None
    ):
        pending += chunk
    advice = _DEFAULT
    if pending.startswith(_UNA):
        advice = pending[len(_UNA) : len(_UNA) + len(_DEFAULT)]
        pending = pending[len(_UNA) + len(_DEFAULT) :]
    syntax = _Syntax(advice)
    for chunk in chain([""], text):
        pending += chunk
        position = 0
        while match := syntax.segment.match(pending, position):
            yield syntax.elements(match.group()[:-1])
            position = match.end()
        pending = pending[position:]
