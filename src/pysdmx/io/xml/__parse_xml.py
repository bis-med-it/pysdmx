from typing import Any, Dict

import xmltodict

from pysdmx.__extras_check import __check_xml_extra
from pysdmx.io.xml.doc_validation import validate_doc

# The SDMX-ML 2.0 namespaces are in mixed case
SCHEMA_ROOT_20 = "http://www.SDMX.org/resources/SDMXML/schemas/v2_0/"
NAMESPACES_20 = {
    SCHEMA_ROOT_20 + "message": None,
    SCHEMA_ROOT_20 + "common": None,
    SCHEMA_ROOT_20 + "compact": None,
    SCHEMA_ROOT_20 + "generic": None,
    "http://www.w3.org/2001/XMLSchema-instance": "xsi",
    "http://www.w3.org/XML/1998/namespace": None,
}

XML_OPTIONS_20 = {
    "process_namespaces": True,
    "namespaces": NAMESPACES_20,
    "dict_constructor": dict,
    "attr_prefix": "",
}
SCHEMA_ROOT = "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/"
NAMESPACES_21 = {
    SCHEMA_ROOT + "message": None,
    SCHEMA_ROOT + "common": None,
    SCHEMA_ROOT + "structure": None,
    "http://www.w3.org/2001/XMLSchema-instance": "xsi",
    "http://www.w3.org/XML/1998/namespace": None,
    SCHEMA_ROOT + "data/structurespecific": None,
    SCHEMA_ROOT + "data/generic": None,
    SCHEMA_ROOT + "registry": None,
    "http://schemas.xmlsoap.org/soap/envelope/": None,
}

XML_OPTIONS_21 = {
    "process_namespaces": True,
    "namespaces": NAMESPACES_21,
    "dict_constructor": dict,
    "attr_prefix": "",
}
SCHEMA_ROOT_30 = "http://www.sdmx.org/resources/sdmxml/schemas/v3_0/"
NAMESPACES_30 = {
    SCHEMA_ROOT_30 + "message": None,
    SCHEMA_ROOT_30 + "common": None,
    SCHEMA_ROOT_30 + "structure": None,
    "http://www.w3.org/2001/XMLSchema-instance": "xsi",
    "http://www.w3.org/XML/1998/namespace": None,
    SCHEMA_ROOT_30 + "data/structurespecific": None,
    SCHEMA_ROOT_30 + "metadata/generic": None,
    SCHEMA_ROOT_30 + "registry": None,
    "http://schemas.xmlsoap.org/soap/envelope/": None,
}

XML_OPTIONS_30 = {
    "process_namespaces": True,
    "namespaces": NAMESPACES_30,
    "dict_constructor": dict,
    "attr_prefix": "",
}
SCHEMA_ROOT_31 = "http://www.sdmx.org/resources/sdmxml/schemas/v3_1/"
NAMESPACES_31 = {
    SCHEMA_ROOT_31 + "message": None,
    SCHEMA_ROOT_31 + "common": None,
    SCHEMA_ROOT_31 + "structure": None,
    "http://www.w3.org/2001/XMLSchema-instance": "xsi",
    "http://www.w3.org/XML/1998/namespace": None,
    SCHEMA_ROOT_31 + "data/structurespecific": None,
    SCHEMA_ROOT_31 + "metadata/generic": None,
    SCHEMA_ROOT_31 + "registry": None,
    "http://schemas.xmlsoap.org/soap/envelope/": None,
}

XML_OPTIONS_31 = {
    "process_namespaces": True,
    "namespaces": NAMESPACES_31,
    "dict_constructor": dict,
    "attr_prefix": "",
}


def xml_options(input_str: str) -> Dict[str, Any]:
    """Returns the xmltodict options for the SDMX-ML version of a message.

    Args:
        input_str: SDMX-ML message.

    Returns:
        The xmltodict options for SDMX-ML 3.1, 3.0 or 2.1.
    """
    if SCHEMA_ROOT_31 in input_str:
        return XML_OPTIONS_31
    if SCHEMA_ROOT_30 in input_str:
        return XML_OPTIONS_30
    return XML_OPTIONS_21


def parse_xml(
    input_str: str,
    validate: bool = True,
) -> Dict[str, Any]:
    """Reads SDMX-ML data and returns a dictionary with the parsed data.

    Args:
        input_str: SDMX-ML data to be parsed.
        validate: If True, the SDMX-ML data will be validated against the XSD.

    Returns:
        dict: Dictionary with the parsed data.

    Raises:
        Invalid: If the SDMX data cannot be parsed.
    """
    __check_xml_extra()
    if validate:
        validate_doc(input_str)
    dict_info = xmltodict.parse(input_str, **xml_options(input_str))

    del input_str

    return dict_info
