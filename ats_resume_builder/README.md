# Local ATS Resume Builder

A desktop application designed to tailor your resume locally against a specific job description. This application uses the Anthropic Claude API to analyze your current resume alongside a target job description and reconstructs an ATS-friendly resume formatted according to an ATS Template. The application comes as a Tkinter GUI to be run on your machine.

## Screenshots

> [!NOTE]
> Add your application screenshots here to showcase the modern dark UI.

---

## Prerequisites

- **Python 3.10+**
- **Anthropic API Key**: Access to Claude-3 models (e.g., `claude-3-sonnet-20240229`).
- **Microsoft Word / LibreOffice**: Required for PDF conversion.
  - Windows/Mac: Microsoft Word must be installed for `docx2pdf`.
  - Linux: LibreOffice is required for command-line PDF conversion.

## Installation & Running

### Windows (Quick Start)
Double-click `run.bat` or run:
```powershell
.\run.bat
```

### Linux / Mac
Run:
```bash
chmod +x run.sh
./run.sh
```

### Manual Setup
1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```
2. **Configure Environment**
   Copy `.env.example` to `.env` and add your `ANTHROPIC_API_KEY`.
3. **Launch**
   ```bash
   python main.py
   ```

## Folder Structure

- `assets/` - UI icons and static resources.
- `outputs/` - Generated resumes are saved here automatically.
- `templates/` - Place your custom `.docx` ATS templates here.
- `main.py` - Entry point for the Tkinter GUI.
- `parser.py` - Document ingestion (PDF, DOCX, TXT).
- `claude_engine.py` - AI tailoring logic and API integration.
- `builder.py` - Document construction logic.
- `utils.py` - Shared utilities and resilience helpers.
- `test_integration.py` - Automated integration test suite.

## Troubleshooting

### API Key Errors
- **"Invalid API Key" banner**: Check your `.env` file for typos. Ensure the key starts with `sk-ant-`.
- **Authentication Error**: Ensure your Anthropic account has sufficient credits/quota.

### PDF Conversion Errors
- **"PDF Failed" warning**: This application uses `docx2pdf` which controls your local Microsoft Word instance (Windows/Mac). Ensure Word is installed and not blocked by permissions.
- **Alternative**: Save as DOCX first, then manually "Save As PDF" within Word if the automated process fails.

### File Format Errors
- **"Unsupported Format"**: Ensure you are uploading `.pdf`, `.docx`, or `.txt`.
- **Truncation**: If your resume or JD is exceptionally long (>20,000 characters), the app will automatically truncate to fit within AI token limits while preserving the most relevant context.

## Known Limitations
- **Visual Formatting**: While the "from scratch" builder creates clean ATS-safe resumes, complex custom styling is best achieved by providing your own `.docx` template in the `templates/` folder.
- **Images/Graphics**: ATS systems generally ignore images. This builder prioritizes text-based compatibility and will not preserve images from your input resume.

---
**Project Complete.** Run `python main.py` to launch.
