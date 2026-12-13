from __future__ import annotations

import os
import re
import hashlib
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

# Importar modelos de schemas si están disponibles
try:
    from govtech_api.pdf_schemas import DatosOCR, ResumenFacturaDTO
    PDF_SCHEMAS_AVAILABLE = True
except Exception:
    PDF_SCHEMAS_AVAILABLE = False


def extract_invoice_signature(text: str) -> Dict[str, Any]:
    """Extract a comprehensive invoice signature from PDF text for duplicate detection.

    The signature combines multiple identifiers (FE number, contract, date, etc.)
    to create a grouping key. This reduces false positives compared to matching
    only the FE number, since different invoices from the same contract may share
    the FE prefix but have different unique identifiers.

    Returns a dict with:
        - 'fe': Folio Electrónico number (e.g., "FE107") or None
        - 'contrato': Contract number or None
        - 'fecha': Invoice date DD/MM/YYYY or None
        - 'valor': Invoice value or None
        - 'concepto': Brief description/concept or None
        - 'nit': NIT/RUT of the issuer or None
        - 'tuple': Hashable tuple (fe, contrato, fecha) for grouping
    """
    # Extract FE (Folio Electrónico) number - DIAN's 8-digit folio
    fe_pattern = re.compile(r"FE\s*(\d{1,8})", re.IGNORECASE)
    fe_match = fe_pattern.search(text)
    fe_number: Optional[str] = f"FE{fe_match.group(1)}" if fe_match else None

    # Extract contract number
    contrato_pattern = re.compile(r"Nro\.\s*Contrato\s*:\s*(\S+)", re.IGNORECASE)
    contrato_match = contrato_pattern.search(text)
    contrato: Optional[str] = contrato_match.group(1) if contrato_match else None

    # Extract invoice date
    fecha_pattern = re.compile(r"Fecha\s*Factura\s*:\s*(\d{2}/\d{2}/\d{4})", re.IGNORECASE)
    fecha_match = fecha_pattern.search(text)
    fecha: Optional[str] = fecha_match.group(1) if fecha_match else None

    # Extract invoice value
    valor_pattern = re.compile(
        r"VALOR[TOTAL]?\s*:\s*[\$,]?\s*([\d,.]+)", re.IGNORECASE
    )
    valor_match = valor_pattern.search(text)
    valor: Optional[str] = valor_match.group(1) if valor_match else None

    # Extract brief concept/description
    concepto_pattern = re.compile(r"Concepto[^:\n]*:([^\n]{0,60})", re.IGNORECASE)
    concepto_match = concepto_pattern.search(text)
    concepto: Optional[str] = concepto_match.group(1).strip() if concepto_match else None

    # Extract NIT/RUT
    nit_pattern = re.compile(r"NIT[^:\n]*:([^\n]{0,40})", re.IGNORECASE)
    nit_match = nit_pattern.search(text)
    nit: Optional[str] = nit_match.group(1).strip() if nit_match else None

    # Build raw details and a grouping tuple
    raw: Dict[str, Any] = {
        "fe": fe_number,
        "contrato": contrato,
        "fecha": fecha,
        "valor": valor,
        "concepto": concepto,
        "nit": nit,
    }

    # Grouping tuple: FE + contrato + fecha reduces false positives
    grouping_tuple: Tuple[Optional[str], Optional[str], Optional[str]] = (
        fe_number,
        contrato,
        fecha,
    )

    return {"raw": raw, "tuple": grouping_tuple}


def compute_text_hash(text: str) -> str:
    """Compute SHA-256 hash of PDF extracted text.

    This detects PDFs with identical content (same text extraction),
    which would be true duplicates if they have different filenames.

    Args:
        text: The full text extracted from a PDF

    Returns:
        Hexadecimal SHA-256 hash string (64 characters)
    """
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def extract_signature_from_ocr_data(ocr_data: Dict[str, Any]) -> Dict[str, Any]:
    """Extract a duplicate detection signature from OCR-extracted data.

    This function takes the structured data extracted by the PDF processor's
    OCR + Groq pipeline and creates a duplicate detection signature from it.

    The signature uses:
    - numero_factura (FE) as the primary identifier
    - fecha_emision as the secondary identifier
    - monto_total as the tertiary identifier (helps distinguish same FE different amounts)
    - nit_emisor as the quaternary identifier (helps distinguish same FE/fecha by different issuers)

    Args:
        ocr_data: Dictionary with OCR-extracted data (can be a DatosOCR model or dict)

    Returns:
        Dict with 'signature' tuple (fe, fecha, monto, nit) and 'raw' dict of extracted fields
    """
    # Convert to dict if it's a Pydantic model
    if PDF_SCHEMAS_AVAILABLE and hasattr(ocr_data, 'model_dump'):
        data = ocr_data.model_dump()
    elif PDF_SCHEMAS_AVAILABLE and hasattr(ocr_data, 'dict'):
        data = ocr_data.dict()
    else:
        data = ocr_data if isinstance(ocr_data, dict) else {}

    # Extract fields with fallbacks
    fe = data.get("numero_factura", data.get("fe", data.get("FE", None)))
    fecha = data.get("fecha_emision", data.get("fecha", None))
    monto = data.get("monto_total", data.get("monto", None))
    nit = data.get("nit_emisor", data.get("nit", None))
    concepto = data.get("concepto_o_rubro", data.get("concepto", None))

    # Build signature tuple: FE + fecha + monto + nit
    # This reduces false positives compared to FE alone
    signature_tuple: Tuple[Optional[str], Optional[str], Optional[str], Optional[str]] = (
        fe,
        fecha,
        monto,
        nit,
    )

    raw: Dict[str, Any] = {
        "fe": fe,
        "fecha": fecha,
        "monto": monto,
        "nit": nit,
        "concepto": concepto,
    }

    return {"signature": signature_tuple, "raw": raw}


