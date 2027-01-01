Using pysdmx with an AI assistant
=================================

This guide provides a starting point for analysts using an assistant to
discover SDMX data. For the full connector workflow, see :doc:`dc`. Review
generated queries and check the selected dataflow and dimensions before
retrieving observations.

Install the data and query extras in your environment:

.. code-block:: console

   python -m pip install "pysdmx[data,dc]"

List the dataflows exposed by a service and inspect a specific one:

.. code-block:: python

   from pysdmx.api.dc import Endpoints
   from pysdmx.api.dc.pd import PandasConnector

   conn = PandasConnector(Endpoints.BIS)
   flows = conn.dataflows()
   for flow in flows:
       print(flow.short_urn, flow.name)

   flow_ref = input("Copy a displayed dataflow reference: ").strip()
   matches = [flow for flow in flows if flow.short_urn == flow_ref]
   if len(matches) != 1:
       raise ValueError("Expected exactly one matching dataflow")
   detail = conn.dataflow(matches[0])
   for dimension in detail.components.dimensions:
       print(dimension.id)

Use the listed dimensions and codes to form a narrow query. Check whether
country codes identify a reporting or counterparty dimension before using
them. If the request is ambiguous, ask which one is intended. When
``TIME_PERIOD`` is present, the pandas connector normally puts it in the
DataFrame index. Check the index before filtering locally.

For more detailed guidance for assistants, see the
`data discovery and retrieval skill
<https://github.com/bis-med-it/pysdmx/blob/develop/.agents/skills/data-discovery-and-retrieval/SKILL.md>`_.
