from pysdmx.util._net_utils import WINDOWS_1252_FALLBACK


def test_bytes_not_in_the_encoding_are_windows_1252():
    # ’ and € are only in Windows-1252, é also in ISO 8859-1, and 0x81 is
    # in neither, so it is the character of that code
    text = b"Bank\x92s \x80 rate, \xe9t\xe9 \x81".decode(
        "utf-8", WINDOWS_1252_FALLBACK
    )

    assert text == "Bank’s € rate, été \x81"
