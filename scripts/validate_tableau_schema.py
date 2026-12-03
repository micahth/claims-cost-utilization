"""Validate a TWB against a local Tableau XSD using libxml2."""

import ctypes
import ctypes.util
import sys
import tempfile
from pathlib import Path


def validate(workbook: Path, schema: Path) -> None:
    library = ctypes.util.find_library("xml2")
    if not library:
        raise RuntimeError("libxml2 is required for schema validation")
    xml = ctypes.CDLL(library)
    signatures = {
        "xmlSchemaNewParserCtxt": ([ctypes.c_char_p], ctypes.c_void_p),
        "xmlSchemaParse": ([ctypes.c_void_p], ctypes.c_void_p),
        "xmlSchemaNewValidCtxt": ([ctypes.c_void_p], ctypes.c_void_p),
        "xmlSchemaValidateFile": ([ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int], ctypes.c_int),
        "xmlSchemaFreeValidCtxt": ([ctypes.c_void_p], None),
        "xmlSchemaFree": ([ctypes.c_void_p], None),
        "xmlSchemaFreeParserCtxt": ([ctypes.c_void_p], None),
    }
    for name, (arguments, result) in signatures.items():
        function = getattr(xml, name)
        function.argtypes = arguments
        function.restype = result
    # Tableau's published XSD imports these namespaces without schema locations.
    # Supply local declarations so libxml2 can resolve the referenced attributes.
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        (temp / "user.xsd").write_text(
            '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" '
            'targetNamespace="http://www.tableausoftware.com/xml/user">'
            '<xs:attributeGroup name="UserAttributes-AG"><xs:anyAttribute '
            'namespace="http://www.tableausoftware.com/xml/user" processContents="lax"/>'
            '</xs:attributeGroup></xs:schema>', encoding="utf-8")
        (temp / "xml.xsd").write_text(
            '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" '
            'targetNamespace="http://www.w3.org/XML/1998/namespace">'
            '<xs:attribute name="base" type="xs:anyURI"/></xs:schema>', encoding="utf-8")
        schema_text = schema.read_text(encoding="utf-8")
        for namespace, filename in (
            ("http://www.tableausoftware.com/xml/user", "user.xsd"),
            ("http://www.w3.org/XML/1998/namespace", "xml.xsd"),
        ):
            original = f'<xs:import namespace="{namespace}"/>'
            if original not in schema_text:
                raise ValueError(f"Expected schema import not found: {namespace}")
            schema_text = schema_text.replace(original, f'<xs:import namespace="{namespace}" schemaLocation="{filename}"/>')
        local_schema = temp / "tableau.xsd"
        local_schema.write_text(schema_text, encoding="utf-8")
        _validate_file(xml, workbook, local_schema)


def _validate_file(xml, workbook: Path, schema: Path) -> None:
    parser = xml.xmlSchemaNewParserCtxt(str(schema).encode())
    if not parser:
        raise RuntimeError(f"Unable to read schema: {schema}")
    try:
        parsed_schema = xml.xmlSchemaParse(parser)
        if not parsed_schema:
            raise RuntimeError(f"Unable to parse schema: {schema}")
        try:
            context = xml.xmlSchemaNewValidCtxt(parsed_schema)
            if not context:
                raise RuntimeError("Unable to create schema validation context")
            try:
                if xml.xmlSchemaValidateFile(context, str(workbook).encode(), 0) != 0:
                    raise ValueError(f"{workbook} failed Tableau schema validation")
            finally:
                xml.xmlSchemaFreeValidCtxt(context)
        finally:
            xml.xmlSchemaFree(parsed_schema)
    finally:
        xml.xmlSchemaFreeParserCtxt(parser)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python scripts/validate_tableau_schema.py workbook.twb schema.xsd")
    validate(Path(sys.argv[1]), Path(sys.argv[2]))