def compute_text_hash(text: str) -> str:
    """Compute SHA-256 hash of PDF extracted text.

    This detects PDFs with identical content (same text extraction),
    which would be true duplicates if they have different filenames.

    Args:
        text: The full text extracted from a PDF

    Returns:
        Hexadecimal SHA-256 hash string (64 characters)
    """
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def process_facturas_directory(
    directory: str,
    existing_registry: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, Any]:
    """Process all PDFs in the facturas directory and check for potential duplicates.

    This is a **hybrid approach**:
        - **Metadata grouping**: FE + contrato + fecha (detects facturas relacionadas)
        - **Content grouping**: SHA-256 of extracted text (detects PDFs idénticos)

    Additionally, this function can integrate with an existing registry of
    OCR-extracted invoice data to detect duplicates based on extracted fields
    rather than just raw text.

    Args:
        directory: Path to the directory containing invoice PDFs (relative or absolute).
        existing_registry: Optional dict mapping signature tuples to lists of invoice IDs
            that have been previously processed. If provided, new duplicates will be
            detected against this registry.

    Returns a dict with:
        - 'total_files': Total .pdf files found
        - 'files_processed': Files successfully processed
        - 'details': List of per-file extraction results
        - 'metadata_groups': Dict mapping signature tuples to lists of file names
        - 'content_groups': Dict mapping text hashes to lists of file names
        - 'potential_duplicates': List of metadata-based groups with >1 file
        - 'exact_duplicates': List of content-based groups with >1 file
        - 'ocr_duplicates': List of duplicates detected via OCR data signatures
    """
    pdf_files = sorted(
        [f for f in os.listdir(directory) if f.lower().endswith(".pdf")]
    )

    total_files = len(pdf_files)
    details: List[Dict[str, Any]] = []
    metadata_groups: Dict[
        Tuple[Optional[str], Optional[str], Optional[str]], List[str]
    ] = defaultdict(list)
    content_groups: Dict[str, List[str]] = defaultdict(list)

    # Track OCR-based duplicates
    ocr_duplicates: List[Dict[str, Any]] = []

    # Build a set of already-seen OCR signatures if existing_registry provided
    seen_ocr_signatures: set = set()
    if existing_registry:
        for sig_tuple, invoice_ids in existing_registry.items():
            for sig in sig_tuple:
                seen_ocr_signatures.add(sig)

    for pdf_file in pdf_files:
        filepath = os.path.join(directory, pdf_file)
        file_detail: Dict[str, Any] = {"file": pdf_file}

        try:
            import fitz  # Import perezoso: solo esta función (lectura de PDFs en disco) lo necesita.

            doc = fitz.open(filepath)
            full_text = ""
            for page in doc:
                full_text += page.get_text()

            # 1. Extract metadata signature
            sig = extract_invoice_signature(full_text)
            file_detail.update(sig)
            metadata_groups[sig["tuple"]].append(pdf_file)

            # 2. Compute content hash (detects identical PDFs)
            text_hash = compute_text_hash(full_text)
            file_detail["text_hash"] = text_hash
            content_groups[text_hash].append(pdf_file)

            # 3. Try to detect via OCR data signature (if registry provided)
            if existing_registry and seen_ocr_signatures:
                # Create a simple signature from the file's text for OCR comparison
                # This is a simplified approach - in production would use actual OCR
                ocr_sig = (
                    extract_invoice_signature(full_text).get("raw", {}).get("fe"),
                    extract_invoice_signature(full_text).get("raw", {}).get("fecha"),
                )
                if ocr_sig in seen_ocr_signatures:
                    ocr_duplicates.append(
                        {
                            "type": "ocr",
                            "signature": ocr_sig,
                            "file": pdf_file,
                            "existing_match": True,
                        }
                    )

            details.append(file_detail)

        except Exception as exc:
            file_detail["error"] = str(exc)[:200]
            file_detail["tuple"] = (None, None, None)
            file_detail["text_hash"] = None
            details.append(file_detail)
            # Still group under a None key so we can track errors
            metadata_groups[(None, None, None)].append(pdf_file)
            content_groups[None] if None not in content_groups else content_groups.__setitem__(None, [])
            content_groups[None].append(pdf_file)

    # Extract potential duplicates (metadata groups with >1 file)
    potential_duplicates: List[Dict[str, Any]] = []
    # Extract exact duplicates (content groups with >1 file)
    exact_duplicates: List[Dict[str, Any]] = []
    # Build lookup dict for this function's scope
    detail_map: Dict[str, Dict[str, Any]] = {
        d.get("file"): d for d in details if d.get("file")
    }

    # --- Metadata-based duplicates ---
    for sig, files in metadata_groups.items():
        if len(files) > 1:
            raw_details = [detail_map.get(f, {}) for f in files]
            potential_duplicates.append(
                {
                    "type": "metadata",
                    "signature": {
                        "fe": sig[0],
                        "contrato": sig[1],
                        "fecha": sig[2],
                    },
                    "files": files,
                    "count": len(files),
                    "raw_details": raw_details,
                }
            )

    # --- Content-based exact duplicates ---
    for text_hash, files in content_groups.items():
        if len(files) > 1:
            raw_details = [detail_map.get(f, {}) for f in files]
            exact_duplicates.append(
                {
                    "type": "content",
                    "text_hash": text_hash[:16] + "...",  # Show first 16 chars + ellipsis
                    "files": files,
                    "count": len(files),
                    "raw_details": raw_details,
                }
            )

    # Deduplicate: if something is both metadata and content duplicate,
    # only list it once in potential_duplicates (metadata takes priority)
    potential_duplicates = [
        dup for dup in exact_duplicates if dup["type"] == "metadata"
    ]

    # Rebuild exact_duplicates to only include content duplicates (not metadata)
    content_only_exact = [
        dup for dup in exact_duplicates if dup["type"] == "content"
    ]

    return {
        "total_files": total_files,
        "files_processed": len(details),
        "details": details,
        "metadata_groups": dict(metadata_groups),
        "content_groups": dict(content_groups),
        "potential_duplicates": potential_duplicates,
        "exact_duplicates": content_only_exact,
        "ocr_duplicates": ocr_duplicates,
    }


