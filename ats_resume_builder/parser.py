import os
import sys
import unicodedata
import re
import logging
from pathlib import Path
import docx
import PyPDF2

from utils import truncate_text

# Set up logging
logger = logging.getLogger("parser")

class DocumentParser:
    def parse(self, file_path: str, max_chars: int = 12000) -> str:
        if not os.path.exists(file_path):
            logger.error(f"File not found: {file_path}")
            raise FileNotFoundError(f"File not found: {file_path}")
            
        ext = Path(file_path).suffix.lower()
        logger.info(f"Parsing document: {file_path} (ext: {ext})")
        
        try:
            if ext == '.docx':
                raw_text = self._parse_docx(file_path)
            elif ext == '.pdf':
                raw_text = self._parse_pdf(file_path)
            elif ext == '.txt':
                raw_text = self._parse_txt(file_path)
            else:
                logger.error(f"Unsupported format: {ext}")
                raise ValueError(f"Unsupported file format: {ext}. Supported formats are .docx, .pdf, .txt")
                
            clean = self.clean_text(raw_text)
            return truncate_text(clean, max_chars)
            
        except (ValueError, FileNotFoundError):
            raise
        except Exception as e:
            logger.error(f"Parsing error for {file_path}: {e}")
            raise RuntimeError(f"Failed to parse document: {str(e)}") from e

    def _parse_docx(self, file_path: str) -> str:
        doc = docx.Document(file_path)
        text_blocks = []
        
        # Extract paragraph text
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                text_blocks.append(text)
                
        # Extract text from tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    cell_text = cell.text.strip()
                    if cell_text:
                        text_blocks.append(cell_text)
                        
        return "\n".join(text_blocks)

    def _parse_pdf(self, file_path: str) -> str:
        text_blocks = []
        with open(file_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            
            if reader.is_encrypted:
                logger.warning(f"Encrypted PDF: {file_path}")
                raise RuntimeError(f"PDF document is encrypted and cannot be read: {file_path}")
                
            for i, page in enumerate(reader.pages):
                page_text = page.extract_text()
                if page_text:
                    text_blocks.append(page_text)
                else:
                    logger.debug(f"No text extracted from page {i} of {file_path}")
                    
        return "\n".join(text_blocks)

    def _parse_txt(self, file_path: str) -> str:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            with open(file_path, 'r', encoding='latin-1') as f:
                return f.read()

    def clean_text(self, raw: str) -> str:
        # Normalize unicode characters
        cleaned = unicodedata.normalize('NFKD', raw)
        # Strip leading/trailing whitespace
        cleaned = cleaned.strip()
        # Remove excessive blank lines (max 2 consecutive)
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
        return cleaned

def parse_document(file_path: str) -> str:
    parser = DocumentParser()
    return parser.parse(file_path)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python parser.py <path_to_document>")
        sys.exit(1)
        
    file_path = sys.argv[1]
    try:
        text = parse_document(file_path)
        print(f"--- Document Parsed: {file_path} ---")
        print(f"Total Characters: {len(text)}")
        print("--- Preview ---")
        print(text[:500])
        print("\n..." if len(text) > 500 else "")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
