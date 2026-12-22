.. _sdmx_ml:

SDMX-ML
=======
SDMX-ML is the most used format to exchange statistical data and metadata.
On pysdmx, we support the validation against XSD schemas.

`SDMX-ML 2.1 specification <https://github.com/sdmx-twg/sdmx-ml/tree/v2.1/documentation>`_

`SDMX-ML 2.1 XSD Schema <https://github.com/sdmx-twg/sdmx-ml/tree/v2.1/schemas>`_

`SDMX-ML 3.0 specification <https://github.com/sdmx-twg/sdmx-ml/tree/v3.0.0/documentation>`_

`SDMX-ML 3.0 XSD Schema <https://github.com/sdmx-twg/sdmx-ml/tree/v3.0.0/schemas>`_

`SDMX-ML 3.1 specification <https://github.com/sdmx-twg/sdmx-ml/tree/v3.1.0/documentation>`_

`SDMX-ML 3.1 XSD Schema <https://github.com/sdmx-twg/sdmx-ml/tree/v3.1.0/schemas>`_


.. important::

    To use the SDMX-ML functionalities, you need to install the `pysdmx[xml]` extra.

    Check the :ref:`installation guide <installation>` for more information.


.. _sdmx_ml_20:

SDMX-ML 2.0
-----------
SDMX-ML 2.0 data messages are supported in their Generic and Compact
flavours. Some services name the Compact flavour
``structurespecificdata+xml;version=2.0`` (DATA_SDMX_ML_2_0_STR), which
is read and written as Compact. Compared with SDMX-ML 2.1:

- A message holds a single dataset of time series: the dimension at the
  observation level is always ``TIME_PERIOD``.
- The structure of a dataset is the first available of: the URN that is
  the namespace of a Compact DataSet, if it has a version (a ``KeyFamily``
  is a DataStructure), the ``dataflowAgencyID`` and
  ``dataflowID`` attributes of the DataSet, the ``KeyFamilyAgency`` and
  ``KeyFamilyRef`` of the Header, and the ``DataSetAgency`` and
  ``DataSetID`` of the Header. The last three have no version, so the
  dataset references the latest one, e.g. ``DataStructure=BIS:BIS_CBPOL(~)``.
  :meth:`get_datasets <pysdmx.io.get_datasets>` resolves it to the highest
  version in the structure message (``1.10`` is later than ``1.2``).
- The values are named by the concepts of their components, which may
  differ from the components (e.g. ``UNICEF_INDICATOR`` for the
  ``INDICATOR`` dimension). :meth:`read_sdmx <pysdmx.io.read_sdmx>` keeps
  the concept ids, :meth:`get_datasets <pysdmx.io.get_datasets>` renames
  them to the component ids, and the writers write the concept ids. A
  dataset whose structure has two components with the same concept cannot
  be written.
- The XSD validates the whole of a Generic message, but only the Header of
  a Compact one: its DataSet is validated by the schema of its DSD, which
  is not known.
- To be written, a dataset needs a
  :class:`Schema <pysdmx.model.dataflow.Schema>` with a ``TIME_PERIOD``
  dimension, as :meth:`get_datasets <pysdmx.io.get_datasets>` gives it.


Reading
-------
Although the use of the :ref:`general reader<general-reader>` is always recommended,
specific readers for SDMX-ML are also available:

.. _sdmx_ml_20_gen_reader:

- DATA_SDMX_ML_2_0_GEN -> pysdmx.io.xml.sdmx20.reader.generic

.. autofunction:: pysdmx.io.xml.sdmx20.reader.generic.read

.. _sdmx_ml_20_compact_reader:

- DATA_SDMX_ML_2_0_COMPACT -> pysdmx.io.xml.sdmx20.reader.compact

.. autofunction:: pysdmx.io.xml.sdmx20.reader.compact.read

- DATA_SDMX_ML_2_0_STR -> pysdmx.io.xml.sdmx20.reader.compact (same reader as Compact)

.. _sdmx_ml_21_gen_reader:

- DATA_SDMX_ML_2_1_GEN -> pysdmx.io.xml.sdmx21.reader.generic

.. autofunction:: pysdmx.io.xml.sdmx21.reader.generic.read

.. _sdmx_ml_21_gents_reader:

- DATA_SDMX_ML_2_1_GENTS -> pysdmx.io.xml.sdmx21.reader.generic (same reader as Generic)

.. _sdmx_ml_21_spe_reader:

- DATA_SDMX_ML_2_1_STR -> pysdmx.io.xml.sdmx21.reader.structure_specific

.. autofunction:: pysdmx.io.xml.sdmx21.reader.structure_specific.read

