import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import traceback
import shutil
import logging
from pathlib import Path
import pyperclip

# Local module imports
from parser import parse_document
from gemini_engine import tailor_resume
from builder import build_resume, ResumeBuilder
import config
from utils import validate_api_key

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("ats_builder.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("main")

class ATSResumeBuilderApp(tk.Tk):
    def __init__(self):
        super().__init__()

        # Window Setup
        self.title("ATS Resume Builder")
        self.geometry("1000x800")
        self.minsize(900, 700)
        self._center_window()

        # State Variables
        self.jd_path = None
        self.jd_text = None # Direct text input (Part B)
        self.resume_path = None
        self.linkedin_path = None
        self.linkedin_text = None
        self.template_path = None
        self.result_data = None
        self.cover_letter_text = None
        self.is_processing = False

        # Color Palette: Stormy Morning
        self.BG = "#F3F7FA"         # Very Light Ash Blue
        self.PANEL = "#FFFFFF"      # Pure White Panels
        self.ACCENT_LIGHT = "#BDDDFC" # Light Sky Blue
        self.ACCENT_MED = "#88BDF2"   # Medium Sky Blue
        self.ACCENT_MINT = "#6A89A7"  # Muted Blue/Grey (Secondary)
        self.ACCENT_SOFT = "#EAF4FF"  # Pale Azure
        
        self.TEXT = "#384959"       # Dark Charcoal/Blue
        self.TEXT_MUTED = "#5E7182"  # Muted Slate
        self.HIGHLIGHT = "#88BDF2"   # Medium Sky Blue for highlights
        self.SUCCESS = "#27AE60"
        self.WARNING = "#E67E22"     # Soft Carrot
        self.DANGER = "#C0392B"      # Deep Pomegranate

        # Apply basic background
        self.configure(bg=self.BG)

        # UI Styling
        self._setup_styles()
        
        # Keyboard Shortcuts (Part B)
        self.bind_all("<Control-g>", lambda e: self._on_generate())
        self.bind_all("<Control-s>", lambda e: self._save_docx())

        # Build UI Sections
        self._build_ui()
        
        # Check API Key on startup (Part B)
        self.after(500, self._check_api_key)

    def _check_api_key(self):
        if not validate_api_key(config.GEMINI_API_KEY):
            logger.warning("Invalid or missing Gemini API key detected on startup.")
            self.api_warning_frame.pack(fill=tk.X, before=self.main_container)
            self.status_var.set("⚠️ Gemini API Key Invalid/Missing")

    def _center_window(self):
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f'{width}x{height}+{x}+{y}')

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        # General frame style
        style.configure("TFrame", background=self.BG)
        style.configure("Panel.TFrame", background=self.PANEL, relief="flat", borderwidth=0)
        
        # Labels
        style.configure("TLabel", background=self.BG, foreground=self.TEXT, font=("Segoe UI", 10))
        style.configure("Header.TLabel", font=("Segoe UI", 18, "bold"), foreground=self.TEXT)
        style.configure("Panel.TLabel", background=self.PANEL, foreground=self.TEXT)
        style.configure("Muted.TLabel", background=self.BG, foreground=self.TEXT_MUTED, font=("Segoe UI", 9))
        style.configure("Filename.TLabel", background=self.PANEL, foreground=self.TEXT_MUTED, font=("Segoe UI Semibold", 9))
        style.configure("Score.TLabel", background=self.BG, foreground=self.HIGHLIGHT, font=("Segoe UI", 11, "bold"))

        # Buttons
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=8)
        
        # Action Button (Primary)
        style.configure("Action.TButton", background=self.ACCENT_MED, foreground="white")
        style.map("Action.TButton", 
                  background=[('active', self.ACCENT_LIGHT), ('disabled', '#dfe6e9')],
                  foreground=[('disabled', '#b2bec3')])

        # Secondary Button
        style.configure("Secondary.TButton", background="#f5f6fa", foreground=self.TEXT)
        style.map("Secondary.TButton", background=[('active', '#dcdde1')])

        # Progressbar
        style.configure("TProgressbar", thickness=12, background=self.HIGHLIGHT, troughcolor=self.ACCENT_SOFT)
        
        # Separator
        style.configure("TSeparator", background=self.ACCENT_SOFT)

    def _build_ui(self):
        # API Warning Banner
        self.api_warning_frame = tk.Frame(self, bg=self.WARNING, pady=8)
        ttk.Label(self.api_warning_frame, text="⚠️ Warning: Invalid Gemini API Key. Please check your .env file.", 
                 background=self.WARNING, foreground=self.TEXT, font=("Segoe UI", 10, "bold")).pack()

        # Main Scrollable Container
        self.canvas_parent = tk.Frame(self, bg=self.BG)
        self.canvas_parent.pack(fill=tk.BOTH, expand=True)

        self.main_canvas = tk.Canvas(self.canvas_parent, bg=self.BG, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.canvas_parent, orient="vertical", command=self.main_canvas.yview)
        
        self.main_container = tk.Frame(self.main_canvas, bg=self.BG, padx=40, pady=30)
        self.canvas_window = self.main_canvas.create_window((0, 0), window=self.main_container, anchor="nw")

        self.main_canvas.configure(yscrollcommand=self.scrollbar.set)
        
        self.main_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.main_container.bind("<Configure>", lambda e: self.main_canvas.configure(scrollregion=self.main_canvas.bbox("all")))
        self.main_canvas.bind("<Configure>", lambda e: self.main_canvas.itemconfig(self.canvas_window, width=e.width))

        # Mouse Wheel Support (Part B)
        self.main_canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self.main_canvas.bind_all("<Button-4>", self._on_mousewheel) # Linux scroll up
        self.main_canvas.bind_all("<Button-5>", self._on_mousewheel) # Linux scroll down

        # 1. Header & Status
        header_frame = tk.Frame(self.main_container, bg=self.BG)
        header_frame.pack(fill=tk.X, pady=(0, 30))
        
        title_lbl = ttk.Label(header_frame, text="ATS Resume Builder", style="Header.TLabel")
        title_lbl.pack(side=tk.LEFT)
        
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(header_frame, textvariable=self.status_var, style="Muted.TLabel").pack(side=tk.RIGHT, pady=(10, 0))

        # 2. Upload Section
        self._build_upload_section()

        # 3. Generate & Exit Buttons
        gen_frame = tk.Frame(self.main_container, bg=self.BG)
        gen_frame.pack(fill=tk.X, pady=40)
        
        opt_frame = tk.Frame(gen_frame, bg=self.BG)
        opt_frame.pack(pady=(0, 10))
        self.gen_cover_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opt_frame, text="Generate Cover Letter (Optional)", variable=self.gen_cover_var).pack()
        
        btn_wrapper = tk.Frame(gen_frame, bg=self.BG)
        btn_wrapper.pack()
        
        self.gen_btn = ttk.Button(btn_wrapper, text="✦ Generate Tailored Resume", command=self._on_generate, style="Action.TButton")
        self.gen_btn.pack(side=tk.LEFT, padx=5, pady=5, ipadx=20)
        
        self.quit_btn = ttk.Button(btn_wrapper, text="Exit", command=self.destroy, style="Secondary.TButton")
        self.quit_btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        self.progress = ttk.Progressbar(gen_frame, mode='indeterminate', length=400)

        # 4. Results Section (Modern Structured Layout)
        self._build_results_section()

        # 5. Save Section
        self._build_save_section()

    def _build_upload_section(self):
        # Use a soft shadowed look with border
        upload_outer = tk.Frame(self.main_container, bg=self.ACCENT_LIGHT, padx=1, pady=1)
        upload_outer.pack(fill=tk.X)
        
        upload_frame = tk.Frame(upload_outer, bg=self.PANEL, padx=30, pady=30)
        upload_frame.pack(fill=tk.X)
        
        # Row 1: Job Description
        row1 = tk.Frame(upload_frame, bg=self.PANEL)
        row1.pack(fill=tk.X, pady=10)
        ttk.Label(row1, text="Job Description", style="Panel.TLabel", font=("Segoe UI Semibold", 10)).pack(side=tk.LEFT)
        self.jd_label_var = tk.StringVar(value="Select file or paste text below")
        ttk.Label(row1, textvariable=self.jd_label_var, style="Filename.TLabel").pack(side=tk.LEFT, padx=(20, 10))
        
        btn_frame1 = tk.Frame(row1, bg=self.PANEL)
        btn_frame1.pack(side=tk.RIGHT)
        ttk.Button(btn_frame1, text="Browse", command=lambda: self._browse('jd'), style="Secondary.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame1, text="Paste Text", command=self._open_jd_paste_dialog, style="Secondary.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame1, text="Clear", command=lambda: self._clear('jd'), style="Secondary.TButton").pack(side=tk.LEFT)

        # Row 2: Current Resume
        row2 = tk.Frame(upload_frame, bg=self.PANEL)
        row2.pack(fill=tk.X, pady=10)
        ttk.Label(row2, text="Current Resume", style="Panel.TLabel", font=("Segoe UI Semibold", 10)).pack(side=tk.LEFT)
        self.resume_label_var = tk.StringVar(value="Upload your current resume")
        ttk.Label(row2, textvariable=self.resume_label_var, style="Filename.TLabel").pack(side=tk.LEFT, padx=(20, 10))
        
        btn_frame2 = tk.Frame(row2, bg=self.PANEL)
        btn_frame2.pack(side=tk.RIGHT)
        ttk.Button(btn_frame2, text="Browse", command=lambda: self._browse('resume'), style="Secondary.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame2, text="Clear", command=lambda: self._clear('resume'), style="Secondary.TButton").pack(side=tk.LEFT)

        # Row 3: LinkedIn Profile
        row3_link = tk.Frame(upload_frame, bg=self.PANEL)
        row3_link.pack(fill=tk.X, pady=10)
        ttk.Label(row3_link, text="LinkedIn Profile (Optional)", style="Panel.TLabel", font=("Segoe UI Semibold", 10)).pack(side=tk.LEFT)
        self.linkedin_label_var = tk.StringVar(value="Upload PDF or paste profile text")
        ttk.Label(row3_link, textvariable=self.linkedin_label_var, style="Filename.TLabel").pack(side=tk.LEFT, padx=(20, 10))
        
        btn_frame3_link = tk.Frame(row3_link, bg=self.PANEL)
        btn_frame3_link.pack(side=tk.RIGHT)
        ttk.Button(btn_frame3_link, text="Browse", command=lambda: self._browse('linkedin'), style="Secondary.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame3_link, text="Paste Text", command=self._open_linkedin_paste_dialog, style="Secondary.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame3_link, text="Clear", command=lambda: self._clear('linkedin'), style="Secondary.TButton").pack(side=tk.LEFT)

        # Row 4: ATS Template
        row3 = tk.Frame(upload_frame, bg=self.PANEL)
        row3.pack(fill=tk.X, pady=10)
        ttk.Label(row3, text="ATS Template", style="Panel.TLabel", font=("Segoe UI Semibold", 10)).pack(side=tk.LEFT)
        self.template_label_var = tk.StringVar(value="Standard 'Resume Worded' (Built-in)")
        ttk.Label(row3, textvariable=self.template_label_var, style="Filename.TLabel").pack(side=tk.LEFT, padx=(20, 10))
        
        btn_frame3 = tk.Frame(row3, bg=self.PANEL)
        btn_frame3.pack(side=tk.RIGHT)
        ttk.Button(btn_frame3, text="Change", command=lambda: self._browse('template'), style="Secondary.TButton").pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame3, text="Default", command=lambda: self._clear('template'), style="Secondary.TButton").pack(side=tk.LEFT)

        # Row 4: Target Job Title
        row4 = tk.Frame(upload_frame, bg=self.PANEL)
        row4.pack(fill=tk.X, pady=10)
        ttk.Label(row4, text="Target Job Title (Optional)", style="Panel.TLabel", font=("Segoe UI Semibold", 10)).pack(side=tk.LEFT)
        self.job_title_var = tk.StringVar(value="")
        title_entry = ttk.Entry(row4, textvariable=self.job_title_var, font=("Segoe UI", 10))
        title_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(20, 10))

    def _build_results_section(self):
        self.results_frame = tk.Frame(self.main_container, bg=self.BG)
        self.results_frame.pack(fill=tk.BOTH, expand=True)

        # 1. Scores Summary Grid
        summary_outer = tk.Frame(self.results_frame, bg=self.ACCENT_SOFT, padx=1, pady=1)
        summary_outer.pack(fill=tk.X, pady=10)
        
        summary_frame = tk.Frame(summary_outer, bg=self.PANEL, padx=20, pady=20)
        summary_frame.pack(fill=tk.X)
        
        # Grid for scores
        summary_frame.columnconfigure(0, weight=1)
        summary_frame.columnconfigure(1, weight=1)

        # Score Before
        s1_frame = tk.Frame(summary_frame, bg=self.PANEL)
        s1_frame.grid(row=0, column=0, sticky="nsew", padx=10)
        ttk.Label(s1_frame, text="Current Compatibility", style="Panel.TLabel", font=("Segoe UI", 9)).pack(anchor="w")
        self.score_before_lbl = ttk.Label(s1_frame, text="0%", font=("Segoe UI", 24, "bold"), foreground=self.TEXT_MUTED)
        self.score_before_lbl.pack(anchor="w")
        self.score_before_bar = ttk.Progressbar(s1_frame, length=200, maximum=100)
        self.score_before_bar.pack(anchor="w", fill=tk.X, pady=5)

        # Score After
        s2_frame = tk.Frame(summary_frame, bg=self.PANEL)
        s2_frame.grid(row=0, column=1, sticky="nsew", padx=10)
        ttk.Label(s2_frame, text="Optimized Score", style="Panel.TLabel", font=("Segoe UI", 9)).pack(anchor="w")
        
        sa_header = tk.Frame(s2_frame, bg=self.PANEL)
        sa_header.pack(fill=tk.X)
        self.score_after_lbl = ttk.Label(sa_header, text="0%", font=("Segoe UI", 24, "bold"), foreground=self.HIGHLIGHT)
        self.score_after_lbl.pack(side=tk.LEFT)
        self.delta_lbl = ttk.Label(sa_header, text="", foreground=self.HIGHLIGHT, font=("Segoe UI", 11, "bold"))
        self.delta_lbl.pack(side=tk.LEFT, padx=15, pady=(8, 0))

        self.score_after_bar = ttk.Progressbar(s2_frame, length=200, maximum=100)
        self.score_after_bar.pack(anchor="w", fill=tk.X, pady=5)

        # 2. Keyword Insights
        kw_header = tk.Frame(self.results_frame, bg=self.BG)
        kw_header.pack(fill=tk.X, pady=(30, 10))
        ttk.Label(kw_header, text="Keyword Comparison", font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT)
        
        kw_outer = tk.Frame(self.results_frame, bg=self.ACCENT_SOFT, padx=1, pady=1)
        kw_outer.pack(fill=tk.X)
        
        self.kw_canvas = tk.Canvas(kw_outer, bg=self.PANEL, highlightthickness=0, height=120)
        self.kw_container = tk.Frame(self.kw_canvas, bg=self.PANEL, padx=10, pady=10)
        
        self.kw_canvas.create_window((0, 0), window=self.kw_container, anchor="nw")
        self.kw_canvas.pack(fill=tk.BOTH, expand=True)

        # 3. Optimization Tips
        tips_header = tk.Frame(self.results_frame, bg=self.BG)
        tips_header.pack(fill=tk.X, pady=(30, 10))
        ttk.Label(tips_header, text="Strategic Recommendations", font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT)
        
        tips_outer = tk.Frame(self.results_frame, bg=self.ACCENT_SOFT, padx=1, pady=1)
        tips_outer.pack(fill=tk.X)
        
        self.tips_text = tk.Text(tips_outer, bg=self.PANEL, fg=self.TEXT, 
                                font=("Segoe UI", 10), height=6, relief=tk.FLAT, 
                                padx=20, pady=20, state=tk.DISABLED)
        self.tips_text.pack(fill=tk.X)

    def _build_save_section(self):
        save_frame = tk.Frame(self.main_container, bg=self.BG)
        save_frame.pack(fill=tk.X, pady=(40, 0))
        
        self.save_docx_btn = ttk.Button(save_frame, text="💾 Save as DOCX (Ctrl+S)", command=self._save_docx, state=tk.DISABLED, style="Action.TButton")
        self.save_docx_btn.pack(side=tk.LEFT, padx=5)
        
        self.save_pdf_btn = ttk.Button(save_frame, text="📄 Save as PDF", command=self._save_pdf, state=tk.DISABLED, style="Action.TButton")
        self.save_pdf_btn.pack(side=tk.LEFT, padx=5)

        self.preview_btn = ttk.Button(save_frame, text="👁️ Preview Resume", command=self._preview_text, state=tk.DISABLED)
        self.preview_btn.pack(side=tk.LEFT, padx=5)

        self.preview_cover_btn = ttk.Button(save_frame, text="👁️ Preview Cover Letter", command=self._preview_cover_letter, state=tk.DISABLED)
        self.preview_cover_btn.pack(side=tk.LEFT, padx=5)

        self.copy_tips_btn = ttk.Button(save_frame, text="📋 Copy Tips", command=self._copy_tips, state=tk.DISABLED)
        self.copy_tips_btn.pack(side=tk.LEFT, padx=5)

    # --- Interaction Handlers ---

    def _browse(self, type_):
        types = {
            'jd': [("Documents", ".txt .pdf .docx"), ("All Files", "*.*")],
            'resume': [("Documents", ".pdf .docx .txt"), ("All Files", "*.*")],
            'template': [("Word Template", ".docx")],
            'linkedin': [("Documents", ".pdf .txt"), ("All Files", "*.*")]
        }
        path = filedialog.askopenfilename(filetypes=types[type_])
        if path:
            name = Path(path).name
            disp_name = (name[:37] + '...') if len(name) > 40 else name
            if type_ == 'jd':
                self.jd_path = path
                self.jd_text = None # Clear pasted text if file is chosen
                self.jd_label_var.set(disp_name)
            elif type_ == 'resume':
                self.resume_path = path
                self.resume_label_var.set(disp_name)
            elif type_ == 'template':
                self.template_path = path
                self.template_label_var.set(disp_name)
            elif type_ == 'linkedin':
                self.linkedin_path = path
                self.linkedin_text = None
                self.linkedin_label_var.set(disp_name)
            self._status(f"Loaded {type_}: {name}")

    def _clear(self, type_):
        if type_ == 'jd':
            self.jd_path = None
            self.jd_text = None
            self.jd_label_var.set("Select file or paste text below")
        elif type_ == 'resume':
            self.resume_path = None
            self.resume_label_var.set("No file selected")
        elif type_ == 'template':
            self.template_path = None
            self.template_label_var.set("Using standard format")
        elif type_ == 'linkedin':
            self.linkedin_path = None
            self.linkedin_text = None
            self.linkedin_label_var.set("Upload PDF or paste profile text")
        self._status(f"Cleared {type_}")

    def _on_generate(self):
        if not (self.jd_path or self.jd_text) or not self.resume_path:
            messagebox.showwarning("Incomplete", "Please upload both a Job Description (file or text) and your Current Resume.")
            return
            
        self.is_processing = True
        self.gen_btn.config(state=tk.DISABLED)
        self.progress.pack(pady=5)
        self.progress.start()
        self._status("Processing with Gemini AI...")
        
        # Reset previous results UI
        self.score_before_bar['value'] = 0
        self.score_after_bar['value'] = 0
        self.delta_lbl.config(text="")
        
        thread = threading.Thread(target=self._run_pipeline, daemon=True)
        thread.start()

    def _run_pipeline(self):
        try:
            # 1. Parse documents
            if self.jd_text:
                jd_text = self.jd_text
            else:
                jd_text = parse_document(self.jd_path)
                
            resume_text = parse_document(self.resume_path)
            
            linkedin_text = ""
            if self.linkedin_text:
                linkedin_text = self.linkedin_text
            elif self.linkedin_path:
                linkedin_text = parse_document(self.linkedin_path)
            
            template_hints = ""
            if self.template_path:
                template_hints = f"Format matched to template: {Path(self.template_path).name}"
            
            # 2. Call AI
            target_title = ""
            if hasattr(self, "job_title_var"):
                target_title = self.job_title_var.get().strip()
                
            self.result_data = tailor_resume(jd_text, resume_text, linkedin_text, target_title, template_hints)
            
            if self.gen_cover_var.get():
                from gemini_engine import generate_cover_letter
                self._status("Generating Cover Letter...")
                self.cover_letter_text = generate_cover_letter(jd_text, resume_text, linkedin_text, target_title)
            else:
                self.cover_letter_text = None
            
            # 3. Update main thread
            self.after(0, self._display_results)
            
        except Exception as e:
            traceback.print_exc()
            self.after(0, lambda err=e: self._handle_error(err))

    def _display_results(self):
        data = self.result_data
        
        # Stop progress
        self.is_processing = False
        self.progress.stop()
        self.progress.pack_forget()
        self.gen_btn.config(state=tk.NORMAL)
        self.save_docx_btn.config(state=tk.NORMAL)
        self.save_pdf_btn.config(state=tk.NORMAL)
        self.preview_btn.config(state=tk.NORMAL)
        self.copy_tips_btn.config(state=tk.NORMAL)
        if getattr(self, "cover_letter_text", None):
            self.preview_cover_btn.config(state=tk.NORMAL)
        else:
            self.preview_cover_btn.config(state=tk.DISABLED)
        self._status("Analysis Complete")

        # Scores
        sb = data.get("ats_score_before", 0)
        sa = data.get("ats_score_after", 0)
        self.score_before_bar['value'] = sb
        self.score_before_lbl.config(text=f"{sb}%")
        self.score_after_bar['value'] = sa
        self.score_after_lbl.config(text=f"{sa}%")
        
        delta = sa - sb
        if delta > 0:
            self.delta_lbl.config(text=f"▲ +{delta} points", foreground=self.SUCCESS)
        elif delta < 0:
            self.delta_lbl.config(text=f"▼ {delta} points", foreground=self.DANGER)
        else:
            self.delta_lbl.config(text="")

        sa_color = "#2ecc71" if sa > 80 else "#f39c12" if sa > 50 else "#e74c3c"
        self.score_after_lbl.config(foreground=sa_color)

        # Keywords
        for widget in self.kw_container.winfo_children():
            widget.destroy()

        kw_frame = tk.Frame(self.kw_container, bg=self.PANEL)
        kw_frame.pack(fill=tk.BOTH, expand=True)

        matched = data.get("matched_keywords", [])
        missing = data.get("missing_keywords", [])

        # Display tags
        curr_row = tk.Frame(kw_frame, bg=self.PANEL)
        curr_row.pack(fill=tk.X, pady=2)
        
        def add_tags(tags, bg_color):
            nonlocal curr_row
            row_width = 0
            for tag in tags:
                lbl = tk.Label(curr_row, text=tag, bg=bg_color, fg="white", 
                               padx=10, pady=4, font=("Segoe UI", 9, "bold"))
                lbl.pack(side=tk.LEFT, padx=4, pady=4)
                self.update_idletasks()
                row_width += lbl.winfo_width() + 8
                if row_width > 850:
                    curr_row = tk.Frame(kw_frame, bg=self.PANEL)
                    curr_row.pack(fill=tk.X, pady=2)
                    row_width = 0

        add_tags(matched, "#00B894") # Sea Green
        add_tags(missing, "#85D1DB") # Medium Teal

        self.kw_canvas.configure(scrollregion=self.kw_canvas.bbox("all"))

        # Tips
        self.tips_text.config(state=tk.NORMAL)
        self.tips_text.delete("1.0", tk.END)
        for tip in data.get("ats_tips", []):
            self.tips_text.insert(tk.END, f"• {tip}\n")
        self.tips_text.config(state=tk.DISABLED)

    def _save_docx(self):
        target = filedialog.asksaveasfilename(
            defaultextension=".docx",
            filetypes=[("Word Document", "*.docx")],
            initialfile=f"{self.result_data.get('candidate_name', 'Tailored_Resume')}.docx"
        )
        if target:
            try:
                self._status("Building document...")
                res = build_resume(self.result_data, template_path=self.template_path, to_pdf=False)
                shutil.copy(res["docx_path"], target)
                messagebox.showinfo("Success", f"Resume saved successfully to:\n{target}")
                self._status("Saved DOCX")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save document: {e}")

    def _save_pdf(self):
        target = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF Document", "*.pdf")],
            initialfile=f"{self.result_data.get('candidate_name', 'Tailored_Resume')}.pdf"
        )
        if target:
            try:
                self._status("Building document and converting to PDF...")
                res = build_resume(self.result_data, template_path=self.template_path, to_pdf=True)
                if res.get("pdf_path"):
                    shutil.copy(res["pdf_path"], target)
                    messagebox.showinfo("Success", f"Resume saved as PDF to:\n{target}")
                    self._status("Saved PDF")
                else:
                    messagebox.showwarning("PDF Failed", "DOCX was generated, but PDF conversion failed (ensure MS Word is installed).")
            except Exception as e:
                logger.error(f"Save PDF failed: {e}")
                messagebox.showerror("Error", f"Failed to save PDF: {e}")

    def _switch_to_paste_screen(self, title, instruction, initial_text, apply_callback):
        # Hide main canvas parent
        self.canvas_parent.pack_forget()
        
        # Create a new frame taking the whole screen
        paste_screen = tk.Frame(self, bg=self.BG)
        paste_screen.pack(fill=tk.BOTH, expand=True)
        
        # Build UI
        top_bar = tk.Frame(paste_screen, bg=self.BG)
        top_bar.pack(fill=tk.X, padx=40, pady=(30, 10))
        
        ttk.Label(top_bar, text=title, font=("Segoe UI", 18, "bold"), background=self.BG).pack(side=tk.LEFT)
        
        content_frame = tk.Frame(paste_screen, bg=self.BG, padx=40, pady=10)
        content_frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(content_frame, text=instruction, font=("Segoe UI Semibold", 11), background=self.BG).pack(anchor="w", pady=(0, 10))
        
        txt_outer = tk.Frame(content_frame, bg=self.ACCENT_SOFT, padx=1, pady=1)
        txt_outer.pack(fill=tk.BOTH, expand=True)
        
        paste_txt = tk.Text(txt_outer, bg="white", fg=self.TEXT, font=("Segoe UI", 10), relief=tk.FLAT, padx=15, pady=15, undo=True)
        paste_txt.pack(fill=tk.BOTH, expand=True)
        if initial_text:
            paste_txt.insert("1.0", initial_text)
            
        btn_frame = tk.Frame(paste_screen, bg=self.BG, pady=20, padx=40)
        btn_frame.pack(fill=tk.X)
        
        def on_apply():
            content = paste_txt.get("1.0", tk.END).strip()
            if apply_callback(content):
                paste_screen.destroy()
                self.canvas_parent.pack(fill=tk.BOTH, expand=True)
            
        def on_cancel():
            paste_screen.destroy()
            self.canvas_parent.pack(fill=tk.BOTH, expand=True)
            
        ttk.Button(btn_frame, text="Apply Text", command=on_apply, style="Action.TButton").pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="Cancel", command=on_cancel, style="Secondary.TButton").pack(side=tk.RIGHT, padx=5)

    def _open_jd_paste_dialog(self):
        def apply_jd(content):
            if content:
                self.jd_text = content
                self.jd_path = None
                self.jd_label_var.set(f"Text Input ({len(content)} chars)")
                self._status("Job Description via Paste")
                return True
            else:
                messagebox.showwarning("Empty", "No text detected. Please paste the JD.", parent=self)
                return False

        self._switch_to_paste_screen(
            "Paste Job Description", 
            "Copy and paste the full Job Description below:", 
            self.jd_text, 
            apply_jd
        )

    def _open_linkedin_paste_dialog(self):
        def apply_linkedin(content):
            if content:
                self.linkedin_text = content
                self.linkedin_path = None
                self.linkedin_label_var.set(f"Text Input ({len(content)} chars)")
                self._status("LinkedIn Profile via Paste")
                return True
            else:
                messagebox.showwarning("Empty", "No text detected. Please paste the profile.", parent=self)
                return False
                
        self._switch_to_paste_screen(
            "Paste LinkedIn Profile", 
            "Copy and paste your full LinkedIn Profile text below:", 
            self.linkedin_text, 
            apply_linkedin
        )

    def _preview_text(self):
        if not self.result_data: return
        
        builder = ResumeBuilder()
        text = builder.preview_text(self.result_data)
        
        preview_win = tk.Toplevel(self)
        preview_win.title("Interactive Resume Preview")
        preview_win.geometry("800x700")
        preview_win.configure(bg=self.BG)
        
        toolbar = tk.Frame(preview_win, bg=self.ACCENT_SOFT, pady=10, padx=10)
        toolbar.pack(fill=tk.X)
        
        ttk.Label(toolbar, text="Highlight any text and Right-Click to Edit with AI", font=("Segoe UI", 10, "italic"), background=self.ACCENT_SOFT).pack(side=tk.LEFT)
        
        def save_from_editor():
            from gemini_engine import GeminiEngine
            edited_text = txt.get("1.0", tk.END).strip()
            self._status("Reparsing edited text...")
            try:
                engine = GeminiEngine()
                new_data = engine.reparse_edited_text(edited_text)
                self.result_data = new_data
                self._status("Parsed successfully. Saving DOCX...")
                self._save_docx()
            except Exception as e:
                messagebox.showerror("Parse Error", f"Failed to parse and save the edited text:\n{e}")
                self._status("Error saving from editor")
        
        ttk.Button(toolbar, text="💾 Save to DOCX", command=save_from_editor, style="Action.TButton").pack(side=tk.RIGHT)
        
        txt_frame = tk.Frame(preview_win, bg=self.PANEL, padx=2, pady=2)
        txt_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        txt = tk.Text(txt_frame, bg="white", fg=self.TEXT, font=("Segoe UI", 11), padx=15, pady=15, undo=True)
        txt.insert(tk.END, text)
        txt.config(state=tk.NORMAL)
        txt.pack(fill=tk.BOTH, expand=True)
        
        # Context menu
        menu = tk.Menu(txt, tearoff=0)
        
        def ai_edit_highlight():
            try:
                sel_start = txt.index("sel.first")
                sel_end = txt.index("sel.last")
                highlighted_text = txt.get(sel_start, sel_end)
            except tk.TclError:
                messagebox.showinfo("No Selection", "Please highlight the text you want to edit first.")
                return
            
            prompt_win = tk.Toplevel(preview_win)
            prompt_win.title("AI Edit Directive")
            prompt_win.geometry("500x250")
            prompt_win.configure(bg=self.BG)
            prompt_win.transient(preview_win)
            prompt_win.grab_set()
            
            ttk.Label(prompt_win, text="How should I rewrite this?", font=("Segoe UI Semibold", 10), background=self.BG).pack(pady=10)
            
            prompt_entry = tk.Text(prompt_win, height=4, font=("Segoe UI", 10))
            prompt_entry.pack(fill=tk.X, padx=20, pady=5)
            
            def apply_rewrite():
                user_prompt = prompt_entry.get("1.0", tk.END).strip()
                if not user_prompt: return
                
                full_text = txt.get("1.0", tk.END)
                prompt_win.destroy()
                
                self._status("AI rewriting text...")
                preview_win.update()
                
                from gemini_engine import GeminiEngine
                try:
                    engine = GeminiEngine()
                    rewritten = engine.rewrite_section(full_text, highlighted_text, user_prompt)
                    txt.delete(sel_start, sel_end)
                    txt.insert(sel_start, rewritten)
                    self._status("Rewrite complete")
                except Exception as e:
                    messagebox.showerror("Error", f"AI rewrite failed:\n{e}")
                    self._status("Rewrite failed")
            
            ttk.Button(prompt_win, text="Rewrite ✨", command=apply_rewrite, style="Action.TButton").pack(pady=10)
        
        menu.add_command(label="AI Edit Highlighted Text... 🤖", command=ai_edit_highlight)
        
        def show_context_menu(event):
            menu.tk_popup(event.x_root, event.y_root)
            
        txt.bind("<Button-3>", show_context_menu)

    def _preview_cover_letter(self):
        if not getattr(self, "cover_letter_text", None): return
        
        preview_win = tk.Toplevel(self)
        preview_win.title("Cover Letter Editor")
        preview_win.geometry("800x700")
        preview_win.configure(bg=self.BG)
        
        toolbar = tk.Frame(preview_win, bg=self.ACCENT_SOFT, pady=10, padx=10)
        toolbar.pack(fill=tk.X)
        
        def save_cover_letter():
            from builder import build_cover_letter
            edited_text = txt.get("1.0", tk.END).strip()
            self._status("Saving Cover Letter...")
            
            target = filedialog.asksaveasfilename(
                defaultextension=".docx",
                filetypes=[("Word Document", "*.docx")],
                initialfile="Cover_Letter.docx"
            )
            if target:
                try:
                    temp_path = build_cover_letter(edited_text)
                    shutil.copy(temp_path, target)
                    messagebox.showinfo("Success", f"Cover Letter saved successfully to:\n{target}")
                    self._status("Saved Cover Letter DOCX")
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to save Cover Letter: {e}")
                    self._status("Error saving cover letter")
        
        ttk.Button(toolbar, text="💾 Save to DOCX", command=save_cover_letter, style="Action.TButton").pack(side=tk.RIGHT)
        
        txt_frame = tk.Frame(preview_win, bg=self.PANEL, padx=2, pady=2)
        txt_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        txt = tk.Text(txt_frame, bg="white", fg=self.TEXT, font=("Segoe UI", 11), padx=15, pady=15, undo=True)
        txt.insert(tk.END, self.cover_letter_text)
        txt.pack(fill=tk.BOTH, expand=True)

    def _copy_tips(self):
        if not self.result_data: return
        tips = "\n".join([f"• {t}" for t in self.result_data.get("ats_tips", [])])
        pyperclip.copy(tips)
        self._status("Tips copied to clipboard")
        messagebox.showinfo("Clipboard", "ATS Tips copied to clipboard!")

    def _on_mousewheel(self, event):
        """Allows scrolling using the mouse wheel."""
        if event.num == 4: # Linux
            self.main_canvas.yview_scroll(-1, "units")
        elif event.num == 5: # Linux
            self.main_canvas.yview_scroll(1, "units")
        else: # Windows/macOS
            self.main_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _handle_error(self, err):
        self.is_processing = False
        self.progress.stop()
        self.progress.pack_forget()
        self.gen_btn.config(state=tk.NORMAL)
        self._status("Error occurred")
        
        err_msg = str(err)
        if len(err_msg) > 300:
            err_msg = err_msg[:300] + "..."
            
        messagebox.showerror("Processing Error", f"An error occurred during resume generation:\n\n{err_msg}")

    def _status(self, msg):
        self.status_var.set(msg)

if __name__ == "__main__":
    app = ATSResumeBuilderApp()
    app.mainloop()
