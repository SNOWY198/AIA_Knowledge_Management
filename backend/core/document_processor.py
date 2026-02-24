"""
Document processing module for parsing various document formats
"""
import os
import logging
from typing import Optional, List, Dict, Any
from pathlib import Path
import tempfile

# PDF processing
try:
    from pypdf import PdfReader
    PYPDF_AVAILABLE = True
except ImportError:
    PYPDF_AVAILABLE = False

# Word processing
try:
    from docx import Document as DocxDocument
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

# Excel processing
try:
    from openpyxl import load_workbook
    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False

from core.config import settings

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Process various document formats and extract text content"""
    
    SUPPORTED_FORMATS = {
        '.pdf': 'process_pdf',
        '.docx': 'process_docx',
        '.doc': 'process_docx',
        '.xlsx': 'process_excel',
        '.xls': 'process_excel',
        '.txt': 'process_text',
        '.md': 'process_text',
    }
    
    def __init__(self):
        self.chunk_size = settings.CHUNK_SIZE
        self.chunk_overlap = settings.CHUNK_OVERLAP
    
    def is_supported(self, file_path: str) -> bool:
        """Check if file format is supported"""
        ext = Path(file_path).suffix.lower()
        return ext in self.SUPPORTED_FORMATS
    
    def get_file_extension(self, filename: str) -> str:
        """Get file extension from filename"""
        return Path(filename).suffix.lower()
    
    def process_document(self, file_path: str) -> Dict[str, Any]:
        """
        Process a document and extract text content
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Dict with 'text', 'chunks', 'metadata', and 'success' keys
        """
        ext = self.get_file_extension(file_path)
        
        if not self.is_supported(file_path):
            return {
                'success': False,
                'text': '',
                'chunks': [],
                'metadata': {},
                'error': f'Unsupported file format: {ext}'
            }
        
        try:
            processor_method = getattr(self, self.SUPPORTED_FORMATS[ext])
            result = processor_method(file_path)
            
            # Add chunks if not already added
            if result['success'] and 'chunks' not in result:
                result['chunks'] = self.create_chunks(result['text'])
            
            # Add metadata
            result['metadata'] = {
                'file_path': file_path,
                'file_type': ext,
                'file_size': os.path.getsize(file_path),
                'chunk_count': len(result.get('chunks', []))
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error processing document {file_path}: {str(e)}")
            return {
                'success': False,
                'text': '',
                'chunks': [],
                'metadata': {},
                'error': str(e)
            }
    
    def process_pdf(self, file_path: str) -> Dict[str, Any]:
        """Process PDF document"""
        if not PYPDF_AVAILABLE:
            return {
                'success': False,
                'text': '',
                'chunks': [],
                'error': 'PyPDF not installed'
            }
        
        try:
            reader = PdfReader(file_path)
            text_parts = []
            
            for page_num, page in enumerate(reader.pages):
                text = page.extract_text()
                if text:
                    text_parts.append(f"[Page {page_num + 1}]\n{text}")
            
            full_text = "\n\n".join(text_parts)
            
            return {
                'success': True,
                'text': full_text,
                'chunks': self.create_chunks(full_text),
                'metadata': {
                    'page_count': len(reader.pages)
                }
            }
            
        except Exception as e:
            logger.error(f"Error processing PDF {file_path}: {str(e)}")
            return {
                'success': False,
                'text': '',
                'chunks': [],
                'error': str(e)
            }
    
    def process_docx(self, file_path: str) -> Dict[str, Any]:
        """Process Word document"""
        if not DOCX_AVAILABLE:
            return {
                'success': False,
                'text': '',
                'chunks': [],
                'error': 'python-docx not installed'
            }
        
        try:
            doc = DocxDocument(file_path)
            text_parts = []
            
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)
            
            # Extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_text.append(cell.text.strip())
                    if row_text:
                        text_parts.append(" | ".join(row_text))
            
            full_text = "\n\n".join(text_parts)
            
            return {
                'success': True,
                'text': full_text,
                'chunks': self.create_chunks(full_text),
                'metadata': {
                    'paragraph_count': len(doc.paragraphs),
                    'table_count': len(doc.tables)
                }
            }
            
        except Exception as e:
            logger.error(f"Error processing DOCX {file_path}: {str(e)}")
            return {
                'success': False,
                'text': '',
                'chunks': [],
                'error': str(e)
            }
    
    def process_excel(self, file_path: str) -> Dict[str, Any]:
        """Process Excel document"""
        if not EXCEL_AVAILABLE:
            return {
                'success': False,
                'text': '',
                'chunks': [],
                'error': 'openpyxl not installed'
            }
        
        try:
            workbook = load_workbook(file_path, data_only=True)
            text_parts = []
            
            for sheet_name in workbook.sheetnames:
                sheet = workbook[sheet_name]
                text_parts.append(f"[Sheet: {sheet_name}]")
                
                sheet_data = []
                for row in sheet.iter_rows(values_only=True):
                    row_data = [str(cell) if cell is not None else "" for cell in row]
                    if any(row_data):
                        sheet_data.append(" | ".join(row_data))
                
                text_parts.append("\n".join(sheet_data))
            
            full_text = "\n\n".join(text_parts)
            
            return {
                'success': True,
                'text': full_text,
                'chunks': self.create_chunks(full_text),
                'metadata': {
                    'sheet_count': len(workbook.sheetnames),
                    'sheet_names': workbook.sheetnames
                }
            }
            
        except Exception as e:
            logger.error(f"Error processing Excel {file_path}: {str(e)}")
            return {
                'success': False,
                'text': '',
                'chunks': [],
                'error': str(e)
            }
    
    def process_text(self, file_path: str) -> Dict[str, Any]:
        """Process plain text document"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
            
            return {
                'success': True,
                'text': text,
                'chunks': self.create_chunks(text),
                'metadata': {
                    'char_count': len(text),
                    'line_count': len(text.split('\n'))
                }
            }
            
        except Exception as e:
            logger.error(f"Error processing text file {file_path}: {str(e)}")
            return {
                'success': False,
                'text': '',
                'chunks': [],
                'error': str(e)
            }
    
    def create_chunks(self, text: str, chunk_size: Optional[int] = None, 
                     chunk_overlap: Optional[int] = None) -> List[str]:
        """
        Split text into overlapping chunks
        
        Args:
            text: Text to split
            chunk_size: Size of each chunk (default: settings.CHUNK_SIZE)
            chunk_overlap: Overlap between chunks (default: settings.CHUNK_OVERLAP)
            
        Returns:
            List of text chunks
        """
        chunk_size = chunk_size or self.chunk_size
        chunk_overlap = chunk_overlap or self.chunk_overlap
        
        if not text:
            return []
        
        chunks = []
        start = 0
        text_length = len(text)
        
        while start < text_length:
            end = min(start + chunk_size, text_length)
            
            # Try to end at a sentence boundary
            if end < text_length:
                # Look for sentence endings
                for i in range(end, max(start + chunk_size // 2, start), -1):
                    if i < text_length and text[i] in '.!?。！？' and (i + 1 >= text_length or text[i + 1] in ' \n'):
                        end = i + 1
                        break
            
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            
            start = end - chunk_overlap
            if start >= end:
                break
        
        return chunks
    
    def get_document_summary(self, text: str, max_length: int = 500) -> str:
        """Get a summary of the document"""
        if len(text) <= max_length:
            return text
        
        # Simple summary: first part of the document
        summary = text[:max_length].strip()
        
        # Try to end at a sentence
        last_sentence_end = max(
            summary.rfind('.'),
            summary.rfind('!'),
            summary.rfind('?'),
            summary.rfind('。'),
            summary.rfind('！'),
            summary.rfind('？')
        )
        
        if last_sentence_end > max_length * 0.5:
            summary = summary[:last_sentence_end + 1]
        
        return summary + "..."


# Global processor instance
document_processor = DocumentProcessor()
