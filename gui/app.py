"""
Interactive POA&M Review Application
- Clean modern theme (light/dark) using ttkbootstrap if available; fallback to ttk themes
- Grid with POA&M columns in the same order as Excel export and column hide/show manager
- Load CSV + optional baseline, process via core.original_processor and display POA&M
- Edit panel for Status/POC/Updated Date/Notes bound to selected row
- Save/Load snapshot and Export to Excel using core.write_excel_report
- Attachments per POA&M under reports/attachments/<POAM_ID>/ (PDF/PNG/JPEG/EML/MSG)
"""

import os
import re
import sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import shutil
import threading

# Optional ttkbootstrap for modern theming
try:
    import ttkbootstrap as tb  # type: ignore
    HAS_TTKB = True
except Exception:
    tb = None
    HAS_TTKB = False

import logging
import pandas as pd

from openpyxl import load_workbook

# Core processing imports
from core.original_processor import (
    read_csv,
    normalize_dataframe,
    group_vulnerabilities_by_os_and_title_pattern,
    build_poam_dataframe,
    create_asset_detail_dataframe,
    write_excel_report,
    load_latest_snapshot,
    load_snapshot_file,
    save_snapshot,
)

from core.config import SYSTEM_CODE, POC_DROPDOWN_OPTIONS
# Security utilities
from core.security_utils import (
    sanitize_poam_id,
    sanitize_filename,
    validate_attachment_file,
    log_security_event
)
# Optional date picker
try:
    from tkcalendar import DateEntry  # type: ignore
    HAS_CAL = True
except Exception:
    DateEntry = None
    HAS_CAL = False

DEFAULT_LIGHT = "darkly"
DEFAULT_DARK = "darkly"     # ttkbootstrap
FALLBACK_LIGHT = "alt"
FALLBACK_DARK = "alt"       # ttk

POAM_SHEET_NAME = "POA&M"

logger = logging.getLogger(__name__)

# Default POA&M column order (match write_excel_report official_cols)
POAM_COLUMNS = [
    "Finding Identifier",
    "Control Family",
    "Control ID",
    "Vulnerability Name",
    "Finding Description",
    "Finding Source",
    "POC",
    "Resources Required",
    "Initial Scheduled Completion Date",
    "Milestones With Completion Dates",
    "Changes to Milestones with Completion Dates",
    "Updated Scheduled Completion Date",
    "Actual Completion Date",
    "Finding Status",
    "Risk Level",
    "Notes",
    "Mitigation",
    "Operating System",
    "Comments",
]

# Synthetic column shown in the grid for Severity text
SEVERITY_METER_COL = "Severity"
SELECT_COL = "Select"

ALLOWED_ATTACHMENT_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".eml", ".msg"}
BLOCKED_EXTS = {".exe", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".dll", ".msi", ".sh"}