def print_report(results: Dict[str, Any]) -> None:
    """Print a human-readable duplicate detection report.

    Args:
        results: The output of process_facturas_directory().
    """
    print(f"\n=== DUPLICATE INVOICE DETECTION REPORT ===")
    print(f"Total PDF files: {results['total_files']}")
    print(f"Files processed: {results['files_processed']}")
    print()

    has_duplicates = False

    # Section 1: Metadata-based duplicates (FE + Contrato + Fecha)
    if results["potential_duplicates"]:
        has_duplicates = True
        print(f"📋 POTENTIAL DUPLICATE GROUPS (by metadata: FE+contrato+fecha):")
        print("=" * 60)
        for dup in results["potential_duplicates"]:
            sig = dup["signature"]
            print(
                f"\nGroup: FE={sig['fe']}, Contrato={sig['contrato']}, "
                f"Fecha={sig['fecha']}"
            )
            print(f"  Files ({dup['count']}): {dup['files']}")
            for f in dup["files"]:
                d = next(
                    (d for d in results["details"] if d.get("file") == f), {}
                )
                raw = d.get("raw", {})
                print(
                    f"  - {f}: FE={raw.get('fe')}, Contrato={raw.get('contrato')}, "
                    f"Fecha={raw.get('fecha')}, Valor={raw.get('valor')}, "
                    f"Concepto={raw.get('concepto')[:50] if raw.get('concepto') else 'N/A'}..."
                )
    else:
        print("✅ No potential duplicate groups found based on extractable identifiers.")

    # Section 2: Content-based exact duplicates (same PDF text)
    if results["exact_duplicates"]:
        has_duplicates = True
        print(f"\n🔍 EXACT DUPLICATE GROUPS (by content hash: SHA-256):")
        print("=" * 60)
        for dup in results["exact_duplicates"]:
            print(
                f'\nGroup (hash: {dup["text_hash"]}): Files ({dup["count"]}): '
                f"{dup['files']}"
            )
            for f in dup["files"]:
                print(f"  - {f}")

    # Section 3: OCR-based duplicates (from extracted data)
    if results["ocr_duplicates"]:
        has_duplicates = True
        print(f"\n📋 OCR DUPLICATE GROUPS (by extracted data fields):")
        print("=" * 60)
        for dup in results["ocr_duplicates"]:
            print(
                f'\nGroup (FE={dup["signature"][0]}, Fecha={dup["signature"][1]}): '
                f"Files ({dup['count']}): {dup['files']}"
            )
            for f in dup["files"]:
                print(f"  - {f}")

    # Section 4: Summary comparison
    print(f"\n=== SUMMARY ===")
    print(f"  Total files: {results['total_files']}")
    print(f"  Processed: {results['files_processed']}")
    if results["potential_duplicates"]:
        print(f"  📋 Metadata groups with >1 file: {len(results['potential_duplicates'])}")
    if results["exact_duplicates"]:
        print(f"  🔍 Content groups with >1 file: {len(results['exact_duplicates'])}")
    if results["ocr_duplicates"]:
        print(f"  📋 OCR groups with >1 file: {len(results['ocr_duplicates'])}")

    if not has_duplicates:
        print("  No duplicates of either type detected.")

    print("\n=== Per-file details ===")
    for d in results["details"]:
        print(f"\n  {d['file']}:")
        if "error" in d:
            print(f"    Error: {d['error']}")
        else:
            raw = d.get("raw", {})
            parts = []
            if raw.get("fe"):
                parts.append(f"FE={raw['fe']}")
            if raw.get("contrato"):
                parts.append(f"Contrato={raw['contrato']}")
            if raw.get("fecha"):
                parts.append(f"Fecha={raw['fecha']}")
            if raw.get("valor"):
                parts.append(f"Valor={raw['valor']}")
            if raw.get("concepto"):
                parts.append(f"Concepto={raw['concepto'][:40]}...")
            if "text_hash" in d and d["text_hash"]:
                parts.append(f"Hash={d['text_hash'][:16]}...")
            if not parts:
                print("    (no extractable identifiers)")
            else:
                print(f"    {', '.join(parts)}")


