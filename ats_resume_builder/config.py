import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Constants
MODEL_NAME = "gemini-2.5-flash"
MAX_TOKENS = 4096

# Directories
OUTPUT_DIR = Path("outputs")
TEMPLATES_DIR = Path("templates")

# API Key Validation
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("Missing GEMINI_API_KEY in environment variables. Please check your .env file and ensure it is set.")