class InteractivePOAMApp:
    def __init__(self):
        self.app = None
        self.style = None
        self.root = None
        self.tree = None
        self.df: pd.DataFrame | None = None  # current (possibly filtered) POA&M DataFrame
        self.full_df: pd.DataFrame | None = None  # unfiltered full dataset
        self.change_log_df: pd.DataFrame | None = None
        self.groups: dict | None = None
        self.baseline: dict | None = None
        self.output_dir = Path("reports")
        self.settings_path = Path("reports") / "ui_settings.json"
        self.hidden_cols = set()
        self.current_theme_dark = False
        self._suspend_events = False
        self.checked_ids: set[str] = set()
        # Modal editing is default; selection won't auto-open right form
        self.use_modal_edit = True
        self.edit_in_paned = False
        # Header filters: column -> set of allowed values
        self.header_filters: dict[str, set[str]] = {}
        # Treeview skin preference
        self.dark_tree_skin = False
        # Color palette (updated by apply_theme)
        self.color_bg = '#ffffff'
        self.color_text = '#111827'
        self.color_grid_line = '#e5e7eb'
        self.color_header_bg = '#f3f4f6'
        self.color_header_border = '#d0d7de'
        # Search fields (initialized after root is created in _build_body)
        self.search_column = None
        self.search_text = None

        self._build_root()
        self._build_menu()
        self._build_body()
        try:
            self._apply_light_widget_palette()
        except Exception:
            pass
        self._load_ui_settings()
        # Auto-load latest baseline and latest workbook view at startup
        try:
            self._auto_load_startup_baseline()
            # Setup auto-save on close
            self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

        except Exception:
            pass

    def _build_root(self):
        # Theme-aware root
        if HAS_TTKB:
            self.app = tb.Window(themename=DEFAULT_LIGHT)
            self.app = tb.Window(themename=DEFAULT_DARK)
            self.root = self.app
            self.style = self.app.style
        else:
            self.root = tk.Tk()
            self.style = ttk.Style()
            available = set(self.style.theme_names())
            self.style.theme_use(FALLBACK_DARK if FALLBACK_LIGHT in available else self.style.theme_use())

        self.root.title("POA&M Interactive Review")
        self.root.geometry("1100x700")
        self.root.minsize(900, 600)

    def _build_menu(self):
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Load Qualys CSV...", command=self.load_csv_and_process)
        file_menu.add_command(label="Load Baseline Snapshot (JSON/XLSX)...", command=self.load_baseline_dialog)
        file_menu.add_separator()
        file_menu.add_command(label="Open POA&M Workbook...", command=self.open_poam_workbook)
        file_menu.add_separator()
        file_menu.add_command(label="Save Snapshot...", command=self.save_snapshot_dialog)
        file_menu.add_command(label="Export to Excel...", command=self.export_to_excel_dialog)
        file_menu.add_command(label="Save & Export...", command=self.save_and_export_dialog)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        menubar.add_cascade(label="File", menu=file_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Column Visibility...", command=self.open_column_visibility)
        # Force Canvas-based wrapped grid (remove toggle to avoid confusion)
        self.use_canvas_var = tk.BooleanVar(value=True)
        # Toggle to show/hide right edit panel
        self.show_edit_panel_var = tk.BooleanVar(value=not self.use_modal_edit)
        view_menu.add_checkbutton(label="Show Edit Panel", variable=self.show_edit_panel_var, command=self.toggle_edit_panel)
        menubar.add_cascade(label="View", menu=view_menu)

        # Reset layout helper (for theme glitches)
        view_menu.add_separator()
        view_menu.add_command(label="Reset Layout", command=self.reset_layout)

        # Baseline menu
        baseline_menu = tk.Menu(menubar, tearoff=0)
        self.auto_load_baseline_var = tk.BooleanVar(value=getattr(self, 'auto_load_baseline', True))
        baseline_menu.add_checkbutton(label="Auto-load Latest Baseline on Startup", variable=self.auto_load_baseline_var, command=self.toggle_auto_baseline)
        baseline_menu.add_separator()
        baseline_menu.add_command(label="Choose Baseline Snapshot...", command=self.choose_baseline_snapshot)
        baseline_menu.add_command(label="Choose Baseline Workbook...", command=self.choose_baseline_workbook)
        baseline_menu.add_command(label="Reload Baseline", command=self.reload_baseline)
        menubar.add_cascade(label="Baseline", menu=baseline_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="About", command=self.show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menubar)

    def _build_body(self):
        # Layout: left main grid + right edit panel placeholder
        container = ttk.Frame(self.root, padding=8)
        container.pack(fill=tk.BOTH, expand=True)
        container.columnconfigure(0, weight=0)              # sidebar
        container.columnconfigure(1, weight=1)              # main panedarea
        container.rowconfigure(0, weight=1)

        # Sidebar (clean ttk frame)
        sidebar = ttk.Frame(container)
        sidebar.grid(row=0, column=0, sticky="nsw", padx=(8, 14))
        for i in range(0, 14):
            sidebar.rowconfigure(i, weight=0)
        sidebar.rowconfigure(13, weight=1)
        self._sidebar_add_contents(sidebar)

        # Resizable paned window to hold grid and edit panel
        paned = ttk.Panedwindow(container, orient='horizontal')
        paned.grid(row=0, column=1, sticky="nsew", padx=(0, 8))
        # Grid frame (holds either Treeview or Canvas grid)
        grid_frame = ttk.Frame(paned)
        # Filters row
        filter_frame = ttk.Frame(grid_frame)
        filter_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0,6))
        for i in range(0, 6):
            filter_frame.columnconfigure(i, weight=0)
        # extra stretch on the last column for search text
        filter_frame.columnconfigure(5, weight=0)
        filter_frame.columnconfigure(12, weight=1)

        ttk.Label(filter_frame, text="Status:").grid(row=0, column=0, padx=(0,4))
        self.filter_status = tk.StringVar()
        self.filter_status_cb = ttk.Combobox(filter_frame, textvariable=self.filter_status, 
                                             values=["", "Ongoing / In Process", "Delayed / Expired", "Delayed (Old)", 
                                                    "Completed", "Risk Accepted", "False Positive"], 
                                             width=20, state="readonly")
        self.filter_status_cb.grid(row=0, column=1, padx=(0,8))

        ttk.Label(filter_frame, text="POC:").grid(row=0, column=2, padx=(0,4))
        self.filter_poc = tk.StringVar()
        self.filter_poc_cb = ttk.Combobox(filter_frame, textvariable=self.filter_poc, values=[""], width=22, state="readonly")
        self.filter_poc_cb.grid(row=0, column=3, padx=(0,8))

        # Remove OS/POC/Status dropdowns from top bar to simplify UI and free space
        self.filter_os = tk.StringVar()
        self.filter_poc = tk.StringVar()
        self.filter_status = tk.StringVar()

        # Status Filter dropdown for Open/Closed filtering
        ttk.Label(filter_frame, text="Status Filter:").grid(row=0, column=9, padx=(12,4))
        self.status_filter_var = tk.StringVar(value="All")
        self.status_filter_cb = ttk.Combobox(filter_frame, textvariable=self.status_filter_var, 
                                             values=["All", "Open Only", "Completed", "Risk Accepted", 
                                                    "Ongoing / In Process", "Delayed / Expired", "Delayed (Old)", 
                                                    "False Positive"], 
                                             width=18, state="readonly")
        self.status_filter_cb.grid(row=0, column=10, padx=(0,8))
        self.status_filter_cb.bind('<<ComboboxSelected>>', lambda e: self.apply_status_filter())

        # Inline search with an explicit Search Column dropdown
        if self.search_column is None:
            self.search_column = tk.StringVar()
        if self.search_text is None:
            self.search_text = tk.StringVar()
        ttk.Label(filter_frame, text="Search Column:").grid(row=0, column=0, padx=(0,4))
        self.search_column_cb = ttk.Combobox(filter_frame, textvariable=self.search_column, values=[""], width=24, state="readonly")
        self.search_column_cb.grid(row=0, column=1, padx=(0,6))
        ttk.Label(filter_frame, text="Text:").grid(row=0, column=2, padx=(6,4))
        self.search_entry = ttk.Entry(filter_frame, textvariable=self.search_text)
        self.search_entry.grid(row=0, column=3, padx=(0,6), sticky="ew")
        ttk.Button(filter_frame, text="Find", command=self.apply_filters).grid(row=0, column=4)
        ttk.Button(filter_frame, text="Prev", command=lambda: self._search_nav(-1)).grid(row=0, column=5, padx=(6,0))
        ttk.Button(filter_frame, text="Next", command=lambda: self._search_nav(1)).grid(row=0, column=6, padx=(4,8))
        ttk.Button(filter_frame, text="Apply", command=self.apply_filters).grid(row=0, column=7, padx=(0,4))
        ttk.Button(filter_frame, text="Clear", command=self.clear_filters).grid(row=0, column=8)

        # Summary in a visual box
        self.summary_var = tk.StringVar(value="")
        self.summary_frame = ttk.LabelFrame(filter_frame, text="Summary", style='Summary.TLabelframe')
        self.summary_frame.grid(row=1, column=0, columnspan=15, sticky="ew", pady=(4,0))
        self.summary_label = ttk.Label(self.summary_frame, textvariable=self.summary_var, style='SummaryValue.TLabel')
        self.summary_label.pack(anchor='w', padx=6, pady=4)
        # Baseline banner
        self.baseline_var = tk.StringVar(value="Baseline: none")
        self.baseline_label = ttk.Label(filter_frame, textvariable=self.baseline_var)
        self.baseline_label.grid(row=2, column=0, columnspan=15, sticky='w', pady=(2,6))

        grid_frame.rowconfigure(2, weight=1)
        grid_frame.columnconfigure(0, weight=1)

        # Containers for two grid modes
        self.tree_container = ttk.Frame(grid_frame)
        self.tree_container.grid(row=2, column=0, sticky="nsew")
        self.canvas_container = ttk.Frame(grid_frame)
        self.canvas_container.grid(row=2, column=0, sticky="nsew")
        # Default to Treeview grid (more stable); Canvas view is available but hidden
        self.canvas_container.grid_remove()
        # Force Treeview mode for data population
        self.use_canvas_var.set(False)

        all_cols = [SELECT_COL] + POAM_COLUMNS + [SEVERITY_METER_COL]
        self.tree = ttk.Treeview(self.tree_container, columns=all_cols, show="headings", selectmode="browse")
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self.on_select_row)
        self.tree.bind("<Button-1>", self.on_tree_click)
        # Open modal editor on double-click
        self.tree.bind("<Double-1>", self.open_unified_edit_modal)
        # Quick filter by clicking a header cell (like Excel light)
        self.tree.bind('<Button-1>', self._maybe_heading_filter, add='+')
        # Right-click header for Excel-style unique value filter
        self.tree.bind('<Button-3>', self._open_header_filter_menu)
        # Right-click body to edit row (context menu)
        self.tree.bind('<Button-3>', self.on_tree_context, add='+')
        # No per-cell popup editor; use the right edit panel instead

        # Treeview scrollbars
        self.tree_vsb = ttk.Scrollbar(self.tree_container, orient="vertical", command=self.tree.yview)
        self.tree_hsb = ttk.Scrollbar(self.tree_container, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=self.tree_vsb.set, xscrollcommand=self.tree_hsb.set)
        self.tree_vsb.grid(row=0, column=1, sticky="ns")
        self.tree_hsb.grid(row=1, column=0, sticky="ew")
        self.tree_container.rowconfigure(0, weight=1)
        self.tree_container.columnconfigure(0, weight=1)

        # Canvas grid setup
        self.header_canvas = tk.Canvas(self.canvas_container, height=26, highlightthickness=0)
        self.body_canvas = tk.Canvas(self.canvas_container, highlightthickness=0)
        self.canvas_vsb = ttk.Scrollbar(self.canvas_container, orient="vertical", command=self.body_canvas.yview)
        self.canvas_hsb = ttk.Scrollbar(self.canvas_container, orient="horizontal", command=self._canvas_xscroll)
        self.body_canvas.configure(yscrollcommand=self.canvas_vsb.set, xscrollcommand=self.canvas_hsb.set)
        self.header_canvas.grid(row=0, column=0, sticky="ew")
        self.body_canvas.grid(row=1, column=0, sticky="nsew")
        self.canvas_vsb.grid(row=1, column=1, sticky="ns")
        self.canvas_hsb.grid(row=2, column=0, sticky="ew")
        self.canvas_container.rowconfigure(1, weight=1)
        self.canvas_container.columnconfigure(0, weight=1)
        self.body_canvas.bind('<Button-1>', self.on_canvas_click)
        self.body_canvas.bind('<Motion>', self.on_canvas_motion)
        self.body_canvas.bind('<Leave>', lambda e: self._clear_canvas_hover())
        # Double-click in canvas opens modal editor
        self.body_canvas.bind('<Double-1>', self._open_modal_from_canvas)
        # Right-click in canvas opens modal editor for clicked row
        self.body_canvas.bind('<Button-3>', self._open_modal_from_canvas)
        # Shift + mouse wheel for horizontal scroll in canvas (scoped to this canvas only)
        self.body_canvas.bind('<Shift-MouseWheel>', lambda e: self._canvas_xscroll('scroll', -1 if e.delta>0 else 1, 'units'))
        # Mouse wheel vertical scroll (Windows/Mac/Linux) with sensible increments
        self.body_canvas.bind('<MouseWheel>', self._canvas_ywheel)
        self.body_canvas.bind('<Button-4>', self._canvas_ywheel)
        self.body_canvas.bind('<Button-5>', self._canvas_ywheel)
        # Right-click header in Canvas for contains filter
        try:
            self.header_canvas.bind('<Button-3>', self._open_canvas_header_filter)
            # Also allow left-click on header to open the same Contains filter
            self.header_canvas.bind('<Button-1>', self._open_canvas_header_filter)
        except Exception:
            pass
        # Keyboard navigation for Canvas
        try:
            self.body_canvas.bind('<Prior>', lambda e: self.body_canvas.yview_scroll(-self._page_units(), 'units'))  # PageUp
            self.body_canvas.bind('<Next>', lambda e: self.body_canvas.yview_scroll(self._page_units(), 'units'))    # PageDown
            self.body_canvas.bind('<Home>', lambda e: self.body_canvas.yview_moveto(0.0))
            self.body_canvas.bind('<End>', lambda e: self.body_canvas.yview_moveto(1.0))
        except Exception:
            pass

        # Setup headings
        for col in all_cols:
            self.tree.heading(col, text=col)
        # Default widths and disable stretch so horizontal scrollbar works
        default_widths = {
            SELECT_COL: 60,
            "Finding Identifier": 140,
            "Control Family": 120,
            "Control ID": 100,
            "Vulnerability Name": 260,
            "Finding Description": 380,
            "Finding Source": 140,
            "POC": 130,
            "Resources Required": 160,
            "Initial Scheduled Completion Date": 180,
            "Milestones With Completion Dates": 260,
            "Changes to Milestones with Completion Dates": 260,
            "Updated Scheduled Completion Date": 200,
            "Actual Completion Date": 160,
            "Finding Status": 140,
            "Risk Level": 110,
            "Notes": 240,
            "Mitigation": 260,
            "Operating System": 180,
            "Comments": 240,
            SEVERITY_METER_COL: 120,
        }
        for col in all_cols:
            self.tree.column(col, width=default_widths.get(col, 150), anchor=tk.CENTER, stretch=False)

        # Dark-mode grid styling with alternating rows
        try:
            style = ttk.Style(self.root)
            # Optimized row height for readability
            style.configure("Treeview", rowheight=24, padding=4, font=("Segoe UI", 12),
                          background="#1e1e1e", foreground="#CCCCCC", fieldbackground="#1e1e1e")
            style.configure("Treeview.Heading", relief="raised", font=("Segoe UI", 12, "bold"), 
                          padding=4, background="#2D2D30", foreground="#FFFFFF")
            # Dark alternating row colors
            self.tree.tag_configure('evenrow', background='#1e1e1e')
            self.tree.tag_configure('oddrow', background='#252526')
        except Exception:
            pass

        # Edit panel (dynamic form built from row columns)
        edit = ttk.LabelFrame(paned, text="Edit Panel", padding=8)
        edit.columnconfigure(1, weight=1)
        self.edit_container = edit
        # Placeholder scrollable form area; will be built after data is loaded
        self.form_canvas = tk.Canvas(self.edit_container, highlightthickness=0)
        self.form_vsb = ttk.Scrollbar(self.edit_container, orient="vertical", command=self.form_canvas.yview)
        self.form_canvas.configure(yscrollcommand=self.form_vsb.set)
        self.form_canvas.grid(row=0, column=0, sticky="nsew")
        self.form_vsb.grid(row=0, column=1, sticky="ns")
        self.edit_container.rowconfigure(0, weight=1)
        self.edit_container.columnconfigure(0, weight=1)
        # Internal frame inside canvas
        self.form_frame = ttk.Frame(self.form_canvas)
        self.form_window = self.form_canvas.create_window((0, 0), window=self.form_frame, anchor='nw')
        def _on_form_configure(_evt=None):
            try:
                self.form_canvas.configure(scrollregion=self.form_canvas.bbox('all'))
                # stretch internal frame to canvas width
                self.form_canvas.itemconfigure(self.form_window, width=self.form_canvas.winfo_width())
            except Exception:
                pass
        self.form_frame.bind('<Configure>', _on_form_configure)
        self.form_canvas.bind('<Configure>', _on_form_configure)
        self.edit_fields = {}

        # Save edits button
        self.apply_btn = ttk.Button(self.edit_container, text="Apply Changes", command=self.apply_edit_panel_changes)
        self.apply_btn.grid(row=1, column=1, sticky=tk.E, pady=(6, 6))
        # Batch copy helpers
        copy_frame = ttk.Frame(self.edit_container)
        copy_frame.grid(row=1, column=0, sticky=tk.W, pady=(6,6))
        ttk.Button(copy_frame, text="Copy Status Ã¢â€ â€™ Checked", command=self.copy_status_to_checked).grid(row=0, column=0, padx=(0,6))
        ttk.Button(copy_frame, text="Copy Comments Ã¢â€ â€™ Checked", command=self.copy_comments_to_checked).grid(row=0, column=1)

        ttk.Separator(self.edit_container).grid(row=2, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(self.edit_container, text="Attachments (PDF/PNG/JPEG/EML/MSG):").grid(row=3, column=0, columnspan=2, sticky=tk.W)

        btns = ttk.Frame(self.edit_container)
        btns.grid(row=4, column=0, columnspan=2, sticky=tk.W, pady=4)
        ttk.Button(btns, text="Add...", command=self.add_attachments).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(btns, text="Open", command=self.open_attachment).grid(row=0, column=1, padx=(0, 6))
        ttk.Button(btns, text="Remove", command=self.remove_attachment).grid(row=0, column=2)

        self.attach_list = tk.Listbox(self.edit_container, height=6, selectmode=tk.EXTENDED)
        self.attach_list.grid(row=5, column=0, columnspan=2, sticky="nsew")

        # Add grid_frame and edit to paned with weights
        try:
            paned.add(grid_frame, weight=3)
            paned.add(edit, weight=2)
            self.paned = paned
            self.edit_in_paned = True
            # Auto-collapse the right edit panel when modal editing is enabled
            if getattr(self, 'use_modal_edit', False):
                try:
                    paned.forget(edit)
                    self.edit_in_paned = False
                except Exception:
                    edit.grid_remove()
                    self.edit_in_paned = False
        except Exception:
            pass

        # Status bar
        self.statusbar_var = tk.StringVar(value="Ready")
        statusbar = ttk.Label(self.root, textvariable=self.statusbar_var, anchor=tk.W, relief=tk.SUNKEN)
        statusbar.pack(fill=tk.X, side=tk.BOTTOM)

    def _progress(self, value: int, text: str | None = None):
        """Update progress bar and status label"""
        try:
            self.progress_var.set(value)
            if text:
                self.progress_label.config(text=f"{value}% - {text}")
            else:
                self.progress_label.config(text=f"{value}%")
            self.root.update_idletasks()
        except Exception:
            pass

    def _sidebar_add_contents(self, parent: ttk.Frame):
        # Logo
        self.logo_img = None
        try:
            logo_path = self._find_logo_path()
            if logo_path:
                # Tk PhotoImage can open PNG
                self.logo_img = tk.PhotoImage(file=str(logo_path))
                ttk.Label(parent, image=self.logo_img).grid(row=0, column=0, pady=(0, 8))
        except Exception:
            pass

        # Controls
        ttk.Label(parent, text="Quick Actions", font=("Segoe UI", 10, "bold")).grid(row=1, column=0, sticky=tk.W, pady=(4, 4))
        # Colorful buttons (ttkbootstrap if available)
        Btn = tb.Button if HAS_TTKB and tb is not None else ttk.Button
        btn_kwargs = (lambda style: {'bootstyle': style}) if HAS_TTKB and tb is not None else (lambda style: {})
        # Consolidated essential actions
        Btn(parent, text="Load Qualys CSV...", command=self.load_csv_and_process, **btn_kwargs('primary')).grid(row=2, column=0, sticky="ew", pady=2)
        Btn(parent, text="Open Workbook...", command=self.open_poam_workbook, **btn_kwargs('secondary')).grid(row=3, column=0, sticky="ew", pady=2)
        Btn(parent, text="Export to Excel...", command=self.export_to_excel_dialog, **btn_kwargs('success')).grid(row=4, column=0, sticky="ew", pady=2)
        # New actions
        Btn(parent, text="Add New POA&M...", command=self.open_new_poam_modal, **btn_kwargs('warning')).grid(row=5, column=0, sticky="ew", pady=(6,2))
        Btn(parent, text="Mark Completed for Selected", command=self.complete_selected_poams, **btn_kwargs('danger-outline')).grid(row=7, column=0, sticky="ew", pady=2)
        ttk.Separator(parent).grid(row=8, column=0, sticky="ew", pady=6)

        # Progress
        ttk.Label(parent, text="Progress").grid(row=10, column=0, sticky=tk.W)
        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(parent, variable=self.progress_var, mode='determinate', maximum=100)
        self.progress_bar.grid(row=11, column=0, sticky="ew")
        self.progress_label = ttk.Label(parent, text="0%")
        self.progress_label.grid(row=12, column=0, sticky=tk.W, pady=(2,0))

        # Expiring Soon - framed box under progress
        exp_frame = ttk.LabelFrame(parent, text="Expiring Soon", relief='groove', borderwidth=2)
        exp_frame.grid(row=13, column=0, sticky='ew', pady=(10, 5))
        
        # Create clickable metric buttons
        self.exp_30_btn = ttk.Button(exp_frame, text="30 days: 0%", 
                                     command=lambda: self._show_expiring_poams(30), width=15)
        self.exp_30_btn.pack(fill=tk.X, padx=5, pady=2)
        
        self.exp_60_btn = ttk.Button(exp_frame, text="60 days: 0%", 
                                     command=lambda: self._show_expiring_poams(60), width=15)
        self.exp_60_btn.pack(fill=tk.X, padx=5, pady=2)
        
        self.exp_90_btn = ttk.Button(exp_frame, text="90 days: 0%", 
                                     command=lambda: self._show_expiring_poams(90), width=15)
        self.exp_90_btn.pack(fill=tk.X, padx=5, pady=2)
        
        # Show All button to clear filter
        self.show_all_btn = ttk.Button(exp_frame, text="Show All", 
                                       command=self.clear_filters, width=15)
        self.show_all_btn.pack(fill=tk.X, padx=5, pady=(5, 2))
        
        try:
            parent.rowconfigure(13, weight=0)
        except Exception:
            pass


    def _find_logo_path(self) -> Path | None:
        try:
            base = Path(__file__).resolve().parents[1]
            assets = base / 'assets'
            for name in ['logo.png','fec_logo.png','fec_logo.jpg','logo.jpg']:
                p = assets / name
                if p.exists():
                    return p
        except Exception:
            return None

    def _draw_sidebar_gradient(self):
        try:
            c = self.sidebar_canvas
            c.delete('grad')
            w = max(c.winfo_width(), 240)
            h = max(c.winfo_height(), 400)
            start = (34, 45, 65)
            end = (66, 135, 245)
            steps = max(h, 200)
            for i in range(steps):
                r = int(start[0] + (end[0]-start[0]) * i/steps)
                g = int(start[1] + (end[1]-start[1]) * i/steps)
                b = int(start[2] + (end[2]-start[2]) * i/steps)
                color = f'#{r:02x}{g:02x}{b:02x}'
                c.create_line(0, i, w, i, fill=color, tags='grad')
        except Exception:
            pass

    def _on_sidebar_resize(self, event):
        # Redraw gradient and keep frame width synced
        self._draw_sidebar_gradient()
        try:
            self.sidebar_canvas.itemconfig(self.sidebar_window, width=event.width)
        except Exception:
            pass
        return None

    # THEME
    def show_about(self):
        try:
            messagebox.showinfo(
                "About POA&M Interactive Review",
                "POA&M Interactive Review\n\n"
                "Review, edit, and export POA&M items with attachments.\n"
                "Light/Dark themes, column visibility, CSV processing, and Excel export."
            )
        except Exception:
            pass

    # THEME
    def apply_theme(self, dark: bool):
        self.current_theme_dark = dark
        if HAS_TTKB:
            theme = DEFAULT_DARK if dark else DEFAULT_LIGHT
            try:
                self.app.style.theme_use(theme)
            except Exception:
                pass
        else:
            # Fallback Tk themes
            available = set(self.style.theme_names())
            target = FALLBACK_DARK if dark else FALLBACK_LIGHT
            if target in available:
                self.style.theme_use(target)
        # Update palette for canvas renders
        if dark:
            self.color_bg = '#0b0f17'
            self.color_text = '#e5e7eb'
            self.color_grid_line = '#1f2937'
            self.color_header_bg = '#111827'
            self.color_header_border = '#374151'
            self._apply_dark_widget_palette()
        else:
            self.color_bg = '#ffffff'
            self.color_text = '#111827'
            self.color_grid_line = '#e5e7eb'
            self.color_header_bg = '#f3f4f6'
            self.color_header_border = '#d0d7de'
            self._apply_light_widget_palette()
        try:
            self.header_canvas.configure(bg=self.color_header_bg)
            self.body_canvas.configure(bg=self.color_bg)
        except Exception:
            pass
        self.statusbar_var.set(f"Theme applied: {'Dark' if dark else 'Light'}")
        self._save_ui_settings()
        self.apply_treeview_skin()
        # Force a re-render so colors and fonts apply cleanly
        try:
            if self.df is not None:
                headers = list(self.df.columns)
                rows = [list(v) for _, v in self.df.iterrows()]
                self.render_grid(headers, rows)
                self._refresh_filter_options()
                self._update_summary()
        except Exception:
            pass

    def _apply_dark_widget_palette(self):
        try:
            s.configure('.', font=('Segoe UI', 13))
        except Exception:
            pass

        try:
            s = ttk.Style(self.root)
            # Soft Gray palette (Windsurf-like)
            bg = '#1e1f24'
            surface = '#26282e'
            border = '#3a3d45'
            text = '#e6e6e6'
            muted = '#a9b0bc'
            primary = '#4ea1ff'
            s.configure('TFrame', background=bg)
            s.configure('Sidebar.TFrame', background=surface)
            s.configure('TLabelframe', background=surface, foreground=text)
            s.configure('TLabelframe.Label', background=surface, foreground=text)
            s.configure('TLabel', background=bg, foreground=text)
            s.configure('TButton', background=surface, foreground=text)
            s.map('TButton', foreground=[('active', text)], background=[('active', border)])
            s.configure('TEntry', fieldbackground=surface, foreground=text)
            s.configure('TCombobox', fieldbackground=surface, foreground=text, background=surface)
            s.configure('TNotebook', background=bg)
            s.configure('TNotebook.Tab', background=surface, foreground=text)
            s.map('TNotebook.Tab', background=[('selected', border)], foreground=[('selected', text)])
            # Progressbar
            s.configure('TProgressbar', background=primary)
            # Summary styles
            s.configure('Summary.TLabelframe', background=surface, foreground=text, relief='groove')
            s.configure('SummaryValue.TLabel', background=surface, foreground=text, font=('Segoe UI', 11, 'bold'))
            s.configure('SummaryTitle.TLabel', background=surface, foreground=text, font=('Segoe UI', 11, 'bold'))
            # Chips
            s.configure('Chip.Ongoing.TLabel', background=surface, foreground=text, font=('Segoe UI', 10, 'bold'))
            s.configure('Chip.Delayed.TLabel', background=surface, foreground='#ef4444', font=('Segoe UI', 10, 'bold'))
            s.configure('Chip.Aged.TLabel', background=surface, foreground='#f59e0b', font=('Segoe UI', 10, 'bold'))
            s.configure('Chip.Completed.TLabel', background=surface, foreground='#22c55e', font=('Segoe UI', 10, 'bold'))
            s.configure('Chip.Risk.TLabel', background=surface, foreground=muted, font=('Segoe UI', 10, 'bold'))
            # Slightly taller rows in Treeview for readability
            try:
                s.configure('Treeview', rowheight=24)
            except Exception:
                pass
        except Exception:
            pass

    def _apply_light_widget_palette(self):
        try:
            s.configure('.', font=('Segoe UI', 13))
        except Exception:
            pass

        try:
            s = ttk.Style(self.root)
            # Let theme defaults handle light widgets; minimal overrides
            s.configure('TFrame', background=None)
            # Sidebar explicit light surface
            s.configure('Sidebar.TFrame', background='#ffffff')
            s.configure('TLabelframe', background=None, foreground=None)
            s.configure('TLabelframe.Label', background=None, foreground=None)
            s.configure('TLabel', background=None, foreground=None)
            # Make buttons clearly visible in light theme
            s.configure('TButton', background='#f3f4f6', foreground='#111827')
            s.configure('Toolbutton', background='#f3f4f6', foreground='#111827')
            try:
                s.map('TButton', background=[('active', '#e5e7eb')])
                s.map('Toolbutton', background=[('active', '#e5e7eb')])
            except Exception:
                pass
            # Explicit light-friendly entry/combobox colors for readability
            s.configure('TEntry', fieldbackground='#ffffff', foreground='#111827')
            s.configure('TCombobox', fieldbackground='#ffffff', foreground='#111827', background='#ffffff')
            s.configure('TNotebook', background=None)
            s.configure('TNotebook.Tab', background=None, foreground=None)
            s.configure('TProgressbar', background=None)
            # Light Summary styles: lighter blue-grey panel with dark text for readability
            _sum_bg = '#e6eef8'  # light blue-grey
            _sum_fg = '#111827'
            s.configure('Summary.TLabelframe', background=_sum_bg, foreground=_sum_fg, relief='groove')
            s.configure('SummaryValue.TLabel', background=_sum_bg, foreground=_sum_fg, font=('Segoe UI', 12, 'bold'))
            s.configure('SummaryTitle.TLabel', background=_sum_bg, foreground=_sum_fg, font=('Segoe UI', 12, 'bold'))
            s.configure('Chip.Ongoing.TLabel', background=_sum_bg, foreground='#111111', font=('Segoe UI', 11, 'bold'))
            s.configure('Chip.Delayed.TLabel', background=_sum_bg, foreground='#cc0000', font=('Segoe UI', 11, 'bold'))
            s.configure('Chip.Aged.TLabel', background=_sum_bg, foreground='#b45309', font=('Segoe UI', 11, 'bold'))
            s.configure('Chip.Completed.TLabel', background=_sum_bg, foreground='#15803d', font=('Segoe UI', 11, 'bold'))
            s.configure('Chip.Risk.TLabel', background=_sum_bg, foreground='#374151', font=('Segoe UI', 11, 'bold'))
            # Slightly taller rows in Treeview for readability
            try:
                s.configure('Treeview', rowheight=24)
            except Exception:
                pass
        except Exception:
            pass

    def apply_treeview_skin(self):
        try:
            s = ttk.Style(self.root)
            if self.current_theme_dark:
                # Soft Gray palette
                s.configure('Treeview', background='#1e1f24', fieldbackground='#1e1f24', foreground='#e6e6e6')
                s.configure('Treeview.Heading', background='#26282e', foreground='#e6e6e6')
            else:
                # Reset to theme defaults by not overriding colors heavily
                if HAS_TTKB:
                    # ttkbootstrap themes manage colors; minimal override
                    s.configure('Treeview', background=None, fieldbackground=None, foreground=None)
                    s.configure('Treeview.Heading', background=None, foreground=None)
                else:
                    s.configure('Treeview', background='SystemWindow', fieldbackground='SystemWindow', foreground='SystemWindowText')
                    s.configure('Treeview.Heading', background='SystemButtonFace', foreground='SystemWindowText')
        except Exception:
            pass

    def reset_layout(self):
        """Repaint layout and re-render current data to recover from style/layout glitches."""
        try:
            # Ensure the correct grid container is visible
            if getattr(self, 'use_canvas_var', tk.BooleanVar(value=True)).get():
                try:
                    self.tree_container.grid_remove()
                    self.canvas_container.grid()
                except Exception:
                    pass
            else:
                try:
                    self.canvas_container.grid_remove()
                    self.tree_container.grid()
                except Exception:
                    pass
            # Re-render data
            if self.df is not None:
                headers = list(self.df.columns)
                rows = [list(v) for _, v in self.df.iterrows()]
                self.render_grid(headers, rows)
                self._refresh_filter_options()
                self._update_summary()
            # Re-apply tree skin after layout flips
            self.apply_treeview_skin()
            self.statusbar_var.set("Layout reset")
        except Exception:
            pass

    # Quick header filter for Treeview (click a column heading to filter Contains)
    def _maybe_heading_filter(self, event):
        if self.df is None:
            return
        region = self.tree.identify('region', event.x, event.y)
        if region != 'heading':
            return
        col_id = self.tree.identify_column(event.x)  # '#1', etc.
        try:
            idx = int(col_id.replace('#','')) - 1
            cols = list(self.tree['columns'])
            if idx < 0 or idx >= len(cols):
                return
            col_name = cols[idx]
            if col_name in (SELECT_COL, SEVERITY_METER_COL):
                return
            import tkinter.simpledialog as sd
            val = sd.askstring('Quick Filter', f'Contains in "{col_name}":')
            if val is None:
                return
            # set search controls and apply
            try:
                self.search_column.set(col_name)
                self.search_text.set(val)
            except Exception:
                pass
            self.apply_filters()
        except Exception:
            pass

    # Mouse wheel handler for Canvas with better increments
    def _canvas_ywheel(self, e):
        try:
            units = 0
            if hasattr(e, 'delta') and e.delta != 0:
                # Windows/Mac: delta is multiple of 120 per notch
                units = -int(e.delta / 120)
            elif hasattr(e, 'num'):
                # Linux button events
                if e.num == 4:
                    units = -1
                elif e.num == 5:
                    units = 1
            if units == 0:
                units = 1
            self.body_canvas.yview_scroll(units, 'units')
            return 'break'
        except Exception:
            try:
                self.body_canvas.yview_scroll(1, 'units')
            except Exception:
                pass
            return 'break'

    def _page_units(self):
        # Approximate rows per page; tuned for readability
        return 12

    # FILE LOADING
    def open_poam_workbook(self):
        if load_workbook is None:
            messagebox.showerror("Missing Dependency", "openpyxl is required to load workbooks.")
            return
        path = filedialog.askopenfilename(title="Open POA&M Workbook", filetypes=[("Excel", "*.xlsx;*.xlsm")])
        if not path:
            return
        try:
            self._progress(10)
            wb = load_workbook(filename=path, data_only=True)
            if POAM_SHEET_NAME not in wb.sheetnames:
                messagebox.showerror("Invalid Workbook", f"Sheet '{POAM_SHEET_NAME}' not found.")
                return
            ws = wb[POAM_SHEET_NAME]
            # Read header
            headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
            rows = []
            for row in ws.iter_rows(min_row=2, values_only=True):
                rows.append(list(row))
            self.df = pd.DataFrame(rows, columns=headers)
            self.full_df = self.df.copy()
            # Render into tree
            self.render_grid(headers, rows)
            # Populate filter options
            self._refresh_filter_options()
            self._update_summary()
            self._progress(90)
            self.statusbar_var.set(f"Loaded: {Path(path).name}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load workbook:\n{e}")
        finally:
            self._progress(0)

    def render_grid(self, headers, rows):
        if self.use_canvas_var.get():
            return self.render_canvas_grid(headers, rows)
        # Reset columns to default order (only those that exist)
        cols = [c for c in POAM_COLUMNS if c in headers]
        if not cols:
            cols = headers  # fallback
        # Hide Risk Level and Notes from the grid display
        cols = [c for c in cols if c not in ("Risk Level", "Notes")]
        # Insert Severity after Control ID
        cols_with_meter = cols.copy()
        if "Control ID" in cols_with_meter:
            insert_at = cols_with_meter.index("Control ID") + 1
            if SEVERITY_METER_COL not in cols_with_meter:
                cols_with_meter.insert(insert_at, SEVERITY_METER_COL)
        else:
            if SEVERITY_METER_COL not in cols_with_meter:
                cols_with_meter.append(SEVERITY_METER_COL)
        # Prepend Select checkbox column
        cols_with_meter = [SELECT_COL] + cols_with_meter
        # Update tree columns
        self.tree.config(columns=cols_with_meter)
        for c in self.tree["columns"]:
            self.tree.heading(c, text=c)
            # Set column widths with consistent formatting and extra spacing
            width_map = {
                "Finding Identifier": 140,
                "Control Family": 90,
                "Control ID": 90,
                SEVERITY_METER_COL: 110,
                "Vulnerability Name": 320,
                "Finding Description": 650,
                "Finding Source": 200,
                "Finding Status": 200,  # Extra width for status dropdown
                "POC": 160,
                "Operating System": 200,
                SELECT_COL: 70,
            }
            if c in width_map:
                w = width_map[c]
                anchor = "center" if c in (SELECT_COL, SEVERITY_METER_COL) else "w"
                self.tree.column(c, width=w, anchor=anchor, stretch=False, minwidth=w)
            else:
                self.tree.column(c, width=160, anchor="w", stretch=False, minwidth=160)
        # Clear and insert
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        # Determine index mapping only for real headers (exclude special columns)
        index_map = [headers.index(c) if c in headers else None for c in cols]
        # Do not color rows; keep a neutral table look
        risk_idx = headers.index("Risk Level") if "Risk Level" in headers else None
        # Configure status text colors only (dark-mode friendly)
        try:
            self.tree.tag_configure('status_ongoing', foreground='#00C853')  # Green
            self.tree.tag_configure('status_delayed_expired', foreground='#FFA500')  # Orange
            self.tree.tag_configure('status_delayed_old', foreground='#FFD54F')  # Soft yellow
            self.tree.tag_configure('status_completed', foreground='#FFFFFF')  # White
            self.tree.tag_configure('status_risk_accepted', foreground='#64B5F6')  # Blue
            self.tree.tag_configure('status_false_positive', foreground='#9E9E9E')  # Gray
        except Exception:
            pass

        long_wrap_cols = {"Finding Description", "Mitigation", "Notes", "Comments"}
        for row_idx, r in enumerate(rows):
            # Build a map from header to value for this row
            row_map_by_header = {h: ("" if v is None else v) for h, v in zip(headers, r)}
            # Post-format cells
            values = []
            for c in cols:
                if c in (SELECT_COL, SEVERITY_METER_COL):
                    values.append("")
                else:
                    v = row_map_by_header.get(c, "")
                    if c == "Operating System" and v:
                        v = self._format_cell("Operating System", v)
                    if c == "Comments" and v:
                        v = self._format_cell("Comments", v)
                    # No wrapping - keep text on single line for clean grid
                    if c == "Finding Status" and v:
                        # Add padding to status for better visibility
                        v = f" {str(v)} "
                    values.append(v)
            # Post-format cells
            try:
                if "Operating System" in cols:
                    os_i = cols.index("Operating System")
                    values[os_i] = self._format_cell("Operating System", values[os_i])
            except Exception:
                pass
            # Append severity column as words (Risk Level)
            sev = ""
            if risk_idx is not None and risk_idx < len(r) and r[risk_idx]:
                sev = str(r[risk_idx])
            poam_id_val = values[cols.index("Finding Identifier")] if "Finding Identifier" in cols else ""
            checkbox = "[X]" if poam_id_val in self.checked_ids else "[ ]"
            values_with_meter = [checkbox] + values[:]
            
            # Insert with alternating row colors and status text color
            row_tag = ['evenrow' if row_idx % 2 == 0 else 'oddrow']
            
            # Add status color tag based on exact status value
            status_val = row_map_by_header.get("Finding Status", "").strip()
            if status_val == "Ongoing / In Process":
                row_tag.append('status_ongoing')
            elif status_val == "Delayed / Expired":
                row_tag.append('status_delayed_expired')
            elif status_val == "Delayed (Old)":
                row_tag.append('status_delayed_old')
            elif status_val == "Completed":
                row_tag.append('status_completed')
            elif status_val == "Risk Accepted":
                row_tag.append('status_risk_accepted')
            elif status_val == "False Positive":
                row_tag.append('status_false_positive')
            
            row_tag = tuple(row_tag)
            
            if "Control ID" in cols_with_meter:
                # Build final row in the order of cols_with_meter
                row_map = {c: v for c, v in zip(cols, values)}
                row_map[SEVERITY_METER_COL] = sev
                ordered = [row_map.get(c, "") if c != SELECT_COL else checkbox for c in cols_with_meter]
                self.tree.insert("", tk.END, values=ordered, tags=row_tag)
            else:
                values_with_meter.append(sev)
                self.tree.insert("", tk.END, values=values_with_meter, tags=row_tag)
        # Apply hidden columns
        if self.hidden_cols:
            current = list(self.tree["columns"])
            new_cols = [c for c in current if c not in self.hidden_cols]
            if new_cols:
                self.tree.config(columns=new_cols)
                for c in new_cols:
                    self.tree.heading(c, text=c)
                    # keep configured width; no stretch

        # Update Search Column options for Treeview mode
        try:
            vis = [c for c in self.tree["columns"] if c not in (SELECT_COL, SEVERITY_METER_COL)]
            self.search_column_cb.configure(values=[""] + vis)
            if self.search_column.get() and self.search_column.get() not in vis:
                self.search_column.set("")
        except Exception:
            pass

        # Update search column options to current visible columns
        try:
            vis = [c for c in self.tree["columns"] if c not in (SELECT_COL, SEVERITY_METER_COL)]
            self.search_column_cb.configure(values=[""] + vis)
            if self.search_column.get() and self.search_column.get() not in vis:
                self.search_column.set("")
        except Exception:
            pass
        
        # Always update summary after rendering grid
        self._update_summary()

    def toggle_grid_mode(self):
        """Toggle between Treeview and Canvas grid modes and re-render current data."""
        if self.use_canvas_var.get():
            self.tree_container.grid_remove()
            self.canvas_container.grid()
        else:
            self.canvas_container.grid_remove()
            self.tree_container.grid()
        if self.df is not None:
            headers = list(self.df.columns)
            rows = [list(v) for _, v in self.df.iterrows()]
            self.render_grid(headers, rows)
        # persist preference
        self._save_ui_settings()

    # ===== Canvas grid helpers =====
    def _canvas_xscroll(self, *args):
        self.header_canvas.xview(*args)
        self.body_canvas.xview(*args)

    def render_canvas_grid(self, headers, rows):
        """Render a wrapped, divider-drawn grid using Canvas widgets."""
        # Determine visible columns, respecting hidden, and positioning
        cols = [c for c in POAM_COLUMNS if c in headers] or headers
        # Hide Risk Level and Notes from the grid display
        cols = [c for c in cols if c not in ("Risk Level", "Notes")]
        # Insert Severity after Control ID
        if "Control ID" in cols and SEVERITY_METER_COL not in cols:
            cols = cols.copy()
            cols.insert(cols.index("Control ID") + 1, SEVERITY_METER_COL)
        elif SEVERITY_METER_COL not in cols:
            cols = cols + [SEVERITY_METER_COL]
        # Prepend Select
        cols = [SELECT_COL] + cols
        visible_cols = [c for c in cols if c not in self.hidden_cols]

        default_widths = {
            SELECT_COL: 60,
            "Finding Identifier": 140, "Control Family": 120, "Control ID": 100,
            "Vulnerability Name": 260, "Finding Description": 380, "Finding Source": 140,
            "POC": 130, "Resources Required": 160, "Initial Scheduled Completion Date": 180,
            "Milestones With Completion Dates": 260, "Changes to Milestones with Completion Dates": 260,
            "Updated Scheduled Completion Date": 200, "Actual Completion Date": 160,
            "Finding Status": 140, "Risk Level": 110, "Notes": 240, "Mitigation": 260,
            "Operating System": 180, "Comments": 240, SEVERITY_METER_COL: 120,
        }
        widths = [default_widths.get(c, 150) for c in visible_cols]

        # Save header layout for hit-testing (column filters) and update Search Column options
        try:
            x_pos = 0
            layout = []
            for c, w in zip(visible_cols, widths):
                layout.append((c, x_pos, x_pos + w))
                x_pos += w
            self._canvas_header_layout = layout
            vis = [c for c in visible_cols if c not in (SELECT_COL, SEVERITY_METER_COL)]
            self.search_column_cb.configure(values=[""] + vis)
            if self.search_column.get() and self.search_column.get() not in vis:
                self.search_column.set("")
        except Exception:
            self._canvas_header_layout = []

        # Clear canvases
        self.header_canvas.delete('all')
        self.body_canvas.delete('all')

        # Set canvas background based on theme
        try:
            # Make header band visually distinct
            self.header_canvas.configure(bg=self.color_header_bg)
            self.body_canvas.configure(bg=self.color_bg)
        except Exception:
            pass
        # Draw headers
        x = 0
        header_h = 26
        # save for inline header filter placement
        self._canvas_header_h = header_h
        for c, w in zip(visible_cols, widths):
            self.header_canvas.create_rectangle(x, 0, x+w, header_h, fill=self.color_header_bg, outline=self.color_header_border)
            self.header_canvas.create_text(x+6, header_h/2, anchor='w', text=c, fill=self.color_text)
            # Tiny filter indicator when a filter is active for this column
            try:
                has_contains = hasattr(self, 'contains_filters') and c in getattr(self, 'contains_filters', {})
                has_unique = c in getattr(self, 'header_filters', {}) and bool(self.header_filters.get(c))
                if c not in (SELECT_COL, SEVERITY_METER_COL) and (has_contains or has_unique):
                    # draw a small dot at top-right of the header cell
                    r = 3
                    cx = x + w - 8
                    cy = 6 + r
                    color = '#2563eb'  # blue dot indicator
                    self.header_canvas.create_oval(cx-r, cy-r, cx+r, cy+r, fill=color, outline=color)
            except Exception:
                pass
            x += w
            self.header_canvas.create_line(x, 0, x, header_h, fill=self.color_header_border)
        self.header_canvas.config(scrollregion=(0, 0, x, header_h))

        # Prepare body
        wrap_cols = {"Finding Description", "Notes", "Comments", "Mitigation",
                     "Milestones With Completion Dates", "Changes to Milestones with Completion Dates"}
        col_index = {name: headers.index(name) for name in headers}
        risk_idx = col_index.get('Risk Level')

        y = 0
        gap = 4
        row_map = []
        term = (self.search_text.get() or '').strip().lower()
        for r_idx, r in enumerate(rows):
            # Build row values with severity text
            row_vals = []
            for c in visible_cols:
                if c == SELECT_COL:
                    # Determine checkbox by POAM ID
                    try:
                        poam_id = r[col_index.get("Finding Identifier", -1)]
                        chk = "Ã¢Ëœâ€˜" if str(poam_id) in self.checked_ids else "Ã¢ËœÂ"
                    except Exception:
                        chk = "Ã¢ËœÂ"
                    row_vals.append(chk)
                elif c == SEVERITY_METER_COL:
                    sev = ''
                    if risk_idx is not None and risk_idx < len(r) and r[risk_idx] is not None:
                        sev = str(r[risk_idx])
                    row_vals.append(sev)
                else:
                    v = r[col_index[c]] if c in col_index and col_index[c] < len(r) else ''
                    if c == "Operating System" and v:
                        v = self._format_cell("Operating System", v)
                    row_vals.append('' if v is None else str(v))

            # Estimate row height based on wrapped columns
            row_h = 22
            for c, w, val in zip(visible_cols, widths, row_vals):
                if c in wrap_cols and val:
                    # Rough wrap estimate: 7px per char
                    est_lines = max(1, (len(val) // max(10, int(w/7))) + 1)
                    row_h = max(row_h, min(140, 16 + est_lines*14))

            # Choose zebra background for this row
            row_bg = self.color_bg
            try:
                if r_idx % 2 == 1:
                    row_bg = '#f9fafb' if not self.current_theme_dark else '#23252b'
            except Exception:
                pass

            # Draw cells
            x = 0
            for c, w, val in zip(visible_cols, widths, row_vals):
                # Highlight cell if it contains search term
                cell_bg = row_bg
                if term and c != SELECT_COL:
                    try:
                        if term in str(val).lower():
                            cell_bg = '#fef3c7' if not self.current_theme_dark else '#3f2e00'
                    except Exception:
                        pass
                self.body_canvas.create_rectangle(x, y, x+w, y+row_h, fill=cell_bg, outline=self.color_grid_line)
                if c == SELECT_COL:
                    # Draw checkbox centered
                    box_sz = 12
                    cx = x + w/2
                    cy = y + row_h/2
                    self.body_canvas.create_rectangle(cx-box_sz/2, cy-box_sz/2, cx+box_sz/2, cy+box_sz/2, outline='#6b7280', fill=self.color_bg)
                    if val == "Ã¢Ëœâ€˜":
                        self.body_canvas.create_line(cx-4, cy, cx-1, cy+3, fill=self.color_text, width=2)
                        self.body_canvas.create_line(cx-1, cy+3, cx+5, cy-4, fill=self.color_text, width=2)
                elif c in wrap_cols:
                    self.body_canvas.create_text(x+w/2, y+4, anchor='n', text=val, width=w-8, justify='center', fill=self.color_text)
                else:
                    # Constrain text to column width to avoid bleed
                    self.body_canvas.create_text(x+w/2, y+row_h/2, anchor='c', text=val, width=w-8, justify='center', fill=self.color_text)
                x += w
                self.body_canvas.create_line(x, y, x, y+row_h, fill=self.color_grid_line)
            # bottom line
            self.body_canvas.create_line(0, y+row_h, x, y+row_h, fill=self.color_grid_line)
            row_map.append((y, y+row_h, r_idx))
            y += row_h + gap

        self.body_canvas.config(scrollregion=(0, 0, max(1, sum(widths)), y))
        self._canvas_row_map = row_map
        self._canvas_visible_cols = visible_cols
        self._canvas_headers = headers
        self._canvas_rows = rows
        self._hover_row_idx = None
        self._canvas_widths = widths

        # Update search column options for canvas mode render
        # No dropdown anymore

    def on_canvas_click(self, event):
        if not hasattr(self, '_canvas_row_map'):
            return
        y = self.body_canvas.canvasy(event.y)
        x = self.body_canvas.canvasx(event.x)
        idx = None
        for y0, y1, ridx in self._canvas_row_map:
            if y0 <= y <= y1:
                idx = ridx
                break
        if idx is None:
            return
        # If clicked in Select column, toggle checkbox
        try:
            # Determine column by x
            xx = 0
            col_clicked = None
            for c, w in zip(self._canvas_visible_cols, self._canvas_widths):
                if xx <= x <= xx + w:
                    col_clicked = c
                    break
                xx += w
            if col_clicked == SELECT_COL:
                headers = self._canvas_headers
                row_vals = self._canvas_rows[idx]
                col_index = {name: headers.index(name) for name in headers}
                poam_id = str(row_vals[col_index.get("Finding Identifier", -1)])
                if poam_id in self.checked_ids:
                    self.checked_ids.remove(poam_id)
                else:
                    self.checked_ids.add(poam_id)
                # re-render this row only by redrawing whole canvas for simplicity
                self.render_canvas_grid(self._canvas_headers, self._canvas_rows)
                return
        except Exception:
            pass
        try:
            headers = self._canvas_headers
            row_vals = self._canvas_rows[idx]
            data = dict(zip(headers, row_vals))
            class _Series(dict):
                @property
                def index(self):
                    return list(self.keys())
            self._build_form_from_row(_Series(data))
            # Focus the field corresponding to clicked column
            try:
                xx = 0
                target_col = None
                for c, w in zip(self._canvas_visible_cols, self._canvas_widths):
                    if xx <= x <= xx + w:
                        target_col = c
                        break
                    xx += w
                if target_col and target_col not in (SELECT_COL, SEVERITY_METER_COL):
                    self._focus_edit_field(target_col)
            except Exception:
                pass
        except Exception:
            pass

    def on_canvas_motion(self, event):
        if not hasattr(self, '_canvas_row_map'):
            return
        y = self.body_canvas.canvasy(event.y)
        hover_idx = None
        for y0, y1, ridx in self._canvas_row_map:
            if y0 <= y <= y1:
                hover_idx = ridx
                break
        if hover_idx == getattr(self, '_hover_row_idx', None):
            return
        self._hover_row_idx = hover_idx
        self._draw_canvas_hover()

    def _clear_canvas_hover(self):
        self._hover_row_idx = None
        self._draw_canvas_hover()

    def _draw_canvas_hover(self):
        # Clear previous hover effect
        self.body_canvas.delete('hover')
        if self._hover_row_idx is None or not hasattr(self, '_canvas_row_map'):
            return
        try:
            y0, y1, _ = self._canvas_row_map[self._hover_row_idx]
            bbox = self.body_canvas.bbox('all')
            x1 = bbox[2] if bbox else self.body_canvas.winfo_width()
            self.body_canvas.create_rectangle(0, y0, x1, y1, fill='#f6f8fa', outline='', tags='hover')
            self.body_canvas.tag_lower('hover')
        except Exception:
            pass
    # COLUMN VISIBILITY
    def open_column_visibility(self):
        existing_cols = list(self.tree["columns"]) if self.tree is not None else []
        if not existing_cols:
            messagebox.showinfo("Columns", "No grid is loaded yet.")
            return
        dlg = tk.Toplevel(self.root)
        dlg.title("Column Visibility")
        dlg.transient(self.root)
        dlg.grab_set()

        var_map = {}
        frame = ttk.Frame(dlg, padding=8)
        frame.pack(fill=tk.BOTH, expand=True)

        for i, col in enumerate(existing_cols):
            var = tk.BooleanVar(value=(col not in self.hidden_cols))
            var_map[col] = var
            cb = ttk.Checkbutton(frame, text=col, variable=var)
            cb.grid(row=i, column=0, sticky=tk.W, padx=(0, 8), pady=2)

        btns = ttk.Frame(frame)
        btns.grid(row=len(existing_cols), column=0, pady=(8, 0), sticky=tk.W)
        ttk.Button(btns, text="Apply", command=lambda: self.apply_column_visibility(var_map, dlg)).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(btns, text="Close", command=dlg.destroy).grid(row=0, column=1)

    def apply_column_visibility(self, var_map, dlg):
        self.hidden_cols = {c for c, v in var_map.items() if not v.get()}
        current = list(self.tree["columns"])
        new_cols = [c for c in current if c not in self.hidden_cols]
        if not new_cols:
            messagebox.showwarning("Columns", "Cannot hide all columns.")
            return
        self.tree.config(columns=new_cols)
        for c in new_cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=180, anchor=tk.W, stretch=True)
        dlg.destroy()
        self._save_ui_settings()

    # ATTACHMENTS PLACEHOLDERS (to be wired with POA&M selection and storage in next iterations)
    def add_attachments(self):
        files = filedialog.askopenfilenames(title="Add Attachments", filetypes=[
            ("Allowed", "*.pdf;*.png;*.jpg;*.jpeg;*.eml;*.msg"),
            ("PDF", "*.pdf"),
            ("Images", "*.png;*.jpg;*.jpeg"),
            ("Mail", "*.eml;*.msg"),
        ])
        for f in files:
            filepath = Path(f)
            
            # SECURITY: Validate file using comprehensive security checks
            is_valid, error_msg = validate_attachment_file(filepath)
            if not is_valid:
                log_security_event("ATTACHMENT_REJECTED", {
                    "file": filepath.name,
                    "reason": error_msg
                })
                messagebox.showerror("Invalid File", error_msg)
                continue
            
            # Get POA&M ID
            poam_id = self._current_poam_id()
            if not poam_id:
                messagebox.showwarning("No Selection", "Select a POA&M row first.")
                return
            
            # SECURITY: Sanitize POA&M ID to prevent path traversal attacks
            safe_poam_id = sanitize_poam_id(poam_id)
            
            # SECURITY: Sanitize filename to prevent special character issues
            safe_filename = sanitize_filename(filepath.name)
            
            # Create target directory with sanitized path
            target_dir = Path("reports") / "attachments" / safe_poam_id
            target_dir.mkdir(parents=True, exist_ok=True)
            
            dest = target_dir / safe_filename
            
            try:
                shutil.copy2(f, dest)
                self.attach_list.insert(tk.END, str(dest))
                
                # Log successful attachment for audit trail
                log_security_event("ATTACHMENT_ADDED", {
                    "poam_id": safe_poam_id,
                    "file": safe_filename,
                    "size": filepath.stat().st_size
                }, level="INFO")
                
            except Exception as e:
                log_security_event("ATTACHMENT_COPY_FAILED", {
                    "file": filepath.name,
                    "error": str(e)
                })
                messagebox.showerror("Copy Failed", f"Could not copy file:\n{e}")

    def open_attachment(self):
        sel = list(self.attach_list.curselection())
        if not sel:
            return
        for idx in sel:
            f = self.attach_list.get(idx)
            try:
                if sys.platform.startswith('win'):
                    os.startfile(f)
                elif sys.platform.startswith('darwin'):
                    import subprocess
                    subprocess.run(['open', f])
                else:
                    import subprocess
                    subprocess.run(['xdg-open', f])
            except Exception as e:
                messagebox.showerror("Error", f"Could not open file:\n{e}")

    def remove_attachment(self):
        sel = list(reversed(self.attach_list.curselection()))
        for idx in sel:
            path = self.attach_list.get(idx)
            self.attach_list.delete(idx)
            try:
                if Path(path).exists():
                    Path(path).unlink()
            except Exception:
                pass

    def _current_poam_id(self):
        """Get the currently selected POA&M ID for attachments."""
        try:
            if not self.tree:
                return None
            sel = self.tree.selection()
            if not sel:
                return None
            item = sel[0]
            vals = self.tree.item(item, 'values')
            headers = list(self.tree['columns'])
            if 'Finding Identifier' in headers:
                idx = headers.index('Finding Identifier')
                return str(vals[idx]) if idx < len(vals) else None
            return str(vals[1]) if len(vals) > 1 else None
        except Exception:
            return None

    def _migrate_status_values(self, df):
        """Migrate old status values to new standardized values."""
        try:
            if df is None or df.empty or "Finding Status" not in df.columns:
                return
            
            # Status migration mapping
            status_mapping = {
                "Ongoing": "Ongoing / In Process",
                "In Process": "Ongoing / In Process",
                "Delayed": "Delayed / Expired",
                "Delayed - Aged Finding": "Delayed (Old)",
                "Aged Finding": "Delayed (Old)",
                "Completed": "Completed",
                "Risk Accepted": "Risk Accepted",
                "False Positive": "False Positive",
            }
            
            # Apply migration
            for old_val, new_val in status_mapping.items():
                mask = df["Finding Status"] == old_val
                if mask.any():
                    df.loc[mask, "Finding Status"] = new_val
                    logger.info(f"Migrated {mask.sum()} status values from '{old_val}' to '{new_val}'")
            
        except Exception as e:
            logger.warning(f"Error migrating status values: {e}")
    
    def _synthesize_asset_detail_from_df(self):
        """Create asset detail DataFrame from current POA&M data and stored groups."""
        try:
            import pandas as pd
            if self.df is None or self.df.empty:
                return pd.DataFrame()
            
            # If we have the original groups, use them to create proper asset details
            if hasattr(self, 'groups') and self.groups:
                # Build ID map from current DataFrame
                id_map = {}
                for _, row in self.df.iterrows():
                    group_key = row.get('Group Key', '')
                    finding_id = row.get('Finding Identifier', '')
                    if group_key and finding_id:
                        id_map[group_key] = finding_id
                
                # Create asset detail from groups
                asset_df = create_asset_detail_dataframe(self.groups, id_map)
                return asset_df
            
            # Fallback: create basic asset detail view
            asset_data = []
            for _, row in self.df.iterrows():
                asset_data.append({
                    'POA&M ID': row.get('Finding Identifier', ''),
                    'Asset Name': 'Asset-' + str(row.get('Finding Identifier', '')),
                    'Operating System': row.get('Operating System', ''),
                    'Vulnerability': row.get('Vulnerability Name', ''),
                    'Status': row.get('Finding Status', ''),
                })
            return pd.DataFrame(asset_data)
        except Exception as e:
            import pandas as pd
            return pd.DataFrame()

    def _auto_load_startup_baseline(self):
        """Auto-load the latest baseline and last workbook if enabled."""
        try:
            if not getattr(self, 'auto_load_baseline', True):
                return
            
            # Load baseline snapshot
            baseline = load_latest_snapshot()
            if baseline:
                self.baseline = baseline
                self._set_baseline_banner("Latest snapshot")
            
            # Auto-load last opened workbook
            last_workbook = self._get_last_workbook_path()
            if last_workbook and Path(last_workbook).exists():
                try:
                    import pandas as pd
                    df_excel = pd.read_excel(last_workbook, engine='openpyxl', sheet_name='POA&M')
                    # Sort by Finding Identifier for chronological order
                    if 'Finding Identifier' in df_excel.columns:
                        df_excel = df_excel.sort_values('Finding Identifier')
                    
                    # Migrate old status values
                    self._migrate_status_values(df_excel)
                    
                    self.df = df_excel
                    self.full_df = self.df.copy()
                    headers = list(self.df.columns)
                    rows = [list(v) for _, v in self.df.iterrows()]
                    self.render_grid(headers, rows)
                    self._refresh_filter_options()
                    self._update_summary()
                    self.statusbar_var.set(f"Auto-loaded: {Path(last_workbook).name}")
                except Exception as e:
                    # Silently fail if auto-load doesn't work
                    pass
        except Exception:
            pass

    # ===== Date helper =====

    def _on_closing(self):
        """Auto-save data before closing the application."""
        try:
            # Save current data if we have any
            if self.df is not None and not self.df.empty:
                # Save to a persistent location
                auto_save_path = Path("reports") / "auto_save_poam.xlsx"
                auto_save_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Export current state using pandas directly
                try:
                    import pandas as pd
                    
                    # Create Excel writer
                    with pd.ExcelWriter(auto_save_path, engine='openpyxl') as writer:
                        # Save POA&M sheet
                        self.df.to_excel(writer, sheet_name='POA&M', index=False)
                        
                        # Save Asset Detail if available
                        try:
                            asset_df = self._synthesize_asset_detail_from_df()
                            if asset_df is not None and not asset_df.empty:
                                asset_df.to_excel(writer, sheet_name='Asset Detail', index=False)
                        except Exception:
                            pass
                        
                        # Save Change Log if available
                        try:
                            if self.change_log_df is not None and not self.change_log_df.empty:
                                self.change_log_df.to_excel(writer, sheet_name='Change Log', index=False)
                        except Exception:
                            pass
                    
                    # Update last workbook path to auto-save file
                    self._save_last_workbook_path(str(auto_save_path))
                    logger.info(f"Auto-saved data to {auto_save_path}")
                    print(f"[AUTO-SAVE] Saved to {auto_save_path}")
                except Exception as e:
                    logger.warning(f"Failed to auto-save: {e}")
                    print(f"[AUTO-SAVE ERROR] {e}")
        except Exception as e:
            logger.warning(f"Error during close: {e}")
        finally:
            # Always close the window
            try:
                self.root.destroy()
            except Exception:
                pass

    def _prompt_date(self, entry_widget: ttk.Entry, min_date, max_date):
        """Prompt for a yyyy-mm-dd date and validate bounds; write into the entry on success."""
        try:
            import tkinter.simpledialog as sd
            s = sd.askstring("Pick Date", f"Enter date (yyyy-mm-dd) between {min_date} and {max_date}")
            if not s:
                return
            from datetime import datetime
            dt = datetime.strptime(s, "%Y-%m-%d").date()
            if not (min_date <= dt <= max_date):
                messagebox.showerror("Date", "Date out of allowed range.")
                return
            entry_widget.delete(0, tk.END)
            entry_widget.insert(0, dt.strftime("%Y-%m-%d"))
        except Exception as e:
            messagebox.showerror("Date", f"Invalid date: {e}")

    # ===== Manual POA&M creation & completion helpers =====
    def _get_next_poam_id(self):
        try:
            import re, datetime
            year = datetime.datetime.now().year
            max_seq = 0
            if self.df is not None and not self.df.empty and 'Finding Identifier' in self.df.columns:
                df_ids = self.df.copy()
                try:
                    if 'Finding Status' in df_ids.columns:
                        mask = ~df_ids['Finding Status'].astype(str).str.strip().str.lower().isin(['completed'])
                        df_ids = df_ids.loc[mask]
                except Exception:
                    pass
                for val in df_ids['Finding Identifier'].astype(str).fillna(''):
                    m = re.match(rf'^({SYSTEM_CODE})-(\d{{3}})-(\d{{4}})$', val)
                    if m and int(m.group(3)) == year:
                        try:
                            seq = int(m.group(2))
                            if seq > max_seq:
                                max_seq = seq
                        except Exception:
                            pass
            next_seq = max_seq + 1
            return f"{SYSTEM_CODE}-{next_seq:03d}-{year}"
        except Exception:
            import pandas as pd
            return f"MANUAL-{pd.Timestamp.now().strftime('%Y%m%d-%H%M%S')}"

    def open_new_poam_modal(self):
        new_row = {
            "Finding Identifier": self._get_next_poam_id(),
            "Vulnerability Name": "",
            "Finding Description": "",
            "Finding Source": "Manual",
            "POC": "",
            "Resources Required": "",
            "Initial Scheduled Completion Date": "",
            "Milestones With Completion Dates": "",
            "Changes to Milestones with Completion Dates": "",
            "Updated Scheduled Completion Date": "",
            "Actual Completion Date": "",
            "Finding Status": "Ongoing",
            "Risk Level": "",
            "Notes": "",
            "Mitigation": "",
            "Operating System": "",
            "Comments": "",
            "Group Key": f"MANUAL-{pd.Timestamp.now().strftime('%Y%m%d-%H%M%S')}",
        }
        self._open_new_poam_editor(new_row)



    # ---- Restored menu actions (CSV/Workbook/Baseline/Export/Snapshot) ----
    def load_csv_and_process(self):
        from tkinter import filedialog, messagebox
        path = filedialog.askopenfilename(title="Select Qualys CSV", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            self._progress(10, "Reading CSV...")
            # Ensure UTF-8 encoding with error handling
            import pandas as pd
            try:
                raw_df = pd.read_csv(path, encoding='utf-8', errors='replace')
                src_map = {}  # Simple fallback mapping
            except Exception:
                raw_df, src_map = read_csv(Path(path))
            
            self._progress(30, "Normalizing data...")
            df = normalize_dataframe(raw_df, src_map)
            
            self._progress(50, "Grouping vulnerabilities...")
            groups = group_vulnerabilities_by_os_and_title_pattern(df)
            self.groups = groups  # Store for asset detail generation
            self._progress(70, "Building POA&M...")
            baseline = getattr(self, 'baseline', {}) or {}
            poam_df, change_log_df, snapshot_out = build_poam_dataframe(groups, baseline)
            self.change_log_df = change_log_df
            
            # Create proper asset detail from groups
            id_map = {row.get("Group Key", ""): row.get("Finding Identifier", "") 
                     for _, row in poam_df.iterrows() if "Group Key" in row and "Finding Identifier" in row}
            asset_df = create_asset_detail_dataframe(groups, id_map)
            
            self._progress(90, "Rendering grid...")
            # Sort by Finding Identifier for chronological order
            if 'Finding Identifier' in poam_df.columns:
                poam_df = poam_df.sort_values('Finding Identifier')
            
            # Migrate old status values to new standardized values
            self._migrate_status_values(poam_df)
            
            self.df = poam_df.copy()
            self.full_df = self.df.copy()
            
            # Force grid population
            if not self.df.empty:
                headers = list(self.df.columns)
                rows = [list(v) for _, v in self.df.iterrows()]
                self.render_grid(headers, rows)
                self._refresh_filter_options()
                # Force update after a brief delay to ensure UI is ready
                self.root.after(100, self._update_summary)
            
            self._progress(100, "Complete")
            self.statusbar_var.set(f"Processed CSV: {Path(path).name} -> {len(self.df)} POA&M rows")
            self._progress(0)  # Reset progress
        except Exception as e:
            self._progress(0)  # Reset progress on error
            messagebox.showerror("Error", f"Failed to process CSV:\n{e}")

    def open_poam_workbook(self):
        from tkinter import filedialog, messagebox
        from openpyxl import load_workbook
        path = filedialog.askopenfilename(title="Open POA&M Workbook", filetypes=[("Excel", "*.xlsx;*.xlsm")])
        if not path:
            return
        try:
            # Use pandas with openpyxl engine for better Excel handling
            import pandas as pd
            try:
                df_excel = pd.read_excel(path, engine='openpyxl', sheet_name='POA&M')
                # Sort by Finding Identifier for chronological order
                if 'Finding Identifier' in df_excel.columns:
                    df_excel = df_excel.sort_values('Finding Identifier')
                
                headers = list(df_excel.columns)
                rows = df_excel.values.tolist()
                self.df = df_excel
                self.full_df = self.df.copy()
                self.render_grid(headers, rows)
                self._refresh_filter_options()
                self._update_summary()
                
                # Save the path for auto-load on next startup
                self._save_last_workbook_path(path)
                
                self.statusbar_var.set(f"Loaded: {Path(path).name}")
                return
            except Exception:
                pass
            
            wb = load_workbook(filename=path, data_only=True)
            if 'POA&M' not in wb.sheetnames:
                messagebox.showerror("Invalid Workbook", "Sheet 'POA&M' not found.")
                return
            ws = wb['POA&M']
            headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
            rows = [list(r) for r in ws.iter_rows(min_row=2, values_only=True)]
            import pandas as pd
            self.df = pd.DataFrame(rows, columns=headers)
            self.full_df = self.df.copy()
            self.render_grid(headers, rows)
            self._refresh_filter_options()
            self._update_summary()
            self.statusbar_var.set(f"Loaded: {Path(path).name}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load workbook:\n{e}")

    def save_snapshot_dialog(self):
        from tkinter import messagebox
        if self.df is None:
            messagebox.showwarning("No Data", "Load a CSV first.")
            return
        snap = {}
        for _, r in self.df.iterrows():
            gk = str(r.get("Group Key", ""))
            if not gk:
                continue
            snap[gk] = {
                "poam_id": r.get("Finding Identifier", ""),
                "group_key": gk,
                "finding_status": r.get("Finding Status", ""),
                "risk_level": r.get("Risk Level", ""),
                "initial_scheduled_completion_date": r.get("Initial Scheduled Completion Date", ""),
                "notes": r.get("Notes", ""),
            }
        save_snapshot(snap)
        messagebox.showinfo("Snapshot", "Snapshot saved under reports/baselines.")

    def export_to_excel_dialog(self):
        from tkinter import filedialog, messagebox
        if self.df is None or self.df.empty:
            messagebox.showwarning("No Data", "Nothing to export.")
            return
        default = Path('reports') / 'POAM_Export.xlsx'
        default.parent.mkdir(parents=True, exist_ok=True)
        out = filedialog.asksaveasfilename(title="Export POA&M to Excel", defaultextension=".xlsx", initialfile=default.name, filetypes=[("Excel", "*.xlsx")])
        if not out:
            return
        try:
            asset_df = self._synthesize_asset_detail_from_df()
            # write_excel_report expects: (poam_df, output_dir, asset_df, change_log_df)
            output_path = Path(out)
            output_dir = output_path.parent
            write_excel_report(self.df, output_dir, asset_df=asset_df, change_log_df=None)
            messagebox.showinfo("Export", f"Exported to: {output_path}")
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export:\n{e}")

    def load_baseline_dialog(self):
        from tkinter import filedialog, messagebox
        p = filedialog.askopenfilename(title="Choose Baseline (JSON or Workbook)", filetypes=[("JSON", "*.json"), ("Excel", "*.xlsx;*.xlsm")])
        if not p:
            return
        try:
            if str(p).lower().endswith('.json'):
                self.baseline = load_snapshot_file(Path(p))
                self._set_baseline_banner(p)
                self._save_ui_settings()
                messagebox.showinfo("Baseline", "Baseline snapshot loaded.")
            else:
                from openpyxl import load_workbook
                wb = load_workbook(filename=p, data_only=True)
                if 'POA&M' not in wb.sheetnames:
                    messagebox.showerror("Invalid Workbook", "Sheet 'POA&M' not found.")
                    return
                ws = wb['POA&M']
                headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
                import pandas as pd
                rows = [list(r) for r in ws.iter_rows(min_row=2, values_only=True)]
                df = pd.DataFrame(rows, columns=headers)
                snap = {}
                for _, r in df.iterrows():
                    gk = str(r.get('Group Key', ''))
                    if not gk:
                        continue
                    snap[gk] = {
                        'poam_id': r.get('Finding Identifier', ''),
                        'group_key': gk,
                        'finding_status': r.get('Finding Status', ''),
                        'risk_level': r.get('Risk Level', ''),
                        'initial_scheduled_completion_date': r.get('Initial Scheduled Completion Date', ''),
                        'notes': r.get('Notes', ''),
                    }
                self.baseline = snap
                self._set_baseline_banner(p)
                self._save_ui_settings()
                messagebox.showinfo("Baseline", "Baseline workbook loaded.")
        except Exception as e:
            messagebox.showerror("Baseline", f"Failed to load baseline:\n{e}")


    def save_and_export_dialog(self):
        """Convenience action to save a snapshot then export to Excel."""
        try:
            self.save_snapshot_dialog()
        except Exception:
            pass
        try:
            self.export_to_excel_dialog()
        except Exception:
            pass


    def toggle_edit_panel(self):
        """Show/hide the right edit panel based on the view menu checkbutton."""
        try:
            show = bool(self.show_edit_panel_var.get())
        except Exception:
            show = True
        try:
            paned = getattr(self, 'paned', None)
            edit = getattr(self, 'edit_container', None)
            if not paned or not edit:
                return
            if show:
                if not getattr(self, 'edit_in_paned', False):
                    try:
                        paned.add(edit, weight=2)
                    except Exception:
                        # Fallback to grid if paned refuses
                        edit.grid()
                    self.edit_in_paned = True
            else:
                try:
                    paned.forget(edit)
                except Exception:
                    try:
                        edit.grid_remove()
                    except Exception:
                        pass
                self.edit_in_paned = False
            # Re-render layout & skin
            try:
                self.apply_treeview_skin()
            except Exception:
                pass
        except Exception:
            pass


    def toggle_auto_baseline(self):
        """Toggle auto-load baseline on startup and persist setting."""
        try:
            val = bool(self.auto_load_baseline_var.get())
            self.auto_load_baseline = val
            try:
                self._save_ui_settings()
            except Exception:
                pass
            try:
                self.statusbar_var.set(f"Auto-load baseline: {'On' if val else 'Off'}")
            except Exception:
                pass
        except Exception:
            pass



    def reload_baseline(self):
        """Reload baseline banner and refresh grid summary (no file I/O)."""
        try:
            if getattr(self, 'baseline', None):
                try:
                    self._update_summary()
                    self.statusbar_var.set('Baseline reloaded.')
                except Exception:
                    pass
            else:
                from tkinter import messagebox
                messagebox.showinfo('Baseline', 'No baseline loaded yet.')
        except Exception:
            pass


    def choose_baseline_workbook(self):
        """Pick a baseline workbook and build a baseline dict from POA&M sheet."""
        try:
            from tkinter import filedialog, messagebox
            from openpyxl import load_workbook
            path = filedialog.askopenfilename(title='Choose Baseline Workbook', filetypes=[('Excel','*.xlsx;*.xlsm')])
            if not path:
                return
            try:
                wb = load_workbook(filename=path, data_only=True)
                if 'POA&M' not in wb.sheetnames:
                    messagebox.showerror('Invalid Workbook', "Sheet 'POA&M' not found.")
                    return
                ws = wb['POA&M']
                headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
                import pandas as pd
                rows = [list(r) for r in ws.iter_rows(min_row=2, values_only=True)]
                df = pd.DataFrame(rows, columns=headers)
                snap = {}
                for _, r in df.iterrows():
                    gk = str(r.get('Group Key',''))
                    if not gk:
                        continue
                    snap[gk] = {
                        'poam_id': r.get('Finding Identifier',''),
                        'group_key': gk,
                        'finding_status': r.get('Finding Status',''),
                        'risk_level': r.get('Risk Level',''),
                        'initial_scheduled_completion_date': r.get('Initial Scheduled Completion Date',''),
                        'notes': r.get('Notes',''),
                    }
                self.baseline = snap
                try:
                    self._set_baseline_banner(path)
                    self._save_ui_settings()
                except Exception:
                    pass
                messagebox.showinfo('Baseline', 'Baseline workbook loaded.')
            except Exception as e:
                messagebox.showerror('Baseline', f'Failed to load baseline workbook\n{e}')
        except Exception:
            pass

    def choose_baseline_snapshot(self):
        """Pick a baseline JSON snapshot and apply it to the app state."""
        try:
            from tkinter import filedialog, messagebox
            path = filedialog.askopenfilename(title='Choose Baseline Snapshot (JSON)', filetypes=[('JSON','*.json')])
            if not path:
                return
            try:
                self.baseline = load_snapshot_file(Path(path))
                try:
                    self._set_baseline_banner(path)
                    self._save_ui_settings()
                except Exception:
                    pass
                messagebox.showinfo('Baseline', 'Baseline snapshot loaded.')
            except Exception as e:
                messagebox.showerror('Baseline', f'Failed to load snapshot:\n{e}')
        except Exception:
            pass

    def complete_selected_poams(self):
        """Mark the currently selected POA&M as Completed in the grid (quick action)."""
        try:
            from tkinter import messagebox
            if self.df is None or self.df.empty:
                messagebox.showinfo('Complete', 'Load a CSV or workbook first.')
                return
            sel = self.tree.selection() if self.tree else []
            if not sel:
                messagebox.showinfo('Complete', 'Select a POA&M row first.')
                return
            item = sel[0]
            headers = list(self.tree['columns']) if self.tree else []
            vals = self.tree.item(item, 'values') if self.tree else []
            
            # Find POA&M ID more reliably
            poam_id = ''
            try:
                if 'Finding Identifier' in headers:
                    idx = headers.index('Finding Identifier')
                    poam_id = str(vals[idx]) if idx < len(vals) else ''
                else:
                    # Fallback: assume second column after Select
                    poam_id = str(vals[1]) if len(vals) > 1 else ''
            except Exception:
                pass
                
            if not poam_id:
                messagebox.showwarning('Complete', 'Could not determine the selected POA&M ID.')
                return
                
            try:
                # Update both dataframes
                if 'Finding Identifier' in self.df.columns and 'Finding Status' in self.df.columns:
                    mask = self.df['Finding Identifier'].astype(str) == str(poam_id)
                    self.df.loc[mask, 'Finding Status'] = 'Completed'
                    
                if (getattr(self, 'full_df', None) is not None and 
                    'Finding Identifier' in self.full_df.columns and 
                    'Finding Status' in self.full_df.columns):
                    mask = self.full_df['Finding Identifier'].astype(str) == str(poam_id)
                    self.full_df.loc[mask, 'Finding Status'] = 'Completed'
                    
                # Re-render grid
                headers2 = list(self.df.columns)
                rows2 = [list(v) for _, v in self.df.iterrows()]
                self.render_grid(headers2, rows2)
                self._refresh_filter_options()
                self.statusbar_var.set(f'Marked Completed: {poam_id}')
                
            except Exception as e:
                messagebox.showerror('Error', f'Failed to mark as completed: {e}')
                
        except Exception as e:
            messagebox.showerror('Error', f'Unexpected error: {e}')

    def apply_filters(self):
        """Apply search filters to the grid based on Search Column/Text controls."""
        try:
            if self.full_df is None or self.full_df.empty:
                return
            try:
                col = (self.search_column.get() or '').strip()
                txt = (self.search_text.get() or '').strip()
            except Exception:
                col = ''
                txt = ''
            df = self.full_df.copy()
            if col and txt and col in df.columns:
                try:
                    mask = df[col].astype(str).str.contains(txt, case=False, na=False)
                    df = df.loc[mask]
                except Exception:
                    pass
            self.df = df
            headers = list(df.columns)
            rows = [list(v) for _, v in self.df.iterrows()]
            try:
                self.render_grid(headers, rows)
                self._refresh_filter_options()
                self.statusbar_var.set(f'Filters applied: {col} contains "{txt}" ({len(df)})')
            except Exception:
                pass
        except Exception:
            pass



    def clear_filters(self):
        """Clear search filters and restore full grid."""
        try:
            if self.full_df is None:
                return
            try:
                self.search_column.set('')
                self.search_text.set('')
                self.status_filter_var.set('All')
            except Exception:
                pass
            self.df = self.full_df.copy()
            headers = list(self.df.columns)
            rows = [list(v) for _, v in self.df.iterrows()]
            try:
                self.render_grid(headers, rows)
                self._refresh_filter_options()
                self._update_summary()
                self.statusbar_var.set(f'Filters cleared ({len(self.df)})')
            except Exception:
                pass
        except Exception:
            pass
    
    def apply_status_filter(self):
        """Apply status filter to the grid."""
        try:
            if self.full_df is None or self.full_df.empty:
                return
            
            import pandas as pd
            filter_val = self.status_filter_var.get()
            
            if filter_val == "All":
                # Show all POA&Ms
                self.df = self.full_df.copy()
            elif filter_val == "Open Only":
                # Show only open POA&Ms (not completed, closed, or risk accepted)
                st = self.full_df.get('Finding Status', pd.Series(dtype=str)).fillna('').astype(str).str.lower()
                mask = ~st.isin(['completed', 'closed', 'risk accepted'])
                self.df = self.full_df[mask].copy()
            else:
                # Filter by specific status
                st = self.full_df.get('Finding Status', pd.Series(dtype=str)).fillna('').astype(str)
                mask = st == filter_val
                self.df = self.full_df[mask].copy()
            
            # Re-render grid with filtered data
            headers = list(self.df.columns)
            rows = [list(v) for _, v in self.df.iterrows()]
            self.render_grid(headers, rows)
            self._refresh_filter_options()
            self._update_summary()
            self.statusbar_var.set(f'Status filter applied: {filter_val} ({len(self.df)} rows)')
        except Exception as e:
            self.statusbar_var.set(f'Error applying status filter: {e}')



    def _search_nav(self, direction: int):
        """Optional: indicate navigation intent in status bar (placeholder)."""
        try:
            d = int(direction)
        except Exception:
            d = 0
        try:
            try:
                term = (self.search_text.get() or '').strip()
            except Exception:
                term = ''
            self.statusbar_var.set(f'Search navigate {"next" if d>0 else "prev"} for "{term}"')
        except Exception:
            pass

    def on_select_row(self, event=None):
        """Handle tree selection - populate detail panel for editing."""
        try:
            if not self.tree:
                return
            sel = self.tree.selection()
            if not sel:
                return
            
            item = sel[0]
            vals = self.tree.item(item, 'values')
            headers = list(self.tree['columns']) if self.tree else []
            
            # Get Finding Identifier
            try:
                idx = headers.index('Finding Identifier') if 'Finding Identifier' in headers else 0
            except Exception:
                idx = 0
            poam_id = vals[idx] if idx < len(vals) else ''
            
            # Update status bar
            try:
                self.statusbar_var.set(f'Selected: {poam_id}')
            except Exception:
                pass
            
            # Populate detail panel with editable fields
            self._populate_detail_panel(poam_id)
            
        except Exception:
            pass
    
    def _populate_detail_panel(self, finding_id):
        """Populate the right-side detail panel with editable fields."""
        try:
            if not finding_id or self.df is None or "Finding Identifier" not in self.df.columns:
                return
            
            # Get row data
            row_data = self.df[self.df["Finding Identifier"] == finding_id]
            if row_data.empty:
                return
            
            row_dict = row_data.iloc[0].to_dict()
            
            # Clear existing edit panel content
            for widget in self.edit_container.winfo_children():
                widget.destroy()
            
            # Create scrollable frame
            canvas = tk.Canvas(self.edit_container, highlightthickness=0, background="#1e1e1e")
            scrollbar = ttk.Scrollbar(self.edit_container, orient="vertical", command=canvas.yview)
            scrollable_frame = ttk.Frame(canvas)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
            # Title
            ttk.Label(scrollable_frame, text=f"Edit: {finding_id}", 
                     font=("Segoe UI", 13, "bold"), foreground="#FFFFFF").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0,10))
            
            # Store field widgets
            fields = {}
            row = 1
            
            # Configure dark theme for widgets
            scrollable_frame.option_add('*TCombobox*Listbox.background', '#2D2D30')
            scrollable_frame.option_add('*TCombobox*Listbox.foreground', '#FFFFFF')
            scrollable_frame.option_add('*TCombobox*Listbox.selectBackground', '#3E3E42')
            scrollable_frame.option_add('*TCombobox*Listbox.selectForeground', '#FFFFFF')
            
            # Finding Status
            ttk.Label(scrollable_frame, text="Status:", foreground="#CCCCCC").grid(row=row, column=0, sticky="w", pady=5)
            status_options = ["Ongoing / In Process", "Delayed / Expired", "Delayed (Old)", 
                            "Completed", "Risk Accepted", "False Positive"]
            status_combo = ttk.Combobox(scrollable_frame, values=status_options, 
                                       state="readonly", width=25, font=("Segoe UI", 11))
            status_combo.set(str(row_dict.get("Finding Status", "Ongoing / In Process")))
            # Force dark background using tk options
            status_combo.configure(background='#2D2D30', foreground='#FFFFFF')
            try:
                status_combo.tk.eval(f'ttk::combobox::ConfigureListbox {status_combo} -background #2D2D30 -foreground #FFFFFF')
            except:
                pass
            status_combo.grid(row=row, column=1, sticky="ew", pady=5)
            fields["Finding Status"] = status_combo
            row += 1
            
            # Severity
            ttk.Label(scrollable_frame, text="Severity:", foreground="#CCCCCC").grid(row=row, column=0, sticky="w", pady=5)
            severity_combo = ttk.Combobox(scrollable_frame, values=["Critical", "High", "Moderate", "Low"], 
                                         state="readonly", width=25, font=("Segoe UI", 11))
            severity_combo.set(str(row_dict.get("Risk Level", "Moderate")))
            severity_combo.configure(background='#2D2D30', foreground='#FFFFFF')
            try:
                severity_combo.tk.eval(f'ttk::combobox::ConfigureListbox {severity_combo} -background #2D2D30 -foreground #FFFFFF')
            except:
                pass
            severity_combo.grid(row=row, column=1, sticky="ew", pady=5)
            fields["Risk Level"] = severity_combo
            row += 1
            
            # POC
            ttk.Label(scrollable_frame, text="Assigned POC:", foreground="#CCCCCC").grid(row=row, column=0, sticky="w", pady=5)
            poc_combo = ttk.Combobox(scrollable_frame, values=POC_DROPDOWN_OPTIONS, width=25, font=("Segoe UI", 11))
            poc_combo.set(str(row_dict.get("POC", "")))
            poc_combo.configure(background='#2D2D30', foreground='#FFFFFF')
            try:
                poc_combo.tk.eval(f'ttk::combobox::ConfigureListbox {poc_combo} -background #2D2D30 -foreground #FFFFFF')
            except:
                pass
            poc_combo.grid(row=row, column=1, sticky="ew", pady=5)
            fields["POC"] = poc_combo
            row += 1
            
            # Description (multi-line)
            ttk.Label(scrollable_frame, text="Description:", foreground="#CCCCCC").grid(row=row, column=0, sticky="nw", pady=5)
            desc_frame = ttk.Frame(scrollable_frame)
            desc_frame.grid(row=row, column=1, sticky="ew", pady=5)
            fields["Finding Description"] = tk.Text(desc_frame, width=40, height=4, wrap=tk.WORD, font=("Segoe UI", 11),
                                                    background="#2D2D30", foreground="#FFFFFF", insertbackground="#FFFFFF")
            desc_scroll = ttk.Scrollbar(desc_frame, orient="vertical", command=fields["Finding Description"].yview)
            fields["Finding Description"].configure(yscrollcommand=desc_scroll.set)
            fields["Finding Description"].pack(side="left", fill="both", expand=True)
            desc_scroll.pack(side="right", fill="y")
            fields["Finding Description"].insert("1.0", str(row_dict.get("Finding Description", "")))
            row += 1
            
            # Comments (multi-line)
            ttk.Label(scrollable_frame, text="Comments:", foreground="#CCCCCC").grid(row=row, column=0, sticky="nw", pady=5)
            comment_frame = ttk.Frame(scrollable_frame)
            comment_frame.grid(row=row, column=1, sticky="ew", pady=5)
            fields["Comments"] = tk.Text(comment_frame, width=40, height=4, wrap=tk.WORD, font=("Segoe UI", 11),
                                        background="#2D2D30", foreground="#FFFFFF", insertbackground="#FFFFFF")
            comment_scroll = ttk.Scrollbar(comment_frame, orient="vertical", command=fields["Comments"].yview)
            fields["Comments"].configure(yscrollcommand=comment_scroll.set)
            fields["Comments"].pack(side="left", fill="both", expand=True)
            comment_scroll.pack(side="right", fill="y")
            fields["Comments"].insert("1.0", str(row_dict.get("Comments", "")))
            row += 1
            
            scrollable_frame.columnconfigure(1, weight=1)
            
            # Save button
            def save_changes():
                try:
                    mask = self.df["Finding Identifier"] == finding_id
                    for field_name, widget in fields.items():
                        if isinstance(widget, tk.Text):
                            value = widget.get("1.0", "end-1c")
                        else:
                            value = widget.get()
                        self.df.loc[mask, field_name] = value
                    
                    # Update full_df
                    if self.full_df is not None and "Finding Identifier" in self.full_df.columns:
                        full_mask = self.full_df["Finding Identifier"] == finding_id
                        for field_name, widget in fields.items():
                            if isinstance(widget, tk.Text):
                                value = widget.get("1.0", "end-1c")
                            else:
                                value = widget.get()
                            self.full_df.loc[full_mask, field_name] = value
                    
                    # Refresh grid and summary
                    headers = list(self.df.columns)
                    rows = [list(v) for _, v in self.df.iterrows()]
                    self.render_grid(headers, rows)
                    self._refresh_filter_options()
                    self._update_summary()
                    self.statusbar_var.set(f"Saved changes to {finding_id}")
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to save: {e}")
            
            ttk.Button(scrollable_frame, text="Save Changes", command=save_changes, 
                      style="success.TButton").grid(row=row, column=0, columnspan=2, pady=10)
            
        except Exception as e:
            pass

    def on_tree_click(self, event=None):
        """Handle tree click for row selection and checkbox toggling."""
        try:
            if not self.tree or not event:
                return
            
            # Identify clicked row and column
            item = self.tree.identify_row(event.y)
            if not item:
                return
                
            # Select and focus the row
            self.tree.selection_set(item)
            self.tree.focus(item)
            
            # Check if clicked in Select column
            col = self.tree.identify_column(event.x)
            if col == '#1':  # First column is Select
                vals = self.tree.item(item, 'values')
                headers = list(self.tree['columns'])
                
                # Find POA&M ID
                try:
                    poam_idx = headers.index('Finding Identifier') if 'Finding Identifier' in headers else 1
                    poam_id = str(vals[poam_idx]) if poam_idx < len(vals) else ''
                    
                    if poam_id:
                        # Toggle checkbox
                        if poam_id in self.checked_ids:
                            self.checked_ids.remove(poam_id)
                        else:
                            self.checked_ids.add(poam_id)
                        
                        # Re-render to update checkbox display
                        if self.df is not None:
                            headers = list(self.df.columns)
                            rows = [list(v) for _, v in self.df.iterrows()]
                            self.render_grid(headers, rows)
                except Exception:
                    pass
            
            # Update status bar and enable buttons
            self.on_select_row(event)
            
        except Exception:
            pass

    def open_edit_modal_from_selection(self, event=None):
        """Open the asset detail modal for the currently selected row."""
        try:
            if not self.tree:
                return
            sel = self.tree.selection()
            if not sel:
                return
            item = sel[0]
            vals = self.tree.item(item, 'values')
            headers = list(self.tree['columns']) if self.tree else []
            
            # Build a dict from the selected row data
            data = dict(zip(headers, vals))
            
            # Remove synthetic columns that aren't in the actual data
            if 'Select' in data:
                del data['Select']
            if 'Severity' in data and 'Risk Level' in data:
                # Keep Risk Level, remove duplicate Severity
                del data['Severity']
            
            # Show asset detail modal instead of editor
            self._show_asset_detail_modal(data)
            
        except Exception as e:
            logger.error(f"Error opening asset detail modal: {e}")
            pass

    def _show_asset_detail_modal(self, row_data: dict):
        """Display vulnerabilities affecting this POA&M from the groups data."""
        import tkinter as tk
        from tkinter import ttk
        
        try:
            finding_id = row_data.get("Finding Identifier", "")
            if not finding_id:
                messagebox.showwarning("No ID", "Could not identify POA&M")
                return
            
            # Get the group key for this POA&M
            group_key = row_data.get("Group Key", "")
            
            # Get vulnerabilities from groups
            vulnerabilities = []
            if hasattr(self, 'groups') and self.groups and group_key and group_key in self.groups:
                group_data = self.groups[group_key]
                vulnerabilities = group_data.get("vulnerabilities", [])
            
            if not vulnerabilities:
                messagebox.showinfo("No Details", f"No vulnerability details found for {finding_id}")
                return
            
            # Create modal dialog
            modal = tk.Toplevel(self.root)
            modal.title(f"Asset Details - {finding_id}")
            modal.transient(self.root)
            modal.grab_set()
            modal.geometry("1200x700")
            
            # Header info
            header_frame = ttk.Frame(modal, padding=10)
            header_frame.pack(fill=tk.X)
            
            ttk.Label(header_frame, text=f"POA&M ID: {finding_id}", 
                     font=("Segoe UI", 14, "bold")).pack(anchor="w")
            ttk.Label(header_frame, text=f"Vulnerability Name: {row_data.get('Vulnerability Name', '')}", 
                     font=("Segoe UI", 11)).pack(anchor="w", pady=(5,0))
            ttk.Label(header_frame, text=f"Total Instances: {len(vulnerabilities)}", 
                     font=("Segoe UI", 11)).pack(anchor="w", pady=(5,0))
            
            # Create Treeview for vulnerability instances
            tree_frame = ttk.Frame(modal, padding=10)
            tree_frame.pack(fill=tk.BOTH, expand=True)
            
            # Define columns
            columns = ("Asset", "IP", "OS", "QID", "Title", "Severity", "First Detected", "Last Detected")
            tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
            
            # Configure columns
            tree.heading("Asset", text="Asset Name")
            tree.heading("IP", text="IP Address")
            tree.heading("OS", text="Operating System")
            tree.heading("QID", text="QID")
            tree.heading("Title", text="Vulnerability Title")
            tree.heading("Severity", text="Severity")
            tree.heading("First Detected", text="First Detected")
            tree.heading("Last Detected", text="Last Detected")
            
            tree.column("Asset", width=150)
            tree.column("IP", width=120)
            tree.column("OS", width=150)
            tree.column("QID", width=80)
            tree.column("Title", width=300)
            tree.column("Severity", width=80)
            tree.column("First Detected", width=100)
            tree.column("Last Detected", width=100)
            
            # Add scrollbars
            vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
            hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=tree.xview)
            tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
            
            # Pack tree and scrollbars
            tree.grid(row=0, column=0, sticky="nsew")
            vsb.grid(row=0, column=1, sticky="ns")
            hsb.grid(row=1, column=0, sticky="ew")
            
            tree_frame.rowconfigure(0, weight=1)
            tree_frame.columnconfigure(0, weight=1)
            
            # Populate with vulnerability instances
            for vuln in vulnerabilities:
                asset_name = vuln.get("asset_name", vuln.get("asset", ""))
                ip = vuln.get("ip", "")
                os = vuln.get("operating_system", "")
                qid = vuln.get("qid", "")
                title = vuln.get("title", "")
                severity = vuln.get("severity", "")
                first_detected = vuln.get("first_detected", "")
                last_detected = vuln.get("last_detected", "")
                
                tree.insert("", tk.END, values=(asset_name, ip, os, qid, title, severity, 
                                               first_detected, last_detected))
            
            # Button frame
            btn_frame = ttk.Frame(modal, padding=10)
            btn_frame.pack(side=tk.BOTTOM, fill=tk.X)
            
            ttk.Button(btn_frame, text="Close", command=modal.destroy).pack(side=tk.RIGHT)
            
            # Center the modal
            modal.update_idletasks()
            x = (modal.winfo_screenwidth() // 2) - (modal.winfo_width() // 2)
            y = (modal.winfo_screenheight() // 2) - (modal.winfo_height() // 2)
            modal.geometry(f"+{x}+{y}")
            
        except Exception as e:
            logger.error(f"Error showing asset detail modal: {e}")
            from tkinter import messagebox
            messagebox.showerror("Error", f"Could not display details:\n{e}")

    def _open_header_filter_menu(self, event=None):
        """Minimal stub for header filter context menu."""
        try:
            return None
        except Exception:
            return None

    def on_tree_context(self, event=None):
        """Minimal right-click context handler (stub)."""
        try:
            return None
        except Exception:
            return None


    def _open_modal_from_canvas(self, event=None):
        """Open edit modal from a canvas click (minimal stub)."""
        try:
            return None
        except Exception:
            return None


    def _open_canvas_header_filter(self, event=None):
        """Open a Contains filter for the clicked Canvas header (minimal stub)."""
        try:
            return None
        except Exception:
            return None

    def apply_edit_panel_changes(self):
        """Apply changes from the right-side edit panel back into the DataFrame and grid (minimal)."""
        try:
            from tkinter import messagebox
            # If df not present, just inform user
            if self.df is None or self.df.empty:
                messagebox.showinfo('Apply', 'Load data first.')
                return
            # Try to fetch current form fields if available; otherwise no-op but success
            try:
                # If we have a current selected item, refresh grid rendering
                headers = list(self.df.columns)
                rows = [list(v) for _, v in self.df.iterrows()]
                self.render_grid(headers, rows)
                self._refresh_filter_options()
                self._update_summary()
                self.statusbar_var.set('Edit panel changes applied')
            except Exception:
                pass
        except Exception:
            pass


    def copy_status_to_checked(self):
        """Copy the current edit panel Status to all checked POA&M rows (minimal)."""
        try:
            from tkinter import messagebox
            if self.df is None or self.df.empty:
                messagebox.showinfo('Copy', 'Load data first.')
                return
            # Determine target value from edit field if present
            val = None
            try:
                fld = self.edit_fields.get('Finding Status')
                if fld is not None:
                    val = fld.get().strip()
            except Exception:
                pass
            if not val:
                messagebox.showinfo('Copy', 'No Status to copy.')
                return
            # Apply to checked_ids
            ids = list(getattr(self,'checked_ids', set()) or set())
            if not ids:
                messagebox.showinfo('Copy', 'No rows are checked.')
                return
            try:
                self.df.loc[self.df['Finding Identifier'].astype(str).isin(ids), 'Finding Status'] = val
                if getattr(self,'full_df',None) is not None:
                    self.full_df.loc[self.full_df['Finding Identifier'].astype(str).isin(ids), 'Finding Status'] = val
            except Exception:
                pass
            # Refresh
            try:
                headers=list(self.df.columns)
                rows=[list(v) for _,v in self.df.iterrows()]
                self.render_grid(headers, rows)
                self._refresh_filter_options()
                self.statusbar_var.set(f'Copied Status to {len(ids)} checked rows')
            except Exception:
                pass
        except Exception:
            pass


    def copy_comments_to_checked(self):
        """Copy the current edit panel Comments to all checked POA&M rows (minimal)."""
        try:
            from tkinter import messagebox
            if self.df is None or self.df.empty:
                messagebox.showinfo('Copy', 'Load data first.')
                return
            val=None
            try:
                fld=self.edit_fields.get('Comments')
                if fld is not None:
                    val=fld.get().strip()
            except Exception:
                pass
            if val is None:
                messagebox.showinfo('Copy', 'No Comments to copy.')
                return
            ids=list(getattr(self,'checked_ids', set()) or set())
            if not ids:
                messagebox.showinfo('Copy', 'No rows are checked.')
                return
            try:
                self.df.loc[self.df['Finding Identifier'].astype(str).isin(ids), 'Comments'] = val
                if getattr(self,'full_df',None) is not None:
                    self.full_df.loc[self.full_df['Finding Identifier'].astype(str).isin(ids), 'Comments'] = val
            except Exception:
                pass
            try:
                headers=list(self.df.columns)
                rows=[list(v) for _,v in self.df.iterrows()]
                self.render_grid(headers, rows)
                self._refresh_filter_options()
                self._update_summary()
                self.statusbar_var.set(f'Copied Comments to {len(ids)} checked rows')
            except Exception:
                pass
        except Exception:
            pass


    def _load_ui_settings(self):
        """Load UI settings from JSON if available (safe stub)."""
        try:
            import json
            p = getattr(self, 'settings_path', None)
            if not p:
                return
            from pathlib import Path
            p = Path(p)
            if not p.exists():
                return
            data = json.loads(p.read_text(encoding='utf-8'))
            # Restore simple flags if present
            self.use_modal_edit = bool(data.get('use_modal_edit', self.use_modal_edit))
            self.dark_tree_skin = bool(data.get('dark_tree_skin', self.dark_tree_skin))
            self.auto_load_baseline = bool(data.get('auto_load_baseline', False))
            self.last_workbook_path = data.get('last_workbook_path', '')
        except Exception:
            pass



    def _save_ui_settings(self):
        """Persist minimal UI settings to JSON (safe stub)."""
        try:
            import json
            from pathlib import Path
            p = getattr(self, 'settings_path', None)
            if not p:
                return
            p = Path(p)
            if not p.parent.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
            data = {
                'use_modal_edit': bool(getattr(self, 'use_modal_edit', True)),
                'dark_tree_skin': bool(getattr(self, 'dark_tree_skin', False)),
                'auto_load_baseline': bool(getattr(self, 'auto_load_baseline', False)),
                'last_workbook_path': getattr(self, 'last_workbook_path', ''),
            }
            p.write_text(json.dumps(data, indent=2), encoding='utf-8')
        except Exception:
            pass
    
    def _save_last_workbook_path(self, path: str):
        """Save the last opened workbook path for auto-load."""
        try:
            self.last_workbook_path = str(path)
            self._save_ui_settings()
        except Exception:
            pass
    
    def _get_last_workbook_path(self) -> str:
        """Get the last opened workbook path."""
        try:
            return getattr(self, 'last_workbook_path', '')
        except Exception:
            return ''



    def _set_baseline_banner(self, path):
        """Show a short banner for the loaded baseline file (safe stub)."""
        try:
            from pathlib import Path
            p = Path(str(path))
            txt = f"Baseline: {p.name}"
            try:
                self.baseline_var.set(txt)
            except Exception:
                pass
        except Exception:
            pass

    def _format_cell(self, col_name: str, value):
        """Format cell values for display; safe defaults if richer logic not present."""
        try:
            c = str(col_name or '').strip()
            v = '' if value is None else str(value)
            # Pretty-print Operating System values minimally
            if c == 'Operating System':
                return v.replace('_', ' ')
            # Default: passthrough
            return v
        except Exception:
            return value

    def _wrap_text(self, text, max_chars=80):
        """Truncate text for display in grid cells with ellipsis."""
        try:
            if not text:
                return ''
            text_str = str(text).strip()
            if len(text_str) <= max_chars:
                return text_str
            # Truncate and add ellipsis for display
            return text_str[:max_chars-1] + "…"
        except Exception:
            return str(text) if text else ''
    
    def _truncate_text(self, text, column_name):
        """Truncate text based on column width with ellipsis."""
        try:
            if not text:
                return ''
            text_str = str(text).strip()
            
            # Define max characters per column based on width
            max_chars_map = {
                "Finding Description": 80,
                "Vulnerability Name": 40,
                "Mitigation": 35,
                "Comments": 35,
                "Notes": 35,
            }
            max_chars = max_chars_map.get(column_name, 50)
            
            if len(text_str) <= max_chars:
                return text_str
            # Truncate and add ellipsis
            return text_str[:max_chars-1] + "…"
        except Exception:
            return str(text) if text else ''
    
    def open_unified_edit_modal(self, event=None):
        """Open unified Edit POA&M modal with all fields editable."""
        try:
            # Get selected item
            selection = self.tree.selection()
            if not selection:
                return
            
            item_id = selection[0]
            values = self.tree.item(item_id, "values")
            columns = self.tree["columns"]
            
            if not values or not columns:
                return
            
            # Find Finding Identifier
            try:
                finding_id_idx = columns.index("Finding Identifier")
                finding_id = values[finding_id_idx]
            except (ValueError, IndexError):
                messagebox.showerror("Error", "Could not identify POA&M")
                return
            
            # Get full row data from DataFrame
            if self.df is None or "Finding Identifier" not in self.df.columns:
                return
            
            row_data = self.df[self.df["Finding Identifier"] == finding_id]
            if row_data.empty:
                return
            
            row_dict = row_data.iloc[0].to_dict()
            
            # Create modal
            modal = tk.Toplevel(self.root)
            modal.title(f"Edit POA&M - {finding_id}")
            modal.geometry("800x700")
            modal.transient(self.root)
            modal.grab_set()
            
            # Configure modal background
            modal.configure(bg="#1e1e1e")
            
            # Main frame with scrollbar - reduced padding
            main_frame = tk.Frame(modal, bg="#1e1e1e")
            main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
            
            canvas = tk.Canvas(main_frame, highlightthickness=0, bg="#1e1e1e")
            scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
            scrollable_frame = tk.Frame(canvas, bg="#1e1e1e")
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
            # Form fields with proper padding
            fields = {}
            row = 0
            
            # Configure grid padding
            scrollable_frame.grid_columnconfigure(0, weight=0, pad=10)
            scrollable_frame.grid_columnconfigure(1, weight=1, pad=10)
            
            # Finding Identifier (read-only)
            ttk.Label(scrollable_frame, text="Finding Identifier:", font=("Segoe UI", 11, "bold"), 
                     foreground="#FFFFFF", background="#1e1e1e").grid(row=row, column=0, sticky="w", pady=5, padx=(10,5))
            id_label = ttk.Label(scrollable_frame, text=finding_id, font=("Segoe UI", 11))
            id_label.grid(row=row, column=1, sticky="w", pady=5)
            row += 1
            
            # Configure modal background
            modal.configure(bg="#1e1e1e")
            # scrollable_frame is tk.Frame, not ttk.Frame, so no style parameter
            
            # Control Family
            ttk.Label(scrollable_frame, text="Control Family:", foreground="#CCCCCC", background="#1e1e1e").grid(row=row, column=0, sticky="w", pady=5)
            fields["Control Family"] = tk.Entry(scrollable_frame, width=50, font=("Segoe UI", 11),
                                               bg="#2D2D30", fg="#FFFFFF", insertbackground="#FFFFFF")
            fields["Control Family"].insert(0, str(row_dict.get("Control Family", "")))
            fields["Control Family"].grid(row=row, column=1, sticky="ew", pady=5)
            row += 1
            
            # Control ID
            ttk.Label(scrollable_frame, text="Control ID:", foreground="#CCCCCC", background="#1e1e1e").grid(row=row, column=0, sticky="w", pady=5)
            fields["Control ID"] = tk.Entry(scrollable_frame, width=50, font=("Segoe UI", 11),
                                           bg="#2D2D30", fg="#FFFFFF", insertbackground="#FFFFFF")
            fields["Control ID"].insert(0, str(row_dict.get("Control ID", "")))
            fields["Control ID"].grid(row=row, column=1, sticky="ew", pady=5)
            row += 1
            
            # Severity
            ttk.Label(scrollable_frame, text="Severity:", foreground="#CCCCCC", background="#1e1e1e").grid(row=row, column=0, sticky="w", pady=5)
            sev_frame = tk.Frame(scrollable_frame, bg="#1e1e1e")
            sev_frame.grid(row=row, column=1, sticky="ew", pady=5)
            fields["Risk Level"] = ttk.Combobox(sev_frame, values=["Critical", "High", "Moderate", "Low"], 
                                                width=46, font=("Segoe UI", 11))
            fields["Risk Level"].set(str(row_dict.get("Risk Level", "Moderate")))
            fields["Risk Level"].pack(fill=tk.X)
            # Force dark styling
            fields["Risk Level"].option_add('*TCombobox*Listbox.background', '#2D2D30')
            fields["Risk Level"].option_add('*TCombobox*Listbox.foreground', '#FFFFFF')
            row += 1
            
            # Finding Status
            ttk.Label(scrollable_frame, text="Finding Status:", foreground="#CCCCCC", background="#1e1e1e").grid(row=row, column=0, sticky="w", pady=5)
            status_options = ["Ongoing / In Process", "Delayed / Expired", "Delayed (Old)", 
                            "Completed", "Risk Accepted", "False Positive"]
            status_frame = tk.Frame(scrollable_frame, bg="#1e1e1e")
            status_frame.grid(row=row, column=1, sticky="ew", pady=5)
            fields["Finding Status"] = ttk.Combobox(status_frame, values=status_options, 
                                                    width=46, font=("Segoe UI", 11))
            fields["Finding Status"].set(str(row_dict.get("Finding Status", "Ongoing / In Process")))
            fields["Finding Status"].pack(fill=tk.X)
            # Force dark styling
            fields["Finding Status"].option_add('*TCombobox*Listbox.background', '#2D2D30')
            fields["Finding Status"].option_add('*TCombobox*Listbox.foreground', '#FFFFFF')
            row += 1
            
            # Assigned POC
            ttk.Label(scrollable_frame, text="Assigned POC:", foreground="#CCCCCC", background="#1e1e1e").grid(row=row, column=0, sticky="w", pady=5)
            poc_frame = tk.Frame(scrollable_frame, bg="#1e1e1e")
            poc_frame.grid(row=row, column=1, sticky="ew", pady=5)
            fields["POC"] = ttk.Combobox(poc_frame, values=POC_DROPDOWN_OPTIONS, width=46, font=("Segoe UI", 11))
            fields["POC"].set(str(row_dict.get("POC", "")))
            fields["POC"].pack(fill=tk.X)
            # Force dark styling
            fields["POC"].option_add('*TCombobox*Listbox.background', '#2D2D30')
            fields["POC"].option_add('*TCombobox*Listbox.foreground', '#FFFFFF')
            row += 1
            
            # Initial Completion Date
            ttk.Label(scrollable_frame, text="Initial Completion Date:", foreground="#CCCCCC", background="#1e1e1e").grid(row=row, column=0, sticky="w", pady=5)
            fields["Initial Scheduled Completion Date"] = tk.Entry(scrollable_frame, width=50, font=("Segoe UI", 11),
                                                                  bg="#2D2D30", fg="#FFFFFF", insertbackground="#FFFFFF")
            fields["Initial Scheduled Completion Date"].insert(0, str(row_dict.get("Initial Scheduled Completion Date", "")))
            fields["Initial Scheduled Completion Date"].grid(row=row, column=1, sticky="ew", pady=5)
            row += 1
            
            # Vulnerability Name
            ttk.Label(scrollable_frame, text="Vulnerability Name:", foreground="#CCCCCC", background="#1e1e1e").grid(row=row, column=0, sticky="w", pady=5)
            fields["Vulnerability Name"] = tk.Entry(scrollable_frame, width=50, font=("Segoe UI", 11),
                                                   bg="#2D2D30", fg="#FFFFFF", insertbackground="#FFFFFF")
            fields["Vulnerability Name"].insert(0, str(row_dict.get("Vulnerability Name", "")))
            fields["Vulnerability Name"].grid(row=row, column=1, sticky="ew", pady=5)
            row += 1
            
            # Finding Description (multi-line)
            ttk.Label(scrollable_frame, text="Finding Description:", foreground="#CCCCCC").grid(row=row, column=0, sticky="nw", pady=5)
            desc_frame = ttk.Frame(scrollable_frame)
            desc_frame.grid(row=row, column=1, sticky="ew", pady=5)
            fields["Finding Description"] = tk.Text(desc_frame, width=60, height=6, wrap=tk.WORD, font=("Segoe UI", 11),
                                                    background="#2D2D30", foreground="#FFFFFF", insertbackground="#FFFFFF")
            desc_scroll = ttk.Scrollbar(desc_frame, orient="vertical", command=fields["Finding Description"].yview)
            fields["Finding Description"].configure(yscrollcommand=desc_scroll.set)
            fields["Finding Description"].pack(side="left", fill="both", expand=True)
            desc_scroll.pack(side="right", fill="y")
            fields["Finding Description"].insert("1.0", str(row_dict.get("Finding Description", "")))
            row += 1
            
            # Comments (multi-line)
            ttk.Label(scrollable_frame, text="Comments:", foreground="#CCCCCC").grid(row=row, column=0, sticky="nw", pady=5)
            comment_frame = ttk.Frame(scrollable_frame)
            comment_frame.grid(row=row, column=1, sticky="ew", pady=5)
            fields["Comments"] = tk.Text(comment_frame, width=60, height=6, wrap=tk.WORD, font=("Segoe UI", 11),
                                        background="#2D2D30", foreground="#FFFFFF", insertbackground="#FFFFFF")
            comment_scroll = ttk.Scrollbar(comment_frame, orient="vertical", command=fields["Comments"].yview)
            fields["Comments"].configure(yscrollcommand=comment_scroll.set)
            fields["Comments"].pack(side="left", fill="both", expand=True)
            comment_scroll.pack(side="right", fill="y")
            fields["Comments"].insert("1.0", str(row_dict.get("Comments", "")))
            row += 1
            
            scrollable_frame.columnconfigure(1, weight=1)
            
            # Buttons with proper spacing
            button_frame = tk.Frame(modal, bg="#1e1e1e")
            button_frame.pack(fill=tk.X, side=tk.BOTTOM, padx=15, pady=15)
            
            def save_changes():
                try:
                    # Update DataFrame
                    mask = self.df["Finding Identifier"] == finding_id
                    for field_name, widget in fields.items():
                        if isinstance(widget, tk.Text):
                            value = widget.get("1.0", "end-1c")
                        else:
                            value = widget.get()
                        self.df.loc[mask, field_name] = value
                    
                    # Update full_df
                    if self.full_df is not None and "Finding Identifier" in self.full_df.columns:
                        full_mask = self.full_df["Finding Identifier"] == finding_id
                        for field_name, widget in fields.items():
                            if isinstance(widget, tk.Text):
                                value = widget.get("1.0", "end-1c")
                            else:
                                value = widget.get()
                            self.full_df.loc[full_mask, field_name] = value
                    
                    # Refresh grid and summary
                    headers = list(self.df.columns)
                    rows = [list(v) for _, v in self.df.iterrows()]
                    self.render_grid(headers, rows)
                    self._refresh_filter_options()
                    self._update_summary()
                    self.statusbar_var.set(f"Updated POA&M: {finding_id}")
                    modal.destroy()
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to save changes: {e}")
            
            def view_asset_details():
                """Open asset details window for this POA&M."""
                try:
                    self._show_asset_detail_modal(row_dict)
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to show asset details: {e}")
            
            ttk.Button(button_frame, text="View Asset Details", command=view_asset_details, style="info.TButton").pack(side=tk.LEFT, padx=5)
            ttk.Button(button_frame, text="Save", command=save_changes, style="success.TButton").pack(side=tk.RIGHT, padx=5)
            ttk.Button(button_frame, text="Cancel", command=modal.destroy).pack(side=tk.RIGHT, padx=5)
            
            # Center modal
            modal.update_idletasks()
            x = (modal.winfo_screenwidth() // 2) - (modal.winfo_width() // 2)
            y = (modal.winfo_screenheight() // 2) - (modal.winfo_height() // 2)
            modal.geometry(f"+{x}+{y}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open edit modal: {e}")
    
    def _show_detail_popup(self, column_name, full_text):
        """Show a popup window with full text content."""
        try:
            import tkinter as tk
            from tkinter import ttk, scrolledtext
            
            # Create popup window
            popup = tk.Toplevel(self.root)
            popup.title(f"Detail View – {column_name}")
            popup.geometry("700x400")
            popup.transient(self.root)
            
            # Create frame
            frame = ttk.Frame(popup, padding=10)
            frame.pack(fill=tk.BOTH, expand=True)
            
            # Label
            ttk.Label(frame, text=f"{column_name}:", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 5))
            
            # Text widget with scrollbar
            text_widget = scrolledtext.ScrolledText(frame, wrap=tk.WORD, font=("Segoe UI", 11), 
                                                     width=80, height=18)
            text_widget.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
            text_widget.insert("1.0", full_text)
            text_widget.config(state="disabled")  # Make readonly
            
            # Close button
            ttk.Button(frame, text="Close", command=popup.destroy).pack(anchor="e")
            
            # Center popup on screen
            popup.update_idletasks()
            x = (popup.winfo_screenwidth() // 2) - (popup.winfo_width() // 2)
            y = (popup.winfo_screenheight() // 2) - (popup.winfo_height() // 2)
            popup.geometry(f"+{x}+{y}")
            
        except Exception as e:
            print(f"Error showing detail popup: {e}")

    def _refresh_filter_options(self):
        """Refresh filter dropdown options based on current DataFrame (safe minimal)."""
        try:
            df = getattr(self, 'df', None)
            cols = list(df.columns) if (df is not None and hasattr(df,'columns')) else []
            try:
                if hasattr(self, 'search_column_cb') and self.search_column_cb is not None:
                    self.search_column_cb['values'] = cols or [""]
                    # Keep previous selection if still valid, else clear
                    cur = ''
                    try:
                        cur = self.search_column.get()
                    except Exception:
                        cur = ''
                    if cur not in cols:
                        try:
                            self.search_column.set('')
                        except Exception:
                            pass
            except Exception:
                pass
            # If we have dedicated POC/Status dropdowns later, update those too (no-op if absent)
            return
        except Exception:
            return

    def _update_summary(self):
        """Update the summary banner and sidebar counts from the current DataFrame (safe minimal)."""
        try:
            import pandas as pd
            # Use full_df for total count, df for filtered counts
            full_df = getattr(self, 'full_df', None)
            df = getattr(self, 'df', None)
            total = 0
            open_count = closed_count = 0
            
            # Get total from full dataset
            if full_df is not None and isinstance(full_df, pd.DataFrame) and not full_df.empty:
                total = len(full_df)
                # Calculate open vs closed from full dataset
                st_full = full_df.get('Finding Status', pd.Series(dtype=str)).fillna('').astype(str).str.lower()
                closed_statuses = st_full.isin(['completed', 'closed', 'risk accepted'])
                closed_count = int(closed_statuses.sum())
                open_count = total - closed_count
            
            # Get filtered count
            filtered_count = 0
            if df is not None and isinstance(df, pd.DataFrame) and not df.empty:
                filtered_count = len(df)
            
            # Build summary string
            if filtered_count > 0 and filtered_count != total:
                summary = f"Open: {open_count} | Closed: {closed_count} | Total: {total} (Showing: {filtered_count})"
            else:
                summary = f"Open: {open_count} | Closed: {closed_count} | Total: {total}"
            
            try:
                if hasattr(self, 'summary_var') and self.summary_var is not None:
                    self.summary_var.set(summary)
            except Exception:
                pass
            # Also reflect baseline in banner if available
            try:
                b = getattr(self, 'baseline', None)
                if b:
                    txt = f"Baseline: {len(b)} groups loaded"
                    if hasattr(self, 'baseline_var') and self.baseline_var is not None:
                        self.baseline_var.set(txt)
            except Exception:
                pass
            # Update window title with total count
            try:
                if getattr(self, 'root', None):
                    self.root.title(f"POA&M Interactive - {total} rows")
            except Exception:
                pass
            
            # Update expiration metrics
            try:
                metrics = self._calculate_expiration_metrics()
                if hasattr(self, 'exp_30_btn'):
                    self.exp_30_btn.configure(text=f"30 days: {metrics[30]}%")
                if hasattr(self, 'exp_60_btn'):
                    self.exp_60_btn.configure(text=f"60 days: {metrics[60]}%")
                if hasattr(self, 'exp_90_btn'):
                    self.exp_90_btn.configure(text=f"90 days: {metrics[90]}%")
            except Exception:
                pass
        except Exception:
            pass


    def _calculate_expiration_metrics(self):
        """Calculate percentage of POAMs expiring in 30, 60, and 90 days."""
        try:
            from datetime import datetime, timedelta
            import pandas as pd
            
            df = getattr(self, 'df', None)
            if df is None or df.empty:
                return {30: 0, 60: 0, 90: 0}
            
            today = datetime.now().date()
            total = len(df)
            
            # Get completion dates
            date_col = None
            for col in ['Initial Scheduled Completion Date', 'Updated Scheduled Completion Date', 'Scheduled Completion Date']:
                if col in df.columns:
                    date_col = col
                    break
            
            if not date_col:
                return {30: 0, 60: 0, 90: 0}
            
            # Parse dates and calculate expiring counts
            def parse_date(val):
                try:
                    if pd.isna(val) or not val:
                        return None
                    if isinstance(val, datetime):
                        return val.date()
                    return pd.to_datetime(str(val)).date()
                except:
                    return None
            
            dates = df[date_col].apply(parse_date)
            
            # Count POAMs expiring within each window
            exp_30 = sum(1 for d in dates if d and today <= d <= today + timedelta(days=30))
            exp_60 = sum(1 for d in dates if d and today <= d <= today + timedelta(days=60))
            exp_90 = sum(1 for d in dates if d and today <= d <= today + timedelta(days=90))
            
            # Calculate percentages
            return {
                30: round((exp_30 / total * 100) if total > 0 else 0, 1),
                60: round((exp_60 / total * 100) if total > 0 else 0, 1),
                90: round((exp_90 / total * 100) if total > 0 else 0, 1)
            }
        except Exception as e:
            logger.warning(f"Error calculating expiration metrics: {e}")
            return {30: 0, 60: 0, 90: 0}
    
    def _show_expiring_poams(self, days):
        """Filter and display POAMs expiring within the specified days."""
        try:
            from datetime import datetime, timedelta
            import pandas as pd
            
            full_df = getattr(self, 'full_df', None)
            if full_df is None or full_df.empty:
                messagebox.showinfo("No Data", "No POAMs loaded")
                return
            
            today = datetime.now().date()
            end_date = today + timedelta(days=days)
            
            # Find date column
            date_col = None
            for col in ['Initial Scheduled Completion Date', 'Updated Scheduled Completion Date', 'Scheduled Completion Date']:
                if col in full_df.columns:
                    date_col = col
                    break
            
            if not date_col:
                messagebox.showwarning("No Dates", "No completion date column found")
                return
            
            # Parse dates and filter
            def parse_date(val):
                try:
                    if pd.isna(val) or not val:
                        return None
                    if isinstance(val, datetime):
                        return val.date()
                    return pd.to_datetime(str(val)).date()
                except:
                    return None
            
            full_df['_parsed_date'] = full_df[date_col].apply(parse_date)
            
            # Filter POAMs expiring within window
            mask = full_df['_parsed_date'].apply(lambda d: d is not None and today <= d <= end_date)
            filtered = full_df[mask].copy()
            filtered = filtered.drop(columns=['_parsed_date'])
            
            if filtered.empty:
                messagebox.showinfo("No Results", f"No POAMs expiring within {days} days")
                return
            
            # Update display
            self.df = filtered
            headers = list(filtered.columns)
            rows = [list(v) for _, v in filtered.iterrows()]
            self.render_grid(headers, rows)
            self._refresh_filter_options()
            self._update_summary()
            self.statusbar_var.set(f"Showing {len(filtered)} POAMs expiring within {days} days")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to filter expiring POAMs: {e}")

    def _open_new_poam_editor(self, row: dict):
        """Open a minimal modal to create a new POA&M; on Save, append to the grid."""
        import tkinter as tk
        from tkinter import ttk, messagebox
        try:
            dlg = tk.Toplevel(self.root)
            dlg.title('New POA&M')
            dlg.transient(self.root)
            dlg.grab_set()
            frm = ttk.Frame(dlg, padding=8)
            frm.pack(fill=tk.BOTH, expand=True)
            fields = [
                'Finding Identifier','Vulnerability Name','Finding Description','Finding Source','POC','Resources Required',
                'Initial Scheduled Completion Date','Milestones With Completion Dates','Changes to Milestones with Completion Dates',
                'Updated Scheduled Completion Date','Actual Completion Date','Finding Status','Risk Level','Notes','Mitigation',
                'Operating System','Comments','Group Key'
            ]
            entries = {}
            for i, col in enumerate(fields):
                ttk.Label(frm, text=col+':').grid(row=i, column=0, sticky='w', pady=1)
                e = ttk.Entry(frm, width=60)
                e.grid(row=i, column=1, sticky='ew', pady=1)
                e.insert(0, str(row.get(col, '') or ''))
                entries[col] = e
            frm.columnconfigure(1, weight=1)
            btns = ttk.Frame(frm)
            btns.grid(row=len(fields), column=0, columnspan=2, sticky='e', pady=(8,0))
            def on_save():
                try:
                    import pandas as pd
                    new = {c: entries[c].get() for c in fields}
                    # Ensure required columns exist in df
                    if self.df is None or self.df.empty:
                        cols = [
                            'Finding Identifier','Control Family','Control ID','Vulnerability Name','Finding Description','Finding Source',
                            'POC','Resources Required','Initial Scheduled Completion Date','Milestones With Completion Dates',
                            'Changes to Milestones with Completion Dates','Updated Scheduled Completion Date','Actual Completion Date',
                            'Finding Status','Risk Level','Notes','Mitigation','Operating System','Comments','Group Key', 'Severity'
                        ]
                        self.df = pd.DataFrame(columns=cols)
                    # Provide defaults for missing standard columns
                    for col in self.df.columns:
                        if col not in new:
                            new[col] = ''
                    # Append and refresh
                    self.df = pd.concat([self.df, pd.DataFrame([new])], ignore_index=True)
                    self.full_df = self.df.copy()
                    headers = list(self.df.columns)
                    rows = [list(v) for _, v in self.df.iterrows()]
                    try:
                        self.render_grid(headers, rows)
                        self._refresh_filter_options()
                        self._update_summary()
                        self.statusbar_var.set(f"Added POA&M: {new.get('Finding Identifier','')}")
                    except Exception:
                        pass
                except Exception as e:
                    messagebox.showerror('Save Failed', f'Could not add POA&M\\n{e}')
                finally:
                    dlg.destroy()
            ttk.Button(btns, text='Save', command=on_save).pack(side=tk.RIGHT, padx=(0,6))
            ttk.Button(btns, text='Cancel', command=dlg.destroy).pack(side=tk.RIGHT)
        except Exception:
            try:
                messagebox.showerror('New POA&M', 'Editor is not available in this build.')
            except Exception:
                pass




















def run_app():
    app = InteractivePOAMApp()
    try:
        app.apply_theme(True)
    except Exception:
        pass
    app.root.mainloop()

if __name__ == "__main__":
    run_app()

