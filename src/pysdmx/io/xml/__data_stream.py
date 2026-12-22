"""Single-pass reading of SDMX-ML data messages.

The message is fed in chunks to an lxml pull parser, which validates it
against the XSD in the same pass when asked to. Each Series, Obs and Group
is handed to a DataSet reader as soon as it is parsed, then removed from
the tree, so the memory used does not grow with the size of the message.
"""

import itertools
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    Iterator,
    List,
    Optional,
    Protocol,
    Sequence,
    Set,
    Tuple,
    cast,
)

import pandas as pd
import pyarrow as pa
import xmltodict
from lxml import etree

import pysdmx.io.xml.__data_aux as data_aux
from pysdmx.errors import Invalid
from pysdmx.io.input_processor import head_and_rest
from pysdmx.io.pd import PandasDataset
from pysdmx.io.xml.__data_aux import __extract_structure as extract_structure
from pysdmx.io.xml.__parse_xml import (
    NAMESPACES_20,
    NAMESPACES_21,
    NAMESPACES_30,
    NAMESPACES_31,
    XML_OPTIONS_20,
    XML_OPTIONS_21,
    XML_OPTIONS_30,
    XML_OPTIONS_31,
)
from pysdmx.io.xml.__tokens import (
    DATASET,
    DATASET_ACTION,
    GROUP,
    HEADER,
    OBS,
    SERIES,
    STR_REF,
    STRUCTURE,
)
from pysdmx.io.xml.doc_validation import (
    load_schema,
    sdmx_ml_version,
    severe_errors,
)

# lxml keeps the XSD errors in a log of the last 100 errors of the thread.
# Copying the log after feeding at most 1 KiB keeps every error, even when
# a severe error is followed by many allowed ones.
VALIDATION_FEED_CHARS = 1024
FEED_CHARS = 65536
TAGS = ("{*}Header", "{*}DataSet", "{*}Series", "{*}Obs", "{*}Group")

NAMESPACES = {
    "2.0": NAMESPACES_20,
    "2.1": NAMESPACES_21,
    "3.0": NAMESPACES_30,
    "3.1": NAMESPACES_31,
}
XML_OPTIONS: Dict[str, Dict[str, Any]] = {
    "2.0": XML_OPTIONS_20,
    "2.1": XML_OPTIONS_21,
    "3.0": XML_OPTIONS_30,
    "3.1": XML_OPTIONS_31,
}


class Names(Dict[str, str]):
    """Names of elements and attributes, as xmltodict gives them.

    It maps a name in Clark notation, as lxml gives it, to the local name,
    prefixed with the prefix of its namespace, or with the namespace itself
    when it has no prefix in the map. Being a dict, a name already seen is
    looked up at C speed.
    """

    def __init__(
        self, namespaces: Dict[str, Optional[str]], drop_unknown: bool = False
    ) -> None:
        """Maps the names with the namespaces of an SDMX-ML version.

        Args:
            namespaces: The prefix of each namespace, None to drop it.
            drop_unknown: Whether to drop the namespaces not in the map,
                instead of prefixing the name with them (in SDMX-ML 2.0,
                the Series, Obs and Group are in the namespace of the DSD).
        """
        super().__init__()
        self.__namespaces = namespaces
        self.__drop_unknown = drop_unknown

    def __missing__(self, clark: str) -> str:
        """Maps a name not seen yet."""
        name = clark
        if clark.startswith("{"):
            uri, local = clark[1:].split("}", 1)
            default = None if self.__drop_unknown else uri
            prefix = self.__namespaces.get(uri, default)
            name = f"{prefix}:{local}" if prefix else local
        self[clark] = name
        return name

    def attributes(self, element: etree._Element) -> Dict[str, str]:
        """Returns the attributes of an element, by name."""
        # lxml returns str names and values for a str input. The type is a
        # string, as building the generic type on each call is slow
        items = cast("Sequence[Tuple[str, str]]", element.items())
        return {self[key]: value for key, value in items}


