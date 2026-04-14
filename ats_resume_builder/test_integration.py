import unittest
import os
import shutil
from pathlib import Path
import json

# Set dummy API key before imports to satisfy config.py validation
os.environ["GEMINI_API_KEY"] = "AIzaSyDummyKeyForTestingPurposesOnlyXYZ1234"

from parser import DocumentParser, parse_document
from gemini_engine import GeminiEngine
from builder import ResumeBuilder
import utils
import config

# --- MOCK DATA ---

SAMPLE_JD = """
Senior Python Developer — TechCorp Singapore
We are looking for a Senior Python Developer with 5+ years of experience in 
FastAPI, PostgreSQL, Docker, and CI/CD pipelines. Experience with cloud 
platforms (AWS/GCP) and REST API design is essential. Strong communication 
and agile experience preferred.
"""

SAMPLE_RESUME = """
John Doe | john.doe@email.com | +65 9123 4567 | Singapore
LinkedIn: linkedin.com/in/johndoe

SUMMARY
Experienced software developer with 6 years building backend systems in Python.

EXPERIENCE
Software Engineer — Acme Corp (2019–2024)
- Built REST APIs using Flask and Django
- Managed MySQL and PostgreSQL databases
- Deployed to AWS EC2 instances

EDUCATION
Bachelor of Computer Science — NUS (2019)

SKILLS
Python, SQL, Git, Linux, REST APIs
"""

SAMPLE_CLAUDE_OUTPUT = {
    "ats_score_before": 52,
    "ats_score_after": 84,
    "matched_keywords": ["Python", "PostgreSQL", "REST API", "AWS"],
    "missing_keywords": ["FastAPI", "Docker", "CI/CD", "GCP"],
    "candidate_name": "John Doe",
    "candidate_email": "john.doe@email.com",
    "candidate_phone": "+65 9123 4567",
    "candidate_location": "Singapore",
    "candidate_linkedin": "linkedin.com/in/johndoe",
    "tailored_summary": "Senior Python Developer with 6 years of backend experience...",
    "skills_section": ["Python", "FastAPI", "PostgreSQL", "AWS", "Docker", "REST APIs", "Git"],
    "experience_entries": [
        {
            "title": "Software Engineer",
            "company": "Acme Corp",
            "dates": "2019–2024",
            "bullets": [
                "Engineered scalable REST APIs using Python, reducing response time by 30%",
                "Managed PostgreSQL databases with 99.9% uptime across production environments",
                "Deployed and maintained services on AWS EC2 with automated CI/CD workflows"
            ]
        }
    ],
    "education_entries": [
        {
            "degree": "Bachelor of Computer Science",
            "institution": "NUS",
            "dates": "2019",
            "details": ""
        }
    ],
    "certifications": [],
    "ats_tips": [
        "Add Docker and FastAPI explicitly to your skills section",
        "Quantify more achievements with metrics and percentages",
        "Include CI/CD tools (GitHub Actions, Jenkins) in your experience bullets"
    ]
}

# --- TESTS ---

class TestParser(unittest.TestCase):
    def setUp(self):
        self.parser = DocumentParser()
        self.test_file = "test_sample.txt"
        with open(self.test_file, "w", encoding="utf-8") as f:
            f.write("Hello World\n\n\nNew Line")

    def tearDown(self):
        if os.path.exists(self.test_file):
            os.remove(self.test_file)

    def test_parse_txt(self):
        content = self.parser.parse(self.test_file)
        self.assertIn("Hello World", content)
        self.assertIn("New Line", content)

    def test_parse_unsupported(self):
        unsupported = "data.csv"
        with open(unsupported, "w") as f: f.write("dummy")
        try:
            with self.assertRaises(ValueError):
                self.parser.parse(unsupported)
        finally:
            if os.path.exists(unsupported): os.remove(unsupported)

    def test_clean_text(self):
        raw = "Line 1\n\n\n\nLine 2"
        clean = self.parser.clean_text(raw)
        self.assertNotIn("\n\n\n", clean)
        self.assertIn("\n\n", clean)

    def test_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            self.parser.parse("non_existent_file.txt")

class TestGeminiEngine(unittest.TestCase):
    def setUp(self):
        self.engine = GeminiEngine()

    def test_validate_output_valid(self):
        # Should pass without error
        validated = self.engine._validate_output(SAMPLE_CLAUDE_OUTPUT)
        self.assertEqual(validated["candidate_name"], "John Doe")

    def test_validate_output_missing_key(self):
        bad_data = SAMPLE_CLAUDE_OUTPUT.copy()
        del bad_data["ats_score_before"]
        with self.assertRaises(RuntimeError):
            self.engine._validate_output(bad_data)

    def test_parse_content_strips_fences(self):
        json_str = json.dumps({"test": "data"})
        content = f"```json\n{json_str}\n```"
        parsed = self.engine._parse_content(content)
        self.assertEqual(parsed["test"], "data")

    def test_parse_content_invalid_json(self):
        content = "Not a JSON string"
        with self.assertRaises(RuntimeError):
            self.engine._parse_content(content)

class TestBuilder(unittest.TestCase):
    def setUp(self):
        self.builder = ResumeBuilder()
        self.outputs_dir = config.OUTPUT_DIR

    def tearDown(self):
        # Clean up any generated files in outputs
        for f in self.outputs_dir.glob("Test_John_Doe*"):
            try: f.unlink()
            except: pass

    def test_build_from_scratch(self):
        data = SAMPLE_CLAUDE_OUTPUT.copy()
        data["candidate_name"] = "Test John Doe"
        filepath = self.builder.build_docx(data)
        self.assertTrue(os.path.exists(filepath))
        self.assertTrue(filepath.endswith(".docx"))

    def test_generate_filename_sanitised(self):
        fname = self.builder.generate_filename("John Doe!@#", "Tech Corp$")
        self.assertNotIn("!", fname)
        self.assertNotIn("@", fname)
        self.assertIn("John_Doe", fname)
        self.assertIn("Tech_Corp", fname)

    def test_output_dir_created(self):
        if os.path.exists(self.outputs_dir):
            # We don't want to actually delete if there's real user data, 
            # but for test we assert it exists after a build
            pass
        self.builder.build_docx(SAMPLE_CLAUDE_OUTPUT)
        self.assertTrue(os.path.exists(self.outputs_dir))

class TestUtils(unittest.TestCase):
    def test_sanitise_filename(self):
        self.assertEqual(utils.sanitise_filename("My Resume 2024!"), "My_Resume_2024")

    def test_truncate_text(self):
        long_text = "word " * 100 # 500 chars
        truncated = utils.truncate_text(long_text, 20)
        self.assertLessEqual(len(truncated), 20 + len("\n[...truncated]"))
        self.assertIn("[...truncated]", truncated)

    def test_validate_api_key_valid(self):
        self.assertTrue(utils.validate_api_key("AIzaSy-someusefulkeytextwithlongenoughchars"))

    def test_validate_api_key_invalid(self):
        self.assertFalse(utils.validate_api_key("bad-key"))
        self.assertFalse(utils.validate_api_key(""))

    def test_estimate_token_count(self):
        text = "This is a test sentence."
        self.assertEqual(utils.estimate_token_count(text), len(text) // 4)

if __name__ == "__main__":
    unittest.main()