def check_duplicate_by_ocr_data(
    ocr_data: Dict[str, Any],
    registry: Optional[Dict[Tuple[str, str, str, str], List[str]]] = None,
) -> Tuple[bool, Optional[List[str]]]:
    """Check if an invoice represented by OCR data is a duplicate of previously processed invoices.

    This function uses the structured data extracted by the PDF processor's OCR + Groq pipeline
    to determine if this invoice is a duplicate of ones already seen.

    The duplicate check is based on:
    - numero_factura (FE) as primary identifier
    - fecha_emision as secondary identifier  
    - monto_total as tertiary identifier
    - nit_emisor as quaternary identifier

    Args:
        ocr_data: Dictionary or DatosOCR model with extracted invoice data
        registry: Optional dict mapping signature tuples to lists of invoice IDs already seen.
            If None, a new registry is created.

    Returns:
        Tuple of (is_duplicate, duplicate_info)
        - is_duplicate: bool indicating if this is a duplicate
        - duplicate_info: List of matching invoice IDs if duplicate, None otherwise
    """
    # Convert to dict if Pydantic model
    if PDF_SCHEMAS_AVAILABLE and hasattr(ocr_data, 'model_dump'):
        data = ocr_data.model_dump()
    elif PDF_SCHEMAS_AVAILABLE and hasattr(ocr_data, 'dict'):
        data = ocr_data.dict()
    else:
        data = ocr_data if isinstance(ocr_data, dict) else {}

    # Extract signature fields
    fe = data.get("numero_factura", data.get("fe", data.get("FE", None)))
    fecha = data.get("fecha_emision", data.get("fecha", None))
    monto = data.get("monto_total", data.get("monto", None))
    nit = data.get("nit_emisor", data.get("nit", None))

    # Build signature tuple for registry lookup
    signature_tuple: Tuple[str, str, str, str] = (
        fe or "",
        fecha or "",
        monto if monto else "0",
        nit or "",
    )

    # Check against registry
    if registry is None:
        registry = {}

    if signature_tuple in registry:
        return True, registry[signature_tuple]

    # Add to registry
    if signature_tuple not in registry:
        registry[signature_tuple] = []

    return False, None


# Example usage registry (in production would be persistent, e.g., database or Redis)
# _duplicate_registry: Dict[Tuple[str, str, str, str], List[str]] = {}


# export for programmatic use
__all__ = [
    "extract_invoice_signature",
    "compute_text_hash",
    "extract_signature_from_ocr_data",
    "process_facturas_directory",
    "print_report",
    "check_duplicate_by_ocr_data",
]