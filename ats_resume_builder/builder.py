import os
import re
import logging
from pathlib import Path
from datetime import datetime

import docx
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

from config import OUTPUT_DIR
from utils import sanitise_filename

# Set up logging
logger = logging.getLogger("builder")

try:
    from docx2pdf import convert
    DOCX2PDF_AVAILABLE = True
except ImportError:
    DOCX2PDF_AVAILABLE = False

class ResumeBuilder:
    def __init__(self, template_path: str = None):
        self.template_path = template_path
        self.output_dir = OUTPUT_DIR
        os.makedirs(self.output_dir, exist_ok=True)
        
    def _add_bottom_border(self, paragraph):
        """Adds a bottom border line to a paragraph for section headings."""
        p = paragraph._p
        pPr = p.get_or_add_pPr()
        pBdr = OxmlElement('w:pBdr')
        pPr.insert_element_before(pBdr,
            'w:shd', 'w:tabs', 'w:suppressAutoHyphens', 'w:kinsoku', 'w:wordWrap',
            'w:overflowPunct', 'w:topLinePunct', 'w:autoSpaceDE', 'w:autoSpaceDN',
            'w:bidi', 'w:adjustRightInd', 'w:snapToGrid', 'w:spacing', 'w:ind',
            'w:contextualSpacing', 'w:mirrorIndents', 'w:suppressOverlap', 'w:jc',
            'w:textDirection', 'w:textAlignment', 'w:textboxTightWrap',
            'w:outlineLvl', 'w:divId', 'w:cnfStyle', 'w:rPr', 'w:sectPr',
            'w:pPrChange'
        )
        bottom = OxmlElement('w:bottom')
        bottom.set(qn('w:val'), 'single')
        bottom.set(qn('w:sz'), '6')
        bottom.set(qn('w:space'), '1')
        bottom.set(qn('w:color'), 'auto')
        pBdr.append(bottom)

    def _add_section_heading(self, doc, title: str):
        """Adds a consistently styled section heading with a horizontal line."""
        # Add spacing before section
        doc.add_paragraph()
        
        p = doc.add_paragraph()
        run = p.add_run(title.upper())
        run.bold = True
        run.font.name = 'Times New Roman'
        run.font.size = Pt(12)
        
        # Add horizontal line below
        self._add_bottom_border(p)
        
    def _add_bullet(self, doc, text: str):
        """Adds a properly indented bullet point with professional styling."""
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.first_line_indent = Inches(-0.15)
        p.paragraph_format.space_after = Pt(0)
        
        run = p.add_run(f"• {text}")
        run.font.name = 'Times New Roman'
        run.font.size = Pt(10)

    def _add_two_column_line(self, doc, left_text: str, right_text: str, bold_left: bool = False, bold_right: bool = False, italic_left: bool = False):
        """Adds a line with text aligned to both left and right margins using a table."""
        table = doc.add_table(rows=1, cols=2)
        table.width = Inches(6.5)
        cell_left = table.cell(0, 0)
        cell_right = table.cell(0, 1)
        
        # Left Text
        p_left = cell_left.paragraphs[0]
        p_left.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run_l = p_left.add_run(left_text)
        run_l.bold = bold_left
        run_l.italic = italic_left
        run_l.font.name = 'Times New Roman'
        run_l.font.size = Pt(10.5)
        
        # Right Text
        p_right = cell_right.paragraphs[0]
        p_right.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        run_r = p_right.add_run(right_text)
        run_r.bold = bold_right
        run_r.font.name = 'Times New Roman'
        run_r.font.size = Pt(10.5)
        
        # Minimize table spacing
        table.rows[0].height = Pt(14)
        for cell in [cell_left, cell_right]:
            cell.vertical_alignment = 1 # Center

    def generate_filename(self, candidate_name: str, company_hint: str = "") -> str:
        safe_name = sanitise_filename(candidate_name)
        safe_company = sanitise_filename(company_hint)
        parts = [safe_name]
        if safe_company:
            parts.append(safe_company)
        parts.append("Resume")
        
        base_name = "_".join(parts)
        filename = f"{base_name}.docx"
        file_path = self.output_dir / filename
        
        if file_path.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{base_name}_{timestamp}.docx"
            
        return filename

    def build_docx(self, data: dict, output_filename: str = None) -> str:
        # Validate data (Part B)
        required_keys = [
            "ats_score_before", "ats_score_after", "matched_keywords",
            "missing_keywords", "candidate_name", "tailored_summary",
            "skills_section", "experience_entries", "education_entries"
        ]
        for key in required_keys:
            if key not in data:
                logger.error(f"Validation failed: Missing key '{key}' in resume data.")
                raise ValueError(f"Missing required key '{key}' in resume data.")

        if not output_filename:
            company_hint = ""
            if data.get("experience_entries"):
                company_hint = data["experience_entries"][0].get("company", "")
            output_filename = self.generate_filename(data.get("candidate_name", "Candidate"), company_hint)
            
        output_path = self.output_dir / output_filename
        logger.info(f"Building DOCX: {output_path}")
        
        if self.template_path and os.path.exists(self.template_path):
            logger.info("Using template for generation.")
            doc = self._fill_template(data)
        else:
            logger.info("No template provided or found. Building from scratch.")
            doc = self._build_from_scratch(data)
            
        doc.save(str(output_path))
        return str(output_path)
        
    def _fill_template(self, data: dict) -> docx.Document:
        doc = docx.Document(self.template_path)
        
        replacements = {
            "{{CANDIDATE_NAME}}": data.get("candidate_name", ""),
            "{{CANDIDATE_EMAIL}}": data.get("candidate_email", ""),
            "{{CANDIDATE_PHONE}}": data.get("candidate_phone", ""),
            "{{CANDIDATE_LOCATION}}": data.get("candidate_location", ""),
            "{{CANDIDATE_LINKEDIN}}": data.get("candidate_linkedin", ""),
            "{{SUMMARY}}": data.get("tailored_summary", ""),
            "{{SKILLS}}": " • ".join(data.get("skills_section", [])),
            "{{CERTIFICATIONS}}": "\n".join(data.get("certifications", []))
        }
        
        for p in doc.paragraphs:
            for token, value in replacements.items():
                if token in p.text:
                    p.text = p.text.replace(token, str(value) if value else "")
            
            if "{{EXPERIENCE}}" in p.text:
                p.text = p.text.replace("{{EXPERIENCE}}", "")
                self._insert_experience_after(p, data.get("experience_entries", []))
                
            if "{{EDUCATION}}" in p.text:
                p.text = p.text.replace("{{EDUCATION}}", "")
                self._insert_education_after(p, data.get("education_entries", []))
                
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        for token, value in replacements.items():
                            if token in p.text:
                                p.text = p.text.replace(token, str(value) if value else "")
                                
        return doc

    def _insert_experience_after(self, paragraph, entries: list):
        for entry in reversed(entries):
            title_p = OxmlElement('w:p')
            paragraph._p.addnext(title_p)
            p_obj = docx.text.paragraph.Paragraph(title_p, paragraph._parent)
            
            title = entry.get("title", "")
            company = entry.get("company", "")
            dates = entry.get("dates", "")
            
            run = p_obj.add_run(f"{title}")
            run.bold = True
            if company or dates:
                p_obj.add_run(f" | {company} | {dates}")
                
            bullets = entry.get("bullets", [])
            for bullet in reversed(bullets):
                bp = OxmlElement('w:p')
                title_p.addnext(bp)
                bp_obj = docx.text.paragraph.Paragraph(bp, paragraph._parent)
                bp_obj.paragraph_format.left_indent = Inches(0.25)
                bp_obj.add_run(f"• {bullet}").font.name = 'Calibri'

    def _insert_education_after(self, paragraph, entries: list):
        for entry in reversed(entries):
            deg_p = OxmlElement('w:p')
            paragraph._p.addnext(deg_p)
            p_obj = docx.text.paragraph.Paragraph(deg_p, paragraph._parent)
            
            degree = entry.get("degree", "")
            inst = entry.get("institution", "")
            dates = entry.get("dates", "")
            details = entry.get("details", "")
            
            run = p_obj.add_run(f"{degree}")
            run.bold = True
            if inst or dates:
                p_obj.add_run(f", {inst} | {dates}")
                
            if details:
                dp = OxmlElement('w:p')
                deg_p.addnext(dp)
                dp_obj = docx.text.paragraph.Paragraph(dp, paragraph._parent)
                dp_obj.add_run(details)

    def _build_from_scratch(self, data: dict) -> docx.Document:
        doc = docx.Document()
        
        # Set narrow margins (Common for ATS)
        for section in doc.sections:
            section.top_margin = Inches(0.75)
            section.bottom_margin = Inches(0.75)
            section.left_margin = Inches(0.75)
            section.right_margin = Inches(0.75)
            
        style = doc.styles['Normal']
        style.font.name = 'Times New Roman'
        style.font.size = Pt(10.5)
        style.paragraph_format.space_after = Pt(0)
        
        # 1. Header (Name & Contact)
        p_name = doc.add_paragraph()
        run_name = p_name.add_run(str(data.get("candidate_name", "First Last")))
        run_name.bold = True
        run_name.font.size = Pt(18)
        
        contact_parts = []
        if data.get("candidate_email"): contact_parts.append(data["candidate_email"])
        if data.get("candidate_phone"): contact_parts.append(data["candidate_phone"])
        if data.get("candidate_location"): contact_parts.append(data["candidate_location"])
        if data.get("candidate_linkedin"): contact_parts.append(data["candidate_linkedin"])
                
        p_contact = doc.add_paragraph()
        run_contact = p_contact.add_run(" | ".join(contact_parts))
        run_contact.font.size = Pt(10)
        
        # 2. Professional Summary (Optional but common)
        summary = data.get("tailored_summary")
        if summary:
            self._add_section_heading(doc, "Summary")
            p_sum = doc.add_paragraph(str(summary))
            p_sum.paragraph_format.space_before = Pt(5)

        # 3. Experience Section
        exp_entries = data.get("experience_entries", [])
        if exp_entries:
            self._add_section_heading(doc, "Experience")
            for exp in exp_entries:
                # Company | Dates
                self._add_two_column_line(
                    doc, 
                    exp.get("company", "Company Name"), 
                    exp.get("dates", "Date Range"),
                    bold_left=True, bold_right=True
                )
                # Job Title | Location
                self._add_two_column_line(
                    doc, 
                    exp.get("title", "Job Title"), 
                    data.get("candidate_location", ""), # Using candidate location as placeholder for job location if not present
                    italic_left=True
                )
                # Bullets
                for bullet in exp.get("bullets", []):
                    self._add_bullet(doc, bullet)
                doc.add_paragraph().paragraph_format.space_after = Pt(2) # Small spacer

        # 4. Education Section
        edu_entries = data.get("education_entries", [])
        if edu_entries:
            self._add_section_heading(doc, "Education")
            for edu in edu_entries:
                # Institution | Dates
                self._add_two_column_line(
                    doc, 
                    edu.get("institution", "University Name"), 
                    edu.get("dates", "Graduation Date"),
                    bold_left=True, bold_right=True
                )
                # Degree
                p_deg = doc.add_paragraph()
                r_deg = p_deg.add_run(edu.get("degree", ""))
                r_deg.font.name = 'Times New Roman'
                
                if edu.get("details"):
                    self._add_bullet(doc, edu.get("details"))
                doc.add_paragraph().paragraph_format.space_after = Pt(2)

        # 5. Skills & Other (The "OTHER" section in the image)
        self._add_section_heading(doc, "Other")
        
        # Skills
        skills = data.get("skills_section", [])
        if skills:
            p_skills = doc.add_paragraph()
            r_s_lab = p_skills.add_run("• Technical Skills: ")
            r_s_lab.bold = True
            p_skills.add_run(", ".join(skills))
            
        # Certs
        certs = data.get("certifications", [])
        if certs:
            p_certs = doc.add_paragraph()
            r_c_lab = p_certs.add_run("• Certifications & Training: ")
            r_c_lab.bold = True
            p_certs.add_run(", ".join(certs))
        
        # Languages (If present in summary or just a placeholder for logic)
        # For now we use the required fields.
                
        return doc
        
    def preview_text(self, data: dict) -> str:
        """Returns a plain-text version of the resume data."""
        lines = []
        lines.append(data.get("candidate_name", "NAME").upper())
        contact = []
        for pk in ["candidate_email", "candidate_phone", "candidate_location", "candidate_linkedin"]:
            if data.get(pk): contact.append(data[pk])
        lines.append(" | ".join(contact))
        lines.append("\n" + "="*20 + "\n")
        
        lines.append("PROFESSIONAL SUMMARY")
        lines.append(data.get("tailored_summary", ""))
        lines.append("\n" + "="*20 + "\n")
        
        lines.append("SKILLS")
        lines.append(", ".join(data.get("skills_section", [])))
        lines.append("\n" + "="*20 + "\n")
        
        lines.append("EXPERIENCE")
        for exp in data.get("experience_entries", []):
            lines.append(f"{exp.get('title')} | {exp.get('company')} | {exp.get('dates')}")
            for b in exp.get("bullets", []):
                lines.append(f"• {b}")
            lines.append("")
            
        lines.append("\n" + "="*20 + "\n")
        lines.append("EDUCATION")
        for edu in data.get("education_entries", []):
            lines.append(f"{edu.get('degree')} | {edu.get('institution')} | {edu.get('dates')}")
            if edu.get("details"): lines.append(edu["details"])
            
        return "\n".join(lines)

    def convert_to_pdf(self, docx_path: str) -> str:
        pdf_path = str(Path(docx_path).with_suffix(".pdf"))
        if not DOCX2PDF_AVAILABLE:
            logger.warning("docx2pdf is not available or not installed. Skipping PDF conversion.")
            return None
            
        try:
            logger.info(f"Converting to PDF: {pdf_path}")
            convert(docx_path, pdf_path)
            if os.path.exists(pdf_path):
                return pdf_path
            else:
                logger.error(f"Conversion reported success but {pdf_path} not found.")
                return None
        except Exception as e:
            logger.error(f"docx2pdf failed to convert to PDF. Error: {e}")
            return None

def build_resume(data: dict, template_path: str = None, to_pdf: bool = False) -> dict:
    builder = ResumeBuilder(template_path=template_path)
    docx_path = builder.build_docx(data)
    
    pdf_path = None
    if to_pdf:
        pdf_path = builder.convert_to_pdf(docx_path)
        
    return {"docx_path": docx_path, "pdf_path": pdf_path}

def build_cover_letter(text: str, output_filename: str = None) -> str:
    from datetime import datetime
    builder = ResumeBuilder()
    
    if not output_filename:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f"Cover_Letter_{timestamp}.docx"
        
    output_path = builder.output_dir / output_filename
    builder.logger = logging.getLogger("builder")
    builder.logger.info(f"Building Cover Letter DOCX: {output_path}")
    
    doc = docx.Document()
    
    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
        
    style = doc.styles['Normal']
    style.font.name = 'Times New Roman'
    style.font.size = Pt(11)
    
    for p_text in text.split('\n'):
        p = doc.add_paragraph(p_text.strip())
        p.paragraph_format.space_after = Pt(8)
        
    doc.save(str(output_path))
    return str(output_path)
