ALLOWED_ERRORS_CONTENT = [
    "content type is empty",
    # QName value error on StructureSpecific xml files
    "of the xsi:type attribute does not resolve to a type definition.",
    "The type definition is abstract.",
    # The SDMX-ML 2.0 Compact DataSet is in the namespace of the schema of
    # its DSD, which is not bundled, so only the Header is validated
    "Expected is ( {http://www.SDMX.org/resources/SDMXML/schemas/v2_0/"
    "compact}DataSet ).",
]