class Columns:
    """Builds string[pyarrow] columns from rows, in batches.

    The columns follow the order in which they first appear in the rows.
    A row without a column gets the fill value, as does every row added
    before the column first appears.
    """

    def __init__(self, fill: Optional[str]) -> None:
        """Starts building columns.

        Args:
            fill: The value of a missing column in a row (None is null).
        """
        self.__fill = fill
        self.__batch = data_aux.READING_CHUNKSIZE
        self.__lists: Dict[str, List[Optional[str]]] = {}
        self.__arrays: Dict[str, List["pa.Array[Any]"]] = {}
        self.__sizes: List[int] = []
        self.__rows = 0

    def add(self, row: Dict[str, Optional[str]]) -> None:
        """Adds a row."""
        rows = self.__rows
        lists = self.__lists
        for name, value in row.items():
            column = lists.get(name)
            if column is None:
                column = lists[name] = [self.__fill] * rows
                self.__arrays[name] = [
                    pa.array([self.__fill] * size, type=pa.string())
                    for size in self.__sizes
                ]
            column.append(value)
        self.__rows = rows + 1
        if len(row) < len(lists):
            for column in lists.values():
                if len(column) == rows:
                    column.append(self.__fill)
        if self.__rows == self.__batch:
            self.__flush()

    def __flush(self) -> None:
        for name, column in self.__lists.items():
            self.__arrays[name].append(pa.array(column, type=pa.string()))
            column.clear()
        self.__sizes.append(self.__rows)
        self.__rows = 0

    def frame(self) -> pd.DataFrame:
        """Returns the DataFrame of the rows added."""
        if self.__rows:
            self.__flush()
        if not self.__arrays:
            # Rows without any column, as pd.DataFrame builds them
            return pd.DataFrame([{}] * sum(self.__sizes))
        return pd.DataFrame(
            {
                name: pd.arrays.ArrowExtensionArray(
                    pa.chunked_array(arrays, type=pa.string())
                )
                for name, arrays in self.__arrays.items()
            }
        )


class DataSetReader(Protocol):
    """Reads the Series, Obs and Group elements of a DataSet."""

    def series_start(self, series: etree._Element) -> None:
        """Starts reading a Series, whose attributes are known."""

    def series_end(self, series: etree._Element) -> None:
        """Ends reading a Series, whose Obs have been removed."""

    def obs(self, obs: etree._Element, in_series: bool) -> None:
        """Reads an Obs, of a Series or of the DataSet."""

    def group(self, group: etree._Element) -> None:
        """Reads a Group."""

    def finish(self, dataset: etree._Element) -> PandasDataset:
        """Returns the dataset read.

        Args:
            dataset: The DataSet, without its Series, Obs and Group.
        """


DataSetReaderFactory = Callable[
    [Dict[str, str], Dict[str, Any], Names], DataSetReader
]
# Works out the structure of a DataSet, from the Header, the DataSet and
# its attributes, for messages whose Header has no Structure (SDMX-ML 2.0)
StructureResolver = Callable[
    [Optional[Dict[str, Any]], etree._Element, Dict[str, str]],
    Dict[str, Any],
]


