.. _data-io-tutorial:

SDMX Data IO operations
=======================

.. _data-io-reader-tutorial:

This tutorial provides an overview of how to read and write SDMX data using the
pysdmx.io package. It covers the general reader and writer with a focus on
data messages, and how to combine data with metadata for further processing.

.. important::

    To use the pysdmx.io data functionalities, you need to install the `pysdmx[data]` extra.

    For SDMX-ML support, you also need to install the `pysdmx[xml]` extra.

    Check the :ref:`installation guide <installation>` for more information.

Reading
-------
The general reader allows to read SDMX data and metadata from various formats

:ref:`IO Formats supported <io-reader-formats-supported>`.

It is recommended to use the general reader for all use cases,
as it automatically detects the format of the file and uses the appropriate reader.

Using Read SDMX
^^^^^^^^^^^^^^^

A typical example to read data or metadata from a file, a string or a URL, using read_sdmx:

.. code-block:: python

    from pysdmx.io import read_sdmx
    from pathlib import Path

    # Read file from the same folder as this code
    file_path = Path(__file__).parent / "sample.xml"

    # Read from file
    message = read_sdmx(file_path)

    # Read from URL
    message = read_sdmx("https://example.com/sample.xml")

By default, the :meth:`pysdmx.io.read_sdmx` function will automatically detect the
format of the file and use the appropriate reader.

SDMX-ML, SDMX-CSV and SDMX-EDI data messages are read in a single pass while they
are read from the file or downloaded: the message is never held in memory
as a whole, so the memory used depends on the size of the resulting
DataFrames, not on the size of the message. The validation of SDMX-ML
data messages against the XSD (``validate=True``) happens in the same
pass.

A message compressed with gzip, such as a ``.gz`` file or a response of
Eurostat's SDMX API, is detected from its first bytes and decompressed
while it is read, so it is read in a single pass as well.

When reading from a URL, the ``timeout`` argument sets the seconds to wait
for each network operation, such as the server starting to send the message
(600 seconds by default). It does not limit the whole download. If the
server has not started to send the message after 60 seconds, a
``UserWarning`` is emitted, and another one every 10 seconds while it keeps
waiting, so that a long wait is not silent. The warnings are emitted from a
thread: where threads cannot be started, as in Pyodide, the message is read
without them.

.. code-block:: python

    # Wait up to 20 minutes for the server to start sending the message
    message = read_sdmx("https://example.com/large_sample.xml", timeout=1200)

Eurostat's SDMX API queues a data query that is too large to be answered at
once as an asynchronous extraction: instead of the data, it answers with the
id of the extraction. ``read_sdmx`` follows the extraction: it checks its
status every 10 seconds, with the warnings above while it waits, until it is
available or the ``timeout`` has passed, and then reads its data.

The output is always a Message object, which holds the Datasets at the `data` attribute.

.. code-block:: python

   # Access the Pandas Datasets on a Data Message
   data = message.data

The `data` is returned as a list of :mod:`Pandas Dataset <pysdmx.io.pd.PandasDataset>`.

Using Get Datasets
^^^^^^^^^^^^^^^^^^

To combine the Datasets with the related metadata, you can use the `get_datasets` function:

.. code-block:: python

    from pysdmx.io import get_datasets

    datasets = get_datasets(data_path, metadata_path)

The `get_datasets` function will return a list of :mod:`Pandas Dataset <pysdmx.io.pd.PandasDataset>` objects,
each containing the data (as PandasDataframe) and the related metadata as
a :class:`pysdmx.model.dataflow.Schema` object.

The combination of data and structures is essential for:

- Data validation: Ensuring that the data conforms to the expected structure.
- Data serialization in Time Series: Converting the data into a format
  suitable for time series analysis (:ref:`see writer tutorial <data-io-writer-tutorial>`).