.. _sdmx_ml_21_spets_reader:

- DATA_SDMX_ML_2_1_STRTS -> pysdmx.io.xml.sdmx21.reader.structure_specific (same reader as Structure Specific)

.. _sdmx_ml_21_structure_reader:

- STRUCTURE_SDMX_ML_2_1 -> pysdmx.io.xml.sdmx21.reader.structure

.. autofunction:: pysdmx.io.xml.sdmx21.reader.structure.read

.. _sdmx_ml_30_spe_reader:

- DATA_SDMX_ML_3_0 -> pysdmx.io.xml.sdmx30.reader.structure_specific

.. autofunction:: pysdmx.io.xml.sdmx30.reader.structure_specific.read

.. _sdmx_ml_30_structure_reader:

- STRUCTURE_SDMX_ML_3_0 -> pysdmx.io.xml.sdmx30.reader.structure

.. autofunction:: pysdmx.io.xml.sdmx30.reader.structure.read

.. _sdmx_ml_31_spe_reader:

- DATA_SDMX_ML_3_1 -> pysdmx.io.xml.sdmx31.reader.structure_specific

.. autofunction:: pysdmx.io.xml.sdmx31.reader.structure_specific.read

.. _sdmx_ml_31_structure_reader:

- STRUCTURE_SDMX_ML_3_1 -> pysdmx.io.xml.sdmx31.reader.structure

.. autofunction:: pysdmx.io.xml.sdmx31.reader.structure.read

After reading the string, we will have a message object that contains a pandas
DataFrame with the data or a structure object with the metadata.


Writing
-------

Although the use of the :ref:`general writer<general-writer>` is always recommended,
specific writers for SDMX-ML are also available:

.. _sdmx_ml_20_gen_writer:

- DATA_SDMX_ML_2_0_GEN -> pysdmx.io.xml.sdmx20.writer.generic

.. autofunction:: pysdmx.io.xml.sdmx20.writer.generic.write

.. _sdmx_ml_20_compact_writer:

- DATA_SDMX_ML_2_0_COMPACT -> pysdmx.io.xml.sdmx20.writer.compact

.. autofunction:: pysdmx.io.xml.sdmx20.writer.compact.write

- DATA_SDMX_ML_2_0_STR -> pysdmx.io.xml.sdmx20.writer.compact (same writer as Compact)

.. _sdmx_ml_21_gen_writer:

- DATA_SDMX_ML_2_1_GEN -> pysdmx.io.xml.sdmx21.writer.generic

.. autofunction:: pysdmx.io.xml.sdmx21.writer.generic.write

.. _sdmx_ml_21_gents_writer:

- DATA_SDMX_ML_2_1_GENTS -> pysdmx.io.xml.sdmx21.writer.generic_ts

.. autofunction:: pysdmx.io.xml.sdmx21.writer.generic_ts.write

.. _sdmx_ml_21_spe_writer:

- DATA_SDMX_ML_2_1_STR -> pysdmx.io.xml.sdmx21.writer.structure_specific

.. autofunction:: pysdmx.io.xml.sdmx21.writer.structure_specific.write

.. _sdmx_ml_21_spets_writer:

- DATA_SDMX_ML_2_1_STRTS -> pysdmx.io.xml.sdmx21.writer.structure_specific_ts

.. autofunction:: pysdmx.io.xml.sdmx21.writer.structure_specific_ts.write

.. _sdmx_ml_21_structure_writer:

- STRUCTURE_SDMX_ML_2_1 -> pysdmx.io.xml.sdmx21.writer.structure

.. autofunction:: pysdmx.io.xml.sdmx21.writer.structure.write

.. _sdmx_ml_30_spe_writer:

- DATA_SDMX_ML_3_0 -> pysdmx.io.xml.sdmx30.writer.structure_specific

.. autofunction:: pysdmx.io.xml.sdmx30.writer.structure_specific.write

.. _sdmx_ml_30_structure_writer:

- STRUCTURE_SDMX_ML_3_0 -> pysdmx.io.xml.sdmx30.writer.structure

.. autofunction:: pysdmx.io.xml.sdmx30.writer.structure.write

.. _sdmx_ml_31_spe_writer:

- DATA_SDMX_ML_3_1 -> pysdmx.io.xml.sdmx31.writer.structure_specific

.. autofunction:: pysdmx.io.xml.sdmx31.writer.structure_specific.write

.. _sdmx_ml_31_structure_writer:

- STRUCTURE_SDMX_ML_3_1 -> pysdmx.io.xml.sdmx31.writer.structure

.. autofunction:: pysdmx.io.xml.sdmx31.writer.structure.write

