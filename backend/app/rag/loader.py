import os
from pathlib import Path
from typing import List, Dict, Any
try:
    # pyrefly: ignore [missing-import]
    import pymupdf as fitz
except ImportError:
    # pyrefly: ignore [missing-import]
    import fitz

class DocumentLoader:
    """PDF document loader and text extractor using PyMuPDF (fitz)."""

    @staticmethod
    def load_pdf(file_path: str) -> Dict[str, Any]:
        """
        Extract page-by-page text and metadata from a PDF file.
        Returns:
            Dict with 'page_count', 'file_size', 'pages': List of {'page_number': int, 'text': str}
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"PDF file not found at: {file_path}")

        file_size = path.stat().st_size
        doc = fitz.open(str(path))
        page_count = len(doc)
        pages_data = []

        for page_idx in range(page_count):
            page = doc[page_idx]
            text = page.get_text("text")
            # Clean and normalize whitespace while preserving structure
            cleaned_text = "\n".join([line.strip() for line in text.splitlines() if line.strip()])
            
            if cleaned_text:
                pages_data.append({
                    "page_number": page_idx + 1,  # 1-indexed page number
                    "text": cleaned_text
                })
            else:
                # Page without direct text (e.g. diagram/empty)
                pages_data.append({
                    "page_number": page_idx + 1,
                    "text": ""
                })

        doc.close()

        return {
            "page_count": page_count,
            "file_size": file_size,
            "pages": pages_data
        }
