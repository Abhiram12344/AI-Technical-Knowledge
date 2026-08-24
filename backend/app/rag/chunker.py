from typing import List, Dict, Any

class PageAwareChunker:
    """
    Page-aware text chunking.
    Splits page contents into manageable overlapping chunks while preserving:
    - document_id
    - page_number
    - chunk_index
    - token/char count
    """

    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 100):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_document(
        self,
        pages: List[Dict[str, Any]],
        document_id: int,
        user_id: int
    ) -> List[Dict[str, Any]]:
        """
        Takes extracted pages and returns structured chunk dictionaries.
        """
        chunks = []
        global_chunk_idx = 0

        for page in pages:
            page_num = page["page_number"]
            page_text = page["text"].strip()

            if not page_text:
                continue

            # If page text fits within one chunk
            if len(page_text) <= self.chunk_size:
                chunks.append({
                    "document_id": document_id,
                    "user_id": user_id,
                    "page_number": page_num,
                    "chunk_index": global_chunk_idx,
                    "content": page_text,
                    "token_count": len(page_text.split())
                })
                global_chunk_idx += 1
            else:
                # Sliding window chunking with overlap
                start = 0
                step = self.chunk_size - self.chunk_overlap
                if step <= 0:
                    step = self.chunk_size // 2

                while start < len(page_text):
                    end = min(start + self.chunk_size, len(page_text))
                    
                    # Try to break at a paragraph or sentence boundary if possible
                    if end < len(page_text):
                        last_period = page_text.rfind(". ", start, end)
                        last_newline = page_text.rfind("\n", start, end)
                        break_point = max(last_period, last_newline)
                        if break_point > start + (self.chunk_size // 2):
                            end = break_point + 1

                    chunk_str = page_text[start:end].strip()
                    if chunk_str:
                        chunks.append({
                            "document_id": document_id,
                            "user_id": user_id,
                            "page_number": page_num,
                            "chunk_index": global_chunk_idx,
                            "content": chunk_str,
                            "token_count": len(chunk_str.split())
                        })
                        global_chunk_idx += 1

                    if end >= len(page_text):
                        break
                    start += step

        return chunks
