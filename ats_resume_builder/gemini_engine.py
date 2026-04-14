import json
import logging
import time
import google.generativeai as genai
from config import GEMINI_API_KEY, MODEL_NAME
from utils import estimate_token_count, truncate_text

# Set up logging
logger = logging.getLogger("ai_engine")

class GeminiEngine:
    def __init__(self):
        self.api_key = GEMINI_API_KEY
        self.model_name = MODEL_NAME
        genai.configure(api_key=self.api_key)
        
        # We enforce JSON output using Gemini's native JSON mode capability if supported,
        # or just instruction-based generation. 
        # For gemini-1.5-pro or gemini-2.5-flash, standard GenerationConfig supports response_mime_type
        self.generation_config = genai.types.GenerationConfig(
            response_mime_type="application/json",
            temperature=0.2, # Low temperature for more deterministic/structured output
        )
        self.model = genai.GenerativeModel(
            model_name=self.model_name,
            generation_config=self.generation_config,
            system_instruction=self._build_system_prompt()
        )
        
    def analyse_and_tailor(self, job_description: str, resume_text: str, linkedin_text: str = "", target_job_title: str = "", template_hints: str = "") -> dict:
        combined_len = len(job_description) + len(resume_text) + len(linkedin_text) + len(template_hints)
        est_tokens = estimate_token_count(job_description + resume_text + linkedin_text + template_hints)
        logger.info(f"Preparing AI request. Combined input chars: {combined_len}, Estimated tokens: {est_tokens}")
        
        # Truncate input if it's exceedingly large, though Gemini handles up to 1M-2M tokens normally.
        # Still good to keep limits for cost and speed.
        if combined_len > 100000:
            logger.warning(f"Input exceeds 100000 chars ({combined_len}). Truncating for safety.")
            job_description = truncate_text(job_description, 35000)
            resume_text = truncate_text(resume_text, 35000)
            linkedin_text = truncate_text(linkedin_text, 30000)
        
        user_prompt = self._build_user_prompt(job_description, resume_text, linkedin_text, target_job_title, template_hints)
        
        # Exponential backoff (max 3 retries)
        for attempt in range(3):
            try:
                logger.info(f"Calling Gemini API ({self.model_name}) (Attempt {attempt + 1}/3)...")
                
                response = self.model.generate_content(user_prompt)
                
                if not response.text:
                    raise RuntimeError("Empty response content from Gemini.")
                
                parsed_data = self._parse_content(response.text)
                validated = self._validate_output(parsed_data)
                logger.info("Gemini response received and validated successfully.")
                return validated
                
            except Exception as e:
                logger.error(f"Error on attempt {attempt + 1}: {str(e)}")
                if attempt < 2:
                    delay = 2 if attempt == 0 else 4
                    logger.warning(f"Retrying in {delay}s...")
                    time.sleep(delay)
                else:
                    logger.critical("AI Engine failed after all retry attempts.")
                    raise RuntimeError(f"AI Engine failed after all attempts. Last error: {str(e)}")

    def rewrite_section(self, full_resume_text: str, highlighted_text: str, user_prompt: str) -> str:
        """Takes a highlighted portion of the resume and a user prompt, and returns the rewritten section."""
        logger.info("Calling Gemini API to rewrite highlighted section...")
        system_instruction = (
            "You are an expert ATS resume strategist and professional resume writer.\n"
            "Your task is to take a highlighted piece of a resume and rewrite it exactly according to the user's instructions.\n"
            "You must output ONLY the rewritten text, nothing else. Do not use markdown quotes unless necessary. Preserve the formatting as much as possible."
        )
        model = genai.GenerativeModel(
            model_name=self.model_name,
            system_instruction=system_instruction
        )
        
        prompt = f"Here is the context (the full resume preview):\n{full_resume_text}\n\nHere is the exact highlighted text the user selected:\n{highlighted_text}\n\nUser's Instructions to Rewrite:\n{user_prompt}\n\nPlease provide ONLY the final rewritten text that should replace the highlighted portion."
        
        response = model.generate_content(prompt)
        if not response.text:
            raise RuntimeError("Empty response from AI for rewrite.")
        return response.text.strip()

    def reparse_edited_text(self, edited_text: str) -> dict:
        """Takes a plain-text version of an edited resume preview and restructures it into the JSON schema."""
        logger.info("Calling Gemini API to re-parse edited text back to JSON format...")
        prompt = f"I have a plain-text resume that has been edited. Extract the information and populate the following JSON schema.\n\n## EDITED RESUME TEXT:\n{edited_text}\n\n## SCHEMA REQUIRED:\n" + """
{
  "ats_score_before": 0,
  "ats_score_after": 0,
  "matched_keywords": [],
  "missing_keywords": [],
  "candidate_name": "",
  "candidate_email": "",
  "candidate_phone": "",
  "candidate_location": "",
  "candidate_linkedin": "",
  "tailored_summary": "",
  "skills_section": [],
  "experience_entries": [
    {
      "title": "",
      "company": "",
      "dates": "",
      "bullets": []
    }
  ],
  "education_entries": [
    {
      "degree": "",
      "institution": "",
      "dates": "",
      "details": ""
    }
  ],
  "certifications": [],
  "ats_tips": []
}

Return ONLY the valid JSON, no markdown fences.
"""
        response = self.model.generate_content(prompt)
        if not response.text:
            raise RuntimeError("Empty response from AI for re-parsing.")
        parsed_data = self._parse_content(response.text)
        return self._validate_output(parsed_data)

    def _parse_content(self, content: str) -> dict:
        content = content.strip()
        
        # Strip markdown fences if present (fallback in case it still produces markdown fences)
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
            
        if content.endswith("```"):
            content = content[:-3]
            
        content = content.strip()
        
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            preview = content[:200]
            logging.error(f"Malformed JSON from AI: {preview}...")
            raise RuntimeError(f"AI returned malformed JSON: {str(e)}\nRaw Response preview: {preview}")

    def _build_system_prompt(self) -> str:
        return (
            "You are a master-level ATS resume strategist, recruitment expert, and professional resume writer.\n"
            "You specialise in deep analysis, creating highly detailed narratives, keyword optimisation, and ATS compatibility.\n"
            "You always return your output as valid, parseable JSON with no extra commentary or markdown.\n"
            "Your rewrites must be extremely detailed, professional, and expansive. You do not just create brief one-liners; "
            "you build robust, 2-3 sentence bullet points or long quantified sentences heavily injected with keywords from the JD.\n"
            "You never fabricate experience, but you must deeply expand upon the provided experience using the JD as a guide, "
            "emphasising aspects of the candidate's background that perfectly align with the roles and responsibilities in the JD."
        )
        
    def _build_user_prompt(self, job_description: str, resume_text: str, linkedin_text: str, target_job_title: str, template_hints: str) -> str:
        hints = template_hints if template_hints else "Standard chronological ATS format"
        title_block = f"\n## TARGET JOB TITLE\n{target_job_title}" if target_job_title else ""
        prompt = f"""Analyse the job description and current resume below. Produce a fully tailored resume optimised for ATS systems.
{title_block}

## JOB DESCRIPTION
{job_description}

## CURRENT RESUME
{resume_text}

## LINKEDIN PROFILE (ADDITIONAL CONTEXT)
{linkedin_text}

## TEMPLATE HINTS
{hints}

## YOUR TASK
You must generate a highly detailed resume. For each experience entry, write 4-6 extensive, quantified, and extremely elaborate bullet points. You must use exactly the terminology, tools, and methodologies requested in the Job Description. Expand on the candidate's existing experience (using their Resume and LinkedIn Profile) to demonstrate absolute mastery of the JD's requirements.

Return a single valid JSON object exactly following this schema:

{{
  "ats_score_before": <integer 0-100, estimated ATS match of original resume>,
  "ats_score_after": <integer 0-100, estimated ATS match of tailored resume>,
  "matched_keywords": [<list of strings — keywords from JD found in resume>],
  "missing_keywords": [<list of strings — important JD keywords not in resume>],
  "candidate_name": "<extracted from resume>",
  "candidate_email": "<extracted from resume>",
  "candidate_phone": "<extracted from resume>",
  "candidate_location": "<extracted from resume>",
  "candidate_linkedin": "<extracted from resume or empty string>",
  "tailored_summary": "<3-4 sentence professional summary rewritten for this JD>",
  "skills_section": [<list of strings — relevant skills prioritised for this JD>],
  "experience_entries": [
    {{
      "title": "<job title>",
      "company": "<company name>",
      "dates": "<start – end dates>",
      "bullets": [<list of 4-6 extensive, highly detailed, multi-sentence achievement-oriented bullet strings, perfectly tailored to JD>]
    }}
  ],
  "education_entries": [
    {{
      "degree": "<degree name>",
      "institution": "<institution name>",
      "dates": "<graduation year or date range>",
      "details": "<optional: GPA, honours, relevant coursework>"
    }}
  ],
  "certifications": [<list of strings, or empty list>],
  "ats_tips": [<list of 3-5 actionable strings advising the candidate on further improvements>]
}}

Return ONLY the JSON. No preamble. No explanation. No markdown fences.
"""
        return prompt
            
    def _validate_output(self, data: dict) -> dict:
        required_keys = [
            "ats_score_before", "ats_score_after", "matched_keywords",
            "missing_keywords", "candidate_name", "tailored_summary",
            "skills_section", "experience_entries", "education_entries"
        ]
        
        optional_keys = {
            "candidate_email": "",
            "candidate_phone": "",
            "candidate_location": "",
            "candidate_linkedin": "",
            "certifications": [],
            "ats_tips": []
        }
        
        for key in required_keys:
            if key not in data:
                raise RuntimeError(f"Validation Error: Missing required key from Gemini output: {key}")
                
        for key, default_val in optional_keys.items():
            if key not in data:
                data[key] = default_val
                
        return data

    def generate_cover_letter_text(self, job_description: str, resume_text: str, linkedin_text: str = "", target_job_title: str = "") -> str:
        logger.info("Calling Gemini API to generate cover letter...")
        
        system_instruction = (
            "You are an expert executive recruiter and professional cover letter writer.\n"
            "Produce a highly compelling, professional, yet personalized cover letter based on the candidate's provided experience and the target job description.\n"
            "Return ONLY the plain text of the cover letter. Do not include markdown blocks, preamble, or commentary."
        )
        
        model = genai.GenerativeModel(
            model_name=self.model_name,
            system_instruction=system_instruction
        )
        
        prompt = f"""Write a tailored Cover Letter for this candidate applying for the target role.

## TARGET JOB TITLE
{target_job_title}

## JOB DESCRIPTION
{job_description}

## CANDIDATE RESUME
{resume_text}

## CANDIDATE LINKEDIN
{linkedin_text}

Instructions:
1. Include a formal header with placeholder fields like [Date], [Hiring Manager Name] (if applicable), etc.
2. In the opening, express enthusiasm for the specific role and company based on the JD.
3. Highlight 2-3 specific achievements from the Resume/LinkedIn that perfectly align with the top requirements of the JD.
4. Conclude with a strong call to action.
5. Provide ONLY the text of the cover letter.
"""
        response = model.generate_content(prompt)
        if not response.text:
            raise RuntimeError("Empty response from AI for cover letter generation.")
        return response.text.strip()

def tailor_resume(job_description: str, resume_text: str, linkedin_text: str = "", target_job_title: str = "", template_hints: str = "") -> dict:
    engine = GeminiEngine()
    return engine.analyse_and_tailor(job_description, resume_text, linkedin_text, target_job_title, template_hints)

def generate_cover_letter(job_description: str, resume_text: str, linkedin_text: str = "", target_job_title: str = "") -> str:
    engine = GeminiEngine()
    return engine.generate_cover_letter_text(job_description, resume_text, linkedin_text, target_job_title)

if __name__ == "__main__":
    sample_jd = (
        "Looking for a Python Developer with 3+ years of experience. "
        "Must know Tkinter, PyPDF2, and API integration. Strong problem-solving skills required."
    )
    sample_resume = (
        "Jane Doe\njane.doe@email.com\nPython Developer with 4 years of experience. "
        "Familiar with Tkinter, Flask, and basic scripting. Built several desktop applications."
    )
    
    print("Testing AI Engine... (Requires valid GEMINI_API_KEY in .env)")
    try:
        result = tailor_resume(sample_jd, sample_resume, "Python Developer")
        print("Success! Parsed Output:")
        print(json.dumps(result, indent=2))
    except Exception as e:
        print(f"Error during test: {e}")