- VTL validations: Run a VTL Transformation Scheme over the data (:ref:`see VTL tutorial <vtl-handling>`.

This is needed when validating the data against the structure, or converting the data to other formats (
:ref:`see writer tutorial <data-io-writer-tutorial>`). The :ref:`VTL validation <vtl-handling>`
requires the data to be combined with the structures.

SDMX-ML 2.0 data messages reference their structure without a version, and
name the values by the concepts of their components
(:ref:`see SDMX-ML 2.0 <sdmx_ml_20>`). The `get_datasets` function takes the
latest version of the structure in the structure message, and names the
columns by the components:

.. code-block:: python

    from pysdmx.io import get_datasets

    # A message of DataStructure=UNICEF:DSD_AGGREGATE(~), whose INDICATOR
    # dimension has the UNICEF_INDICATOR concept
    (dataset,) = get_datasets("unicef_data_20.xml", "unicef_structures.xml")
    dataset.structure.short_urn  # DataStructure=UNICEF:DSD_AGGREGATE(1.10)
    dataset.data["INDICATOR"]  # named UNICEF_INDICATOR in the message

.. _data-io-writer-tutorial:

Writing
-------

The general writer allows to write SDMX data to various formats

:ref:`IO Formats supported <io-writer-formats-supported>`.

It is recommended to use the :meth:`pysdmx.io.write_sdmx` for all use cases, despite we include specific writers for
the supported formats.

.. important::

    To use the pysdmx.io data functionalities, you need to install the `pysdmx[data]` extra.

    For SDMX-ML support, you also need to install the `pysdmx[xml]` extra.

    Check the :ref:`installation guide <installation>` for more information.

.. important::

    To write SDMX-ML Generic or Series messages, the PandasDataset requires to have its structure
    defined as a :class:`Schema object <pysdmx.model.dataflow.Schema>`.

A typical example to write data from a Pandas Dataset to a file, using write_sdmx:

.. code-block:: python

    from pysdmx.io import write_sdmx
    from pysdmx.io.format import Format
    from pysdmx.io.pd import PandasDataset

    # Replace with actual structure and data
    dataset = PandasDataset(structure=..., data=...)

    write_sdmx(
        dataset,
        output_path="output.csv",
        sdmx_format=Format.DATA_SDMX_CSV_2_0_0,
    )


Additional arguments are available for SDMX-ML to:

- Pretty print the XML output (using the `prettyprint` argument).
- Use a custom :class:`Header <pysdmx.model.message.Header>` (using the `header` argument).
- Specify the dimension at observation level (using the `dimension_at_observation` argument). This is needed for Time Series
  data formats.

For SDMX-ML 2.1, dedicated Time Series formats are available:

- ``Format.DATA_SDMX_ML_2_1_GENTS`` — Generic Time Series (defaults ``dimension_at_observation`` to ``TIME_PERIOD``)
- ``Format.DATA_SDMX_ML_2_1_STRTS`` — Structure Specific Time Series (defaults ``dimension_at_observation`` to ``TIME_PERIOD``)

These formats produce the same output as their non-TS counterparts (``DATA_SDMX_ML_2_1_GEN`` / ``DATA_SDMX_ML_2_1_STR``
with ``dimension_at_observation`` set to ``TIME_PERIOD``), but use the SDMX-ML 2.1 Time Series message types
(``GenericTimeSeriesData`` / ``StructureSpecificTimeSeriesData``).


A typical example to write data in Time Series with a custom header (pretty printed):

.. note::

    The dataset.structure defined as a Schema is needed for SDMX-ML Generic or Series messages.
    We include here a simple example on how to create a Schema object from a Dataflow and its
    DataStructureDefinition, so that the data refers to the dataflow (``DataStructureDefinition.to_schema()``
    gives a Schema that refers to the data structure instead).
    The DataStructureDefinition can be extracted from a SDMX Structures message, the FMR or created manually. See the
    :ref:`Structures IO tutorial <structure-io-tutorial>` for more information.

.. code-block:: python

    from datetime import datetime

    from pysdmx.io import write_sdmx
    from pysdmx.io.format import Format
    from pysdmx.io.pd import PandasDataset
    from pysdmx.model import Dataflow, DataStructureDefinition, Organisation
    from pysdmx.model.message import Header

    dsd = DataStructureDefinition(id=...,
                                  name=...,
                                  components=...)

    dataflow = Dataflow(id="TEST_DF", agency="MD", structure=dsd)

    dataset = PandasDataset(data=..., structure=dataflow.to_schema())

    header = Header(
        id="TEST_MESSAGE",
        test=True,
        prepared=datetime.now(),
        sender=Organisation(id="MD", name="MeaningfulData"),
    )

    write_sdmx(
        dataset,
        output_path="output.xml",
        sdmx_format=Format.DATA_SDMX_ML_3_0,
        prettyprint=True,
        header=header,
        dimension_at_observation={"Dataflow=MD:TEST_DF(1.0)": "TIME_PERIOD"},
    )

When all datasets can use the same dimension at observation, a string shorthand can be used:

.. code-block:: python

    write_sdmx(
        dataset,
        output_path="output.xml",
        sdmx_format=Format.DATA_SDMX_ML_3_0,
        prettyprint=True,
        header=header,
        dimension_at_observation="TIME_PERIOD",
    )

.. _data-io-convert-tutorial:

Convert between formats
-----------------------

To convert SDMX Data messages between formats, you can combine the `get_datasets` and `write_sdmx` functions:

.. code-block:: python

    from pysdmx.io import get_datasets, write_sdmx
    from pathlib import Path
    from pysdmx.io.format import Format

    # Read the data and structures SDMX-ML messages (any supported format can be used)
    datasets = get_datasets("data.xml", "structures.xml")

    # Write the data to SDMX-CSV 2.0
    write_sdmx(
        sdmx_objects=datasets,
        sdmx_format=Format.DATA_SDMX_CSV_2_0_0,
        output_path="output.csv",
    )

