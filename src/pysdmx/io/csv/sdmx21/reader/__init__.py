"""SDMX 2.1 CSV reader module."""

from typing import Iterable, List, Sequence

from pysdmx.errors import Invalid
from pysdmx.io.csv.__csv_aux_reader import (
    __generate_datasets_from_sdmx_csv,
    read_csv_chunks,
)
from pysdmx.io.pd import PandasDataset
from pysdmx.toolkit.pd._data_utils import drop_labels


def read_stream(chunks: Iterable[str]) -> List[PandasDataset]:
    """Reads SDMX-CSV 2.1 data given in text chunks.

    pandas reads the text as it needs it, without holding it whole.

    Args:
        chunks: The text of the message, in chunks.

    Returns:
        A list of Pandas Datasets.

    Raises:
        Invalid: If it is an invalid CSV file.
    """
    # Get Dataframe from CSV file
    df_csv = read_csv_chunks(chunks)
    # Drop empty columns
    df_csv = df_csv.dropna(axis=1, how="all")

    # Determine SDMX-CSV version based on column names
    if (
        "STRUCTURE" not in df_csv.columns
        or "STRUCTURE_ID" not in df_csv.columns
    ):
        # Raise an exception if the CSV file is not in SDMX-CSV format
        raise Invalid(
            "Only SDMX-CSV 2.1 is allowed",
            "Invalid SDMX-CSV 2.1 file. "
            "Check the docs for the proper structure on content.",
        )

    # Normalise the nan and <NA> markers to NaN
    df_csv = df_csv.replace({"nan": "NaN", "<NA>": "NaN"})
    df_csv = drop_labels(df_csv)

    # Grouping columns to separate datasets
    grouping_columns = ["STRUCTURE", "STRUCTURE_ID"]
    # Separate SDMX-CSV in different datasets per Structure ID
    list_df = [data for _, data in df_csv.groupby(grouping_columns)]

    # Create a payload dictionary to store datasets with the
    # different unique_ids as keys
    payload = []
    for df in list_df:
        # Generate the datasets (one per action) of each structure
        datasets = __generate_datasets_from_sdmx_csv(
            data=df, references_21=True
        )

        # Add the datasets to the payload
        payload.extend(datasets)

    # Return the payload generated
    return payload


def read(input_str: str) -> Sequence[PandasDataset]:
    """Reads csv data and returns a sequence of Datasets.

    Args:
        input_str: str.

    Returns:
        A Sequence of Pandas Datasets.

    Raises:
        Invalid: If it is an invalid CSV file.
    """
    return read_stream([input_str])
