"""
GUI interface for POA&M Vulnerability Scan Tool
Provides a user-friendly tkinter interface for processing Qualys CSV files.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import multiprocessing as mp
import queue
import logging
import os
import subprocess
import sys
from pathlib import Path
from datetime import datetime
try:
    from PIL import Image, ImageTk  # Optional for nicer scaling
except Exception:
    Image = None
    ImageTk = None

# Import core processing functions
try:
    from core.original_processor import process_csv_to_poam
except ImportError:
    # Handle case where running from different directory
    sys.path.append(str(Path(__file__).parent.parent))
    from core.original_processor import process_csv_to_poam

def mp_worker_entry(csv_file, output_dir, baseline_mode, baseline_file, ipc_queue: mp.Queue):
    """Top-level worker entry function for multiprocessing (Windows-safe)."""
    try:
        from pathlib import Path
        from core.original_processor import process_csv_to_poam
        import logging as _logging

        class _IPCLogHandler(_logging.Handler):
            def __init__(self, q):
                super().__init__()
                self.q = q
            def emit(self, record):
                try:
                    msg = self.format(record)
                    self.q.put(("INFO", msg))
                except Exception:
                    pass

        # Attach handler to processor logger in the child process so progress flows to GUI
        _handler = _IPCLogHandler(ipc_queue)
        _handler.setLevel(_logging.INFO)
        _handler.setFormatter(_logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        _logger = _logging.getLogger('core.original_processor')
        _logger.setLevel(_logging.INFO)
        _logger.addHandler(_handler)

        ipc_queue.put(("INFO", f"Starting processing of: {os.path.basename(csv_file)}"))
        if baseline_mode in {"file_json","file_xlsx"} and baseline_file:
            ipc_queue.put(("INFO", f"Baseline: file -> {os.path.basename(baseline_file)}"))
        else:
            ipc_queue.put(("INFO", f"Baseline: {baseline_mode}"))

        baseline_kw = {}
        if baseline_mode in {"file_json","file_xlsx"} and baseline_file:
            baseline_kw = {"baseline_mode": "file", "baseline_file": Path(baseline_file)}
        elif baseline_mode == "latest":
            baseline_kw = {"baseline_mode": "latest"}
        else:
            baseline_kw = {"baseline_mode": "none"}

        result_file = process_csv_to_poam(Path(csv_file), Path(output_dir), **baseline_kw)
        ipc_queue.put(("SUCCESS", str(result_file)))
    except Exception as e:
        try:
            ipc_queue.put(("ERROR", str(e)))
        except Exception:
            pass


class POAMToolGUI:
    """Main GUI application class for the POA&M Vulnerability Scan Tool."""
    
    def __init__(self, default_output="reports"):
        self.root = tk.Tk()
        self.root.title("POA&M Vulnerability Scan Tool")
        self.root.geometry("800x600")
        self.root.minsize(600, 400)
        
        # Configure style (prefer a Windows theme for better button visibility)
        self.style = ttk.Style()
        available = set(self.style.theme_names())
        if 'vista' in available:
            self.style.theme_use('vista')
        elif 'xpnative' in available:
            self.style.theme_use('xpnative')
        else:
            self.style.theme_use('clam')

        # Primary button style for better visibility
        try:
            self.style.configure('Primary.TButton', padding=(10, 6))
        except Exception:
            pass
        
        # Variables
        self.csv_file_var = tk.StringVar()
        self.output_dir_var = tk.StringVar(value=default_output)
        self.baseline_mode_var = tk.StringVar(value="latest")  # latest | file_json | file_xlsx | none
        self.baseline_json_file_var = tk.StringVar(value="")
        self.baseline_poam_file_var = tk.StringVar(value="")
        self.processing = False
        self.result_file = None
        self.logo_img = None
        self.logo_path = None
        
        # Threading/Processing and communication
        self.message_queue = queue.Queue()
        self.worker_thread = None
        self.worker_process: mp.Process | None = None
        self.ipc_queue: mp.Queue | None = None
        self.stop_requested = False
        self.mp_ctx = mp.get_context("spawn")
        
        # Setup logging to capture messages
        self.setup_logging()
        
        # Create GUI elements
        self.create_widgets()
        
        # Start message processing
        self.process_messages()
    
    def setup_logging(self):
        """Setup logging to capture messages for the GUI."""
        self.log_handler = GUILogHandler(self.message_queue)
        self.log_handler.setLevel(logging.INFO)
        
        # Get the logger from the processor module
        processor_logger = logging.getLogger('core.original_processor')
        processor_logger.addHandler(self.log_handler)
        processor_logger.setLevel(logging.INFO)
    
    def create_widgets(self):
        """Create and layout all GUI widgets."""
        
        # Main frame with padding
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        # Make the log area (row 6) expand, not the Process button row
        main_frame.rowconfigure(6, weight=1)
        
        # Header with optional logo + title
        header_frame = ttk.Frame(main_frame)
        header_frame.grid(row=0, column=0, columnspan=3, sticky=(tk.W), pady=(0, 20))
        # Load logo from assets if available
        self._try_load_logo()
        if self.logo_img is not None:
            logo_label = ttk.Label(header_frame, image=self.logo_img)
            logo_label.grid(row=0, column=0, padx=(0, 10))
        title_label = ttk.Label(header_frame, text="POA&M Vulnerability Scan Tool", font=('Arial', 16, 'bold'))
        title_label.grid(row=0, column=1, sticky=tk.W)
        
        # CSV File Selection
        ttk.Label(main_frame, text="Qualys CSV File:").grid(row=1, column=0, sticky=tk.W, pady=5)
        
        csv_frame = ttk.Frame(main_frame)
        csv_frame.grid(row=1, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        csv_frame.columnconfigure(0, weight=1)
        
        self.csv_entry = ttk.Entry(csv_frame, textvariable=self.csv_file_var, width=50)
        self.csv_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        
        self.csv_browse_btn = ttk.Button(csv_frame, text="Browse...", 
                                        command=self.browse_csv_file)
        self.csv_browse_btn.grid(row=0, column=1)
        
        # Output Directory Selection
        ttk.Label(main_frame, text="Output Directory:").grid(row=2, column=0, sticky=tk.W, pady=5)
        
        output_frame = ttk.Frame(main_frame)
        output_frame.grid(row=2, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        output_frame.columnconfigure(0, weight=1)
        
        self.output_entry = ttk.Entry(output_frame, textvariable=self.output_dir_var, width=50)
        self.output_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        
        self.output_browse_btn = ttk.Button(output_frame, text="Browse...", 
                                           command=self.browse_output_dir)
        self.output_browse_btn.grid(row=0, column=1)

        # Baseline Options
        baseline_frame = ttk.LabelFrame(main_frame, text="Baseline Comparison", padding="8")
        baseline_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(10, 0))
        baseline_frame.columnconfigure(0, weight=1)
        
        # Radio buttons for baseline mode
        radios_frame = ttk.Frame(baseline_frame)
        radios_frame.grid(row=0, column=0, sticky=(tk.W))
        ttk.Radiobutton(radios_frame, text="Use latest snapshot (default)", variable=self.baseline_mode_var, value="latest", command=self._on_baseline_mode_change).grid(row=0, column=0, sticky=tk.W)
        ttk.Radiobutton(radios_frame, text="Select snapshot JSON...", variable=self.baseline_mode_var, value="file_json", command=self._on_baseline_mode_change).grid(row=1, column=0, sticky=tk.W)
        ttk.Radiobutton(radios_frame, text="Select POA&M workbook (.xlsx)...", variable=self.baseline_mode_var, value="file_xlsx", command=self._on_baseline_mode_change).grid(row=2, column=0, sticky=tk.W)
        ttk.Radiobutton(radios_frame, text="No baseline (fresh run)", variable=self.baseline_mode_var, value="none", command=self._on_baseline_mode_change).grid(row=3, column=0, sticky=tk.W)

        # File picker for baseline snapshot JSON
        json_frame = ttk.Frame(baseline_frame)
        json_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(6, 0))
        json_frame.columnconfigure(0, weight=1)
        self.baseline_json_entry = ttk.Entry(json_frame, textvariable=self.baseline_json_file_var, width=50, state=tk.DISABLED)
        self.baseline_json_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        self.baseline_json_browse_btn = ttk.Button(json_frame, text="Browse snapshot JSON...", command=self.browse_baseline_json_file, state=tk.DISABLED)
        self.baseline_json_browse_btn.grid(row=0, column=1)

        # File picker for POA&M workbook XLSX
        xlsx_frame = ttk.Frame(baseline_frame)
        xlsx_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(6, 0))
        xlsx_frame.columnconfigure(0, weight=1)
        self.baseline_poam_entry = ttk.Entry(xlsx_frame, textvariable=self.baseline_poam_file_var, width=50, state=tk.DISABLED)
        self.baseline_poam_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        self.baseline_poam_browse_btn = ttk.Button(xlsx_frame, text="Browse POA&M workbook...", command=self.browse_baseline_poam_file, state=tk.DISABLED)
        self.baseline_poam_browse_btn.grid(row=0, column=1)
        
        # Actions Frame
        actions_frame = ttk.Frame(main_frame)
        actions_frame.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=12)
        actions_frame.columnconfigure(0, weight=1)

        # Process Button (use classic Tk button for maximum visibility)
        try:
            btn_font = ('Segoe UI', 10, 'bold') if sys.platform.startswith('win') else ('Arial', 10, 'bold')
        except Exception:
            btn_font = ('Arial', 10, 'bold')
        self.process_btn = tk.Button(
            actions_frame,
            text="Process CSV & Generate POA&M",
            command=self.start_processing,
            font=btn_font,
            relief=tk.RAISED,
            bg="#2D6CDF",
            fg="white",
            activebackground="#1E4FBF",
            activeforeground="white",
            bd=2
        )
        self.process_btn.pack(fill=tk.X)

        # Cancel (Kill) Button - hidden until processing starts (styled in orange for prominence)
        self.cancel_btn = tk.Button(
            actions_frame,
            text="Cancel Run",
            command=self.cancel_processing,
            font=('Segoe UI', 10, 'bold'),
            relief=tk.RAISED,
            bg="#F0AD4E",           # orange
            fg="#FFFFFF",
            activebackground="#EC971F",
            activeforeground="#FFFFFF",
            bd=2
        )
        self.cancel_btn.pack(fill=tk.X, pady=(8, 0))
        self.cancel_btn.pack_forget()
        
        # Progress Bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, 
                                           mode='indeterminate')
        self.progress_bar.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # Status Log
        log_frame = ttk.LabelFrame(main_frame, text="Processing Log", padding="5")
        log_frame.grid(row=6, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=12, width=70, 
                                                 wrap=tk.WORD, state=tk.DISABLED)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Result Buttons Frame
        result_frame = ttk.Frame(main_frame)
        result_frame.grid(row=7, column=0, columnspan=3, pady=10)
        
        self.open_report_btn = ttk.Button(result_frame, text="Open Report", 
                                         command=self.open_report, state=tk.DISABLED)
        self.open_report_btn.grid(row=0, column=0, padx=(0, 10))
        
        self.open_folder_btn = ttk.Button(result_frame, text="Open Output Folder", 
                                         command=self.open_output_folder, state=tk.DISABLED)
        self.open_folder_btn.grid(row=0, column=1)
        
        # Status Bar
        self.status_var = tk.StringVar(value="Ready")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, 
                              relief=tk.SUNKEN, anchor=tk.W)
        status_bar.grid(row=8, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(10, 0))
        
        self.add_log_message("Welcome to the POA&M Vulnerability Scan Tool!")
        self.add_log_message("1. Select your Qualys CSV export file")
        self.add_log_message("2. Choose an output directory (or use default 'reports')")
        self.add_log_message("3. Click 'Process CSV & Generate POA&M' to start")
        self.add_log_message("")

    def _try_load_logo(self):
        """Attempt to load a logo image from assets/ and set as window icon and header image."""
        try:
            base = Path(__file__).resolve().parents[1]
            assets = base / 'assets'
            candidates = [
                assets / 'fec_logo.png', assets / 'fec_logo.jpg', assets / 'fec_logo.jpeg',
                assets / 'logo.png', assets / 'logo.jpg', assets / 'logo.jpeg'
            ]
            for p in candidates:
                if p.exists():
                    self.logo_path = p
                    break
            if not self.logo_path:
                return
            if Image and ImageTk:
                img = Image.open(self.logo_path)
                # Scale to a friendly header size
                img = img.convert('RGBA') if img.mode != 'RGBA' else img
                img = img.resize((48, 48), Image.LANCZOS)
                self.logo_img = ImageTk.PhotoImage(img)
            else:
                # Fallback: Tk can load PNG without scaling
                self.logo_img = tk.PhotoImage(file=str(self.logo_path))
            # Set window icon if available
            try:
                self.root.iconphoto(True, self.logo_img)
            except Exception:
                pass
        except Exception:
            self.logo_img = None

    def _on_baseline_mode_change(self):
        """Enable/disable baseline file controls based on selection."""
        mode = self.baseline_mode_var.get()
        # JSON controls
        if mode == "file_json":
            self.baseline_json_entry.config(state=tk.NORMAL)
            self.baseline_json_browse_btn.config(state=tk.NORMAL)
        else:
            self.baseline_json_entry.config(state=tk.DISABLED)
            self.baseline_json_browse_btn.config(state=tk.DISABLED)
            if mode != "file_json":
                self.baseline_json_file_var.set("")
        # XLSX controls
        if mode == "file_xlsx":
            self.baseline_poam_entry.config(state=tk.NORMAL)
            self.baseline_poam_browse_btn.config(state=tk.NORMAL)
        else:
            self.baseline_poam_entry.config(state=tk.DISABLED)
            self.baseline_poam_browse_btn.config(state=tk.DISABLED)
            if mode != "file_xlsx":
                self.baseline_poam_file_var.set("")

    def browse_csv_file(self):
        """Open file dialog to select CSV file."""
        filename = filedialog.askopenfilename(
            title="Select Qualys CSV File",
            filetypes=[
                ("CSV files", "*.csv"),
                ("All files", "*.*")
            ]
        )
        if filename:
            self.csv_file_var.set(filename)
    
    def browse_output_dir(self):
        """Open directory dialog to select output directory."""
        directory = filedialog.askdirectory(
            title="Select Output Directory"
        )
        if directory:
            self.output_dir_var.set(directory)

    def browse_baseline_json_file(self):
        """Open file dialog to select a baseline snapshot JSON file."""
        filename = filedialog.askopenfilename(
            title="Select Baseline Snapshot JSON",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if filename:
            self.baseline_json_file_var.set(filename)

    def browse_baseline_poam_file(self):
        """Open file dialog to select a POA&M workbook (.xlsx) to use as baseline."""
        filename = filedialog.askopenfilename(
            title="Select POA&M Workbook",
            filetypes=[("Excel workbooks", "*.xlsx;*.xlsm"), ("All files", "*.*")]
        )
        if filename:
            self.baseline_poam_file_var.set(filename)
    
    def start_processing(self):
        """Start the CSV processing in a separate thread."""
        if self.processing:
            return
        
        # Validate inputs
        csv_file = self.csv_file_var.get().strip()
        output_dir = self.output_dir_var.get().strip()
        
        if not csv_file:
            messagebox.showerror("Error", "Please select a CSV file to process.")
            return
        
        if not os.path.exists(csv_file):
            messagebox.showerror("Error", f"CSV file not found: {csv_file}")
            return
        
        if not output_dir:
            output_dir = "reports"
            self.output_dir_var.set(output_dir)
        
        # Update UI state
        self.processing = True
        self.process_btn.config(state=tk.DISABLED)
        self.csv_browse_btn.config(state=tk.DISABLED)
        self.output_browse_btn.config(state=tk.DISABLED)
        self.open_report_btn.config(state=tk.DISABLED)
        self.open_folder_btn.config(state=tk.DISABLED)
        
        # Start progress bar
        self.progress_bar.start(10)
        self.status_var.set("Processing...")
        # Show Cancel button immediately
        try:
            self.cancel_btn.pack_forget()
            self.cancel_btn.pack(fill=tk.X, pady=(8, 0))
        except Exception:
            pass
        
        # Clear previous log messages
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
        
        # Start worker thread
        self.worker_thread = threading.Thread(
            target=self.process_worker,
            args=(csv_file, output_dir, self.baseline_mode_var.get(), self._current_baseline_file_path().strip()),
            daemon=True
        )
        self.worker_thread.start()
    
    def _process_entry(self, csv_file, output_dir, baseline_mode, baseline_file, ipc_queue: mp.Queue):
        """Entry function executed in a separate process."""
        try:
            from core.original_processor import process_csv_to_poam
            ipc_queue.put(("INFO", f"Starting processing of: {os.path.basename(csv_file)}"))
            if baseline_mode in {"file_json","file_xlsx"} and baseline_file:
                ipc_queue.put(("INFO", f"Baseline: file -> {os.path.basename(baseline_file)}"))
            else:
                ipc_queue.put(("INFO", f"Baseline: {baseline_mode}"))

            baseline_kw = {}
            if baseline_mode in {"file_json","file_xlsx"} and baseline_file:
                baseline_kw = {"baseline_mode": "file", "baseline_file": Path(baseline_file)}
            elif baseline_mode == "latest":
                baseline_kw = {"baseline_mode": "latest"}
            else:
                baseline_kw = {"baseline_mode": "none"}

            result_file = process_csv_to_poam(Path(csv_file), Path(output_dir), **baseline_kw)
            ipc_queue.put(("SUCCESS", str(result_file)))
        except Exception as e:
            ipc_queue.put(("ERROR", str(e)))

    def process_worker(self, csv_file, output_dir, baseline_mode, baseline_file):
        """Worker thread spawns a separate process and bridges its messages to the GUI queue."""
        # Show cancel button
        self.root.after(0, lambda: self.cancel_btn.pack(fill=tk.X, pady=(8, 0)))
        try:
            # Create IPC queue and process
            self.ipc_queue = self.mp_ctx.Queue()
            self.worker_process = self.mp_ctx.Process(
                target=mp_worker_entry,
                args=(csv_file, output_dir, baseline_mode, baseline_file, self.ipc_queue)
            )
            self.worker_process.start()

            # Poll IPC queue until process exits
            while True:
                if self.ipc_queue is not None:
                    try:
                        msg = self.ipc_queue.get(timeout=0.2)
                        self.message_queue.put(msg)
                        if msg[0] in {"SUCCESS", "ERROR"}:
                            break
                    except Exception:
                        pass
                # Check if process ended without sending a terminal message
                if self.worker_process is not None and not self.worker_process.is_alive():
                    # If stop requested, treat as cancelled
                    if self.stop_requested:
                        self.message_queue.put(("ERROR", "Run cancelled by user"))
                    else:
                        # No message was sent; mark as error
                        self.message_queue.put(("ERROR", "Processing terminated unexpectedly"))
                    break
        finally:
            # Hide cancel button after completion
            self.root.after(0, lambda: self.cancel_btn.pack_forget())

    def _current_baseline_file_path(self) -> str:
        """Return the appropriate baseline file path based on selected baseline mode."""
        mode = self.baseline_mode_var.get()
        if mode == "file_json":
            return self.baseline_json_file_var.get()
        elif mode == "file_xlsx":
            return self.baseline_poam_file_var.get()
        return ""
    
    def process_messages(self):
        """Process messages from the worker thread."""
        try:
            while True:
                message_type, message = self.message_queue.get_nowait()
                
                if message_type == "LOG":
                    self.add_log_message(message)
                
                elif message_type == "INFO":
                    self.add_log_message(f"ℹ️ {message}")
                
                elif message_type == "SUCCESS":
                    self.result_file = Path(message)
                    self.processing_complete(success=True)
                    self.add_log_message(f"✅ Processing completed successfully!")
                    self.add_log_message(f"📄 Report saved to: {self.result_file.name}")
                
                elif message_type == "ERROR":
                    self.processing_complete(success=False)
                    self.add_log_message(f"❌ Error: {message}")
                    messagebox.showerror("Processing Error", f"An error occurred:\n\n{message}")
        
        except queue.Empty:
            pass
        
        # Schedule next check
        self.root.after(100, self.process_messages)

    def cancel_processing(self):
        """Terminate the worker process if running."""
        if not self.processing:
            return
        if messagebox.askyesno("Cancel Run", "Stop the current processing run? This will terminate immediately."):
            self.stop_requested = True
            try:
                if self.worker_process is not None and self.worker_process.is_alive():
                    self.worker_process.terminate()
                    self.worker_process.join(timeout=2)
                self.message_queue.put(("ERROR", "Run cancelled by user"))
            except Exception as e:
                self.message_queue.put(("ERROR", f"Failed to cancel: {e}"))
    
    def processing_complete(self, success=True):
        """Handle processing completion."""
        self.processing = False
        
        # Stop progress bar
        self.progress_bar.stop()
        
        # Re-enable controls
        self.process_btn.config(state=tk.NORMAL)
        self.csv_browse_btn.config(state=tk.NORMAL)
        self.output_browse_btn.config(state=tk.NORMAL)
        
        if success and self.result_file:
            self.open_report_btn.config(state=tk.NORMAL)
            self.open_folder_btn.config(state=tk.NORMAL)
            self.status_var.set("Processing completed successfully")
        else:
            self.status_var.set("Processing failed")
    
    def add_log_message(self, message):
        """Add a message to the log display."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted_message = f"[{timestamp}] {message}\n"
        
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, formatted_message)
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)
    
    def open_report(self):
        """Open the generated report file."""
        if self.result_file and self.result_file.exists():
            try:
                if sys.platform.startswith('win'):
                    os.startfile(str(self.result_file))
                elif sys.platform.startswith('darwin'):
                    subprocess.run(['open', str(self.result_file)])
                else:
                    subprocess.run(['xdg-open', str(self.result_file)])
            except Exception as e:
                messagebox.showerror("Error", f"Could not open report file:\n{e}")
        else:
            messagebox.showerror("Error", "No report file available to open.")
    
    def open_output_folder(self):
        """Open the output folder in file explorer."""
        if self.result_file:
            folder_path = self.result_file.parent
        else:
            folder_path = Path(self.output_dir_var.get())
        
        if folder_path.exists():
            try:
                if sys.platform.startswith('win'):
                    os.startfile(str(folder_path))
                elif sys.platform.startswith('darwin'):
                    subprocess.run(['open', str(folder_path)])
                else:
                    subprocess.run(['xdg-open', str(folder_path)])
            except Exception as e:
                messagebox.showerror("Error", f"Could not open folder:\n{e}")
        else:
            messagebox.showerror("Error", "Output folder does not exist.")
    
    def run(self):
        """Start the GUI application."""
        self.root.mainloop()


class GUILogHandler(logging.Handler):
    """Custom logging handler that sends log messages to the GUI."""
    
    def __init__(self, message_queue):
        super().__init__()
        self.message_queue = message_queue
    
    def emit(self, record):
        """Emit a log record to the message queue."""
        try:
            message = self.format(record)
            self.message_queue.put(("LOG", message))
        except Exception:
            pass  # Ignore errors in logging


def run_gui_mode(default_output="reports"):
    """
    Entry point for GUI mode.
    """
    try:
        app = POAMToolGUI(default_output)
        app.run()
    except Exception as e:
        # Fallback error handling
        import traceback
        error_msg = f"GUI startup failed: {e}\n\nTraceback:\n{traceback.format_exc()}"
        
        # Try to show error in messagebox, fallback to console
        try:
            root = tk.Tk()
            root.withdraw()  # Hide main window
            messagebox.showerror("Startup Error", error_msg)
        except:
            print(error_msg)


if __name__ == "__main__":
    run_gui_mode()