class _MessageReader:
    """Reads the elements of a message as the pull parser gives them."""

    def __init__(
        self,
        names: Names,
        options: Dict[str, Any],
        messages: Tuple[str, ...],
        wrong_message: str,
        reader: DataSetReaderFactory,
        structure: Optional[StructureResolver],
    ) -> None:
        self.__names = names
        self.__options = options
        self.__messages = messages
        self.__wrong_message = wrong_message
        self.__reader = reader
        self.__structure = structure
        self.__message: Dict[str, Any] = {}
        self.__header: Optional[Dict[str, Any]] = None
        self.__structures: Optional[Dict[str, Any]] = None
        self.__datasets: List[PandasDataset] = []
        self.__current: Optional[DataSetReader] = None
        self.__root_seen = False
        self.__pending: Optional[Exception] = None
        # Tags whose start events need no reading (Obs, Group)
        self.__ignored_starts: Set[str] = set()

    def handle(
        self, events: Iterator[Tuple[str, etree._Element]], defer: bool
    ) -> None:
        """Reads the elements of the events.

        Args:
            events: The events of the pull parser.
            defer: Whether to keep the first error raised by an element and
                raise it in result(), instead of raising it at once.
        """
        if self.__pending is None:
            ignored_starts = self.__ignored_starts
            try:
                for event, element in events:
                    if event == "start" and element.tag in ignored_starts:
                        continue
                    self.__dispatch(event, element)
                return
            except Exception as e:
                if not defer:
                    raise
                # The XSD errors come first, as when validating first
                self.__pending = e
                self.__discard(event, element)
        for event, element in events:
            self.__discard(event, element)

    def result(self) -> Tuple[Optional[Dict[str, Any]], List[PandasDataset]]:
        """Returns the Header and the datasets read.

        Raises:
            Exception: The error kept by handle, if any.
            Invalid: If the message is not of the expected type.
        """
        if self.__pending is not None:
            raise self.__pending
        if not self.__root_seen:
            raise Invalid(self.__wrong_message)
        return self.__header, self.__datasets

    @staticmethod
    def __discard(event: str, element: etree._Element) -> None:
        parent = element.getparent()
        if event == "end" and parent is not None:
            _remove(element, parent)

    def __dispatch(self, event: str, element: etree._Element) -> None:
        current = self.__current
        # While a DataSet is open, the Series, Obs and Group are in it
        if current is not None and self.__dataset_child(
            event, element, current
        ):
            return
        parent = element.getparent()
        if not self.__root_seen:
            if parent is None and self.__names[element.tag] in self.__messages:
                self.__root_seen = True
                return
            raise Invalid(self.__wrong_message)
        if parent is None:
            # The end of the root, as its start was the first event
            if self.__structure is None:
                self.__structure_info()
        elif parent.getparent() is None:
            self.__root_child(event, element, parent)

    def __root_child(
        self, event: str, element: etree._Element, parent: etree._Element
    ) -> None:
        if self.__names[element.tag] == HEADER:
            if event == "end":
                item = self.__to_dict(element)
                self.__message[HEADER] = item
                if element.getprevious() is None:
                    self.__header = item
                _remove(element, parent)
        elif element.tag.rpartition("}")[2] == DATASET:
            if event == "start":
                self.__start_dataset(element)
            else:
                current = cast(DataSetReader, self.__current)
                self.__datasets.append(current.finish(element))
                self.__current = None
                _remove(element, parent)

    def __dataset_child(
        self, event: str, element: etree._Element, current: DataSetReader
    ) -> bool:
        """Reads a Series, Obs or Group, if the element is one of them."""
        names = self.__names
        name = names[element.tag]
        if name == OBS:
            if event == "start":
                self.__ignored_starts.add(element.tag)
            else:
                parent = cast(etree._Element, element.getparent())
                current.obs(element, names[parent.tag] == SERIES)
                _remove(element, parent)
        elif name == SERIES:
            if event == "start":
                current.series_start(element)
            else:
                current.series_end(element)
                _remove(element, cast(etree._Element, element.getparent()))
        elif name == GROUP:
            if event == "start":
                self.__ignored_starts.add(element.tag)
            else:
                current.group(element)
                _remove(element, cast(etree._Element, element.getparent()))
        else:
            return False
        return True

    def __start_dataset(self, element: etree._Element) -> None:
        attributes = self.__names.attributes(element)
        if self.__structure is not None:
            structure = self.__structure(
                self.__message.get(HEADER), element, attributes
            )
        else:
            structures = self.__structure_info()
            reference = attributes[STR_REF]
            if reference not in structures:
                raise Invalid(
                    f"Dataset Structure Reference {reference} "
                    f"not found in the Header"
                )
            structure = structures[reference]
        # A DataSet without action takes the DataSetAction of the Header
        # (an SDMX-ML 2.0 message may have no Header)
        header_action = (self.__message.get(HEADER) or {}).get(DATASET_ACTION)
        if header_action is not None:
            attributes.setdefault("action", header_action)
        self.__current = self.__reader(attributes, structure, self.__names)

    def __structure_info(self) -> Dict[str, Any]:
        if self.__structures is None:
            # As when reading the whole message: a message without a
            # Header, or with an empty one, fails here
            self.__structures = extract_structure(
                self.__message[HEADER][STRUCTURE]
            )
        return self.__structures

    def __to_dict(self, element: etree._Element) -> Optional[Dict[str, Any]]:
        (item,) = xmltodict.parse(
            etree.tostring(element), **self.__options
        ).values()
        if not isinstance(item, dict):
            return None
        # tostring declares on the element the namespaces it uses, which
        # xmltodict returns under xmlns
        item.pop("xmlns", None)
        return item or None


