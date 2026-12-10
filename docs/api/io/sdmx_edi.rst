.. _sdmx_edi:

SDMX-EDI
========

SDMX-EDI (GESMES/TS) is the EDIFACT format of SDMX, defined in Section 4 of the
SDMX standard. It is the same in SDMX 2.0 and 2.1, so ``Format.DATA_SDMX_EDI_2_0``
is an alias of ``Format.DATA_SDMX_EDI_2_1``. pysdmx reads its data messages;
structure definitions (``BGM+73``) and data set lists (``BGM+DSL``) are not
supported, and SDMX-EDI cannot be written. The
:ref:`SDMX-EDI tutorial <edi-io-tutorial>` shows how to read and convert
SDMX-EDI data.

.. important::

    To use the SDMX-EDI functionalities, you need to install the `pysdmx[data]` extra.

    Check the :ref:`installation guide <installation>` for more information.

Reading
-------
Although the use of the :ref:`general reader<general-reader>` is always recommended,
a specific reader for SDMX-EDI is also available:

.. _sdmx_edi_reader:

- DATA_SDMX_EDI_2_1 (and its alias DATA_SDMX_EDI_2_0) -> pysdmx.io.edi

.. autofunction:: pysdmx.io.edi.read_stream
