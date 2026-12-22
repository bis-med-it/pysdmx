.. _edi-io-tutorial:

SDMX-EDI data
=============

SDMX-EDI (GESMES/TS) is the EDIFACT format of SDMX, still offered by
several SDMX services (:ref:`see SDMX-EDI <sdmx_edi>`). This tutorial shows
how to read SDMX-EDI data messages, combine them with their structure, and
convert them to other SDMX formats.

.. important::

    To read SDMX-EDI messages, you need to install the `pysdmx[data]` extra.

    To read or write SDMX-ML, you also need to install the `pysdmx[xml]`
    extra.

    Check the :ref:`installation guide <installation>` for more information.

Reading
-------

The :meth:`pysdmx.io.read_sdmx` function detects SDMX-EDI from the first
characters of the message (``UNA`` or ``UNB``), and reads each data message
of the interchange as a :mod:`Pandas Dataset <pysdmx.io.pd.PandasDataset>`:

.. code-block:: python

    from pysdmx.io import read_sdmx

    message = read_sdmx("ilo.edi")
    message.header.id  # IREF000001, the reference of the interchange

    (dataset,) = message.data
    dataset.short_urn  # DataStructure=ILO:UNE_TUNE_SEX_AGE_NB(~)
    dataset.action  # ActionType.Replace

    dataset.data[["SERIES_KEY", "TIME_PERIOD", "OBS_VALUE"]]
    #                                    SERIES_KEY TIME_PERIOD OBS_VALUE
    # 0  A.ESP.UNE_TUNE_NB.SEX_T.AGE_YTHADULT_YGE15        2024  2770.692
    # 1  A.ESP.UNE_TUNE_NB.SEX_T.AGE_YTHADULT_YGE15        2025  2608.138

A message can also be read from a URL. Services built on the FMR, such as
those of the BIS and UNICEF, send SDMX-EDI when the query asks for it with
``format=sdmx-edi``:

.. code-block:: python

    message = read_sdmx(
        "https://stats.bis.org/api/v1/data/WS_CBPOL/M.BR?format=sdmx-edi"
    )

Each dataset holds the data of one message:

- Its structure is the latest version (``~``) of the key family of the
  message, as SDMX-EDI messages have no versions.
- Its action is ``Replace`` for an update message, and ``Delete`` for a
  delete message.
- SDMX-EDI does not name the dimensions of a series key, so the key is in
  the ``SERIES_KEY`` column, its values joined by ``.``.
- The observations are in the ``TIME_PERIOD``, ``OBS_VALUE``,
  ``OBS_STATUS``, ``OBS_CONF`` and ``OBS_PRE_BREAK`` columns, with the
  periods in their SDMX form (e.g. ``2024``, ``2024-Q1``, ``2024-01``,
  ``2024-W01`` or ``2024-01-31``).
- The attributes of the data set are in ``dataset.attributes``, and those
  of series, groups and observations are columns.

Combining with the structure
----------------------------

With its structure, the ``SERIES_KEY`` column of a dataset is replaced by
the columns of the dimensions, and the columns get the data types of their
components. The :meth:`pysdmx.io.get_datasets` function takes the latest
version of the key family in the structure message:

.. code-block:: python

    from pysdmx.io import get_datasets

    (dataset,) = get_datasets("ilo.edi", "ilo_structure.xml")
    dataset.structure.short_urn  # DataStructure=ILO:UNE_TUNE_SEX_AGE_NB(1.0)

    dataset.data[["REF_AREA", "FREQ", "MEASURE", "TIME_PERIOD", "OBS_VALUE"]]
    #   REF_AREA FREQ      MEASURE TIME_PERIOD  OBS_VALUE
    # 0      ESP    A  UNE_TUNE_NB        2024   2770.692
    # 1      ESP    A  UNE_TUNE_NB        2025   2608.138

The structure can also be assigned to a dataset, for instance a schema
from the FMR:

.. code-block:: python

    from pysdmx.api.fmr import RegistryClient

    client = RegistryClient("[endpoint_comes_here]")
    dataset.structure = client.get_schema(
        "datastructure", "ILO", "UNE_TUNE_SEX_AGE_NB", "1.0"
    )

In a series key, the value of ``FREQ`` comes first, and those of the other
dimensions follow in their order in the structure, without
``TIME_PERIOD``. In the example, ``A.ESP...`` gives ``A`` for ``FREQ`` and
``ESP`` for ``REF_AREA``, although ``REF_AREA`` is the first dimension of
the structure. A series key without one value for each dimension raises an
``Invalid`` error, and a dataset that already has the columns of the
dimensions keeps its ``SERIES_KEY`` column as it is.

Converting to other formats
---------------------------

Once combined with their structure, the datasets can be written in any
data format, with :meth:`pysdmx.io.write_sdmx`:

.. code-block:: python

    from pysdmx.io import get_datasets, write_sdmx
    from pysdmx.io.format import Format

    datasets = get_datasets("ilo.edi", "ilo_structure.xml")

    # SDMX-ML 2.1 Structure Specific
    write_sdmx(
        datasets,
        sdmx_format=Format.DATA_SDMX_ML_2_1_STR,
        output_path="ilo.xml",
    )

    # SDMX-CSV 2.0
    write_sdmx(
        datasets,
        sdmx_format=Format.DATA_SDMX_CSV_2_0_0,
        output_path="ilo.csv",
    )

Notes
-----

- **Encoding.** SDMX-EDI messages are in ISO 8859-1. A message is decoded
  as UTF-8, or from a URL with the charset declared by the service, and
  the bytes that are not in that encoding as Windows-1252 (ISO 8859-1
  with characters such as ’ and € instead of control ones). So messages
  in either encoding are read, even from services that declare UTF-8 for
  ISO 8859-1 messages.
- **Missing values.** An observation sent as missing (``-`` by default)
  has the value ``NaN`` and keeps its status.
- **Empty values.** An observation left empty in a range of periods was
  not reported, so it has no row.
- **Delete messages.** A row with a ``TIME_PERIOD`` deletes an
  observation, and a row without one deletes a series, or a group of
  series when a value of its key is empty. The attributes to delete have
  an empty value.