def _schema_errors(log: Any) -> List[str]:
    return [entry.message for entry in log if entry.domain_name == "SCHEMASV"]


def _remove(element: etree._Element, parent: etree._Element) -> None:
    """Removes an element whose end has been parsed, and the text before it.

    Before 2.14, libxml2 appends the next text of an element to its last
    child, if that is a text node, as if it were the text node the parser
    created last, whose length and size it keeps. Removing the element
    alone could leave the text before it as the last child, and the parser
    would then write past the end of that text and corrupt the heap.
    """
    previous = element.getprevious()
    if previous is None:
        parent.text = None
    else:
        previous.tail = None
    parent.remove(element)


class _WellFormed:
    """A parser target that builds nothing, so the parser only checks XML.

    With the XSD attached, lxml reports a syntax error as the first XSD
    error, with no message at all, or not at all (e.g. a comment not
    terminated after the root), so a second parser checks the syntax.
    Without start and end methods, lxml calls no Python code per element.
    """

    def close(self) -> None:
        """Ends the parse."""


def read_data(
    chunks: Iterable[str],
    validate: bool,
    messages: Tuple[str, ...],
    wrong_message: str,
    reader: DataSetReaderFactory,
    structure: Optional[StructureResolver] = None,
) -> Tuple[Optional[Dict[str, Any]], List[PandasDataset]]:
    """Reads an SDMX-ML data message in a single pass.

    Args:
        chunks: The text of the message, in chunks.
        validate: Whether to validate the message against the XSD, in the
            same pass.
        messages: The names of the expected message elements.
        wrong_message: The error when the message is of another type.
        reader: Creates the reader of a DataSet, from its attributes, its
            structure and the names.
        structure: Works out the structure of each DataSet. Without it,
            the structure is the one the DataSet references in the Header.

    Returns:
        The Header, as xmltodict parses it, if it is the first element of
        the message, and the datasets.

    Raises:
        Invalid: If the message is not valid, or not of the expected type.
        lxml.etree.XMLSyntaxError: If the message is not well-formed XML.
    """
    head, rest = head_and_rest(iter(chunks))
    version = sdmx_ml_version(head)
    message = _MessageReader(
        Names(NAMESPACES[version], drop_unknown=version == "2.0"),
        XML_OPTIONS[version],
        messages,
        wrong_message,
        reader,
        structure,
    )
    # Entities: lxml resolves internal ones only, as in validate_doc
    parser = etree.XMLPullParser(
        events=("start", "end"),
        tag=TAGS + tuple(f"{{*}}{name}" for name in messages),
        schema=load_schema(head) if validate else None,
        remove_comments=True,
        remove_pis=True,
    )
    checker = (
        etree.XMLParser(target=cast("etree.ParserTarget", _WellFormed()))
        if validate
        else None
    )
    feed = VALIDATION_FEED_CHARS if validate else FEED_CHARS
    errors: List[str] = []
    etree.clear_error_log()
    for text in itertools.chain([head], rest):
        if checker is not None:
            checker.feed(text)
        for start in range(0, len(text), feed):
            parser.feed(text[start : start + feed])
            events = cast(
                Iterator[Tuple[str, etree._Element]], parser.read_events()
            )
            message.handle(events, defer=validate)
            if validate:
                log = etree.LxmlError("").error_log
                if len(log):  # type: ignore[arg-type]
                    errors.extend(_schema_errors(log))
                    etree.clear_error_log()
    if checker is not None:
        checker.close()
    try:
        parser.close()
    except etree.XMLSyntaxError as e:
        # The checker has reported any syntax error: with the XSD, the
        # parser reports only XSD errors here
        if not validate:
            raise
        errors.extend(_schema_errors(e.error_log))
    severe = severe_errors(errors)
    if severe:
        raise Invalid("Validation Error", ";\n".join(severe))
    return message.result()
