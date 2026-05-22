import os
import sys
import json
import queue
import threading
import subprocess
import tkinter as tk
from tkinter import ttk
from tkinter import filedialog
from tkinter import messagebox
from tkinter.scrolledtext import ScrolledText

from recovery_engine import RecoveryDiskStream, recover_directory_recursive
from carver import carve_drive
from FATtools.Volume import openvolume

class RecoveryApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("USB RAW Data Recovery Professional")
        self.geometry("900x700")
        self.configure(bg="#1e1e1e")
        
        # Minimum window size
        self.minsize(800, 600)
        
        # Recovery threads and communication queues
        self.recovery_queue = queue.Queue()
        self.is_recovering = False
        self.stop_requested = False
        self.recovery_thread = None
        self.raw_stream = None
        
        # Apply style configuration
        self.setup_styles()
        
        # Build UI layout
        self.create_widgets()
        
        # Initial drive scan
        self.refresh_drives()
        
        # Start queue polling
        self.poll_queue()

    def setup_styles(self):
        self.style = ttk.Style()
        self.style.theme_use("clam")
        
        # Dark Palette Colors
        bg_dark = "#1e1e1e"
        bg_card = "#2d2d2d"
        text_light = "#f5f5f5"
        accent_blue = "#0078d4"
        accent_blue_hover = "#2b88d8"
        border_color = "#404040"
        
        self.style.configure(".", background=bg_dark, foreground=text_light, font=("Segoe UI", 10))
        self.style.configure("TFrame", background=bg_dark)
        self.style.configure("Card.TFrame", background=bg_card, borderwidth=1, relief="solid")
        
        # Labels
        self.style.configure("TLabel", background=bg_dark, foreground=text_light)
        self.style.configure("Card.TLabel", background=bg_card, foreground=text_light)
        self.style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"), foreground="#ffffff")
        self.style.configure("Sub.TLabel", font=("Segoe UI", 9, "italic"), foreground="#aaaaaa", background=bg_card)
        
        # Buttons
        self.style.configure("TButton", background="#3a3a3a", foreground="#ffffff", borderwidth=1, focuscolor="")
        self.style.map("TButton", background=[("active", "#4a4a4a"), ("disabled", "#2a2a2a")], foreground=[("disabled", "#666666")])
        
        self.style.configure("Accent.TButton", background=accent_blue, foreground="#ffffff", font=("Segoe UI", 10, "bold"))
        self.style.map("Accent.TButton", background=[("active", accent_blue_hover), ("disabled", "#203a50")], foreground=[("disabled", "#888888")])
        
        # Progress Bar
        self.style.configure("TProgressbar", thickness=15, background=accent_blue, troughcolor="#121212")
        
        # Combobox / OptionMenu styles
        self.style.configure("TCombobox", fieldbackground="#333333", background="#444444", foreground="#ffffff")
        
        # RadioButtons
        self.style.configure("TRadiobutton", background=bg_card, foreground=text_light)
        self.style.map("TRadiobutton", background=[("active", bg_card)])

    def create_widgets(self):
        # Top title block
        title_frame = ttk.Frame(self, padding=15)
        title_frame.pack(fill="x")
        
        title_lbl = ttk.Label(title_frame, text="USB RAW DATA RECOVERY PROFESSIONAL", style="Title.TLabel")
        title_lbl.pack(anchor="w")
        
        desc_lbl = ttk.Label(title_frame, text="Advanced direct-sector recovery engine for RAW, unreadable, or corrupted USB drives.", font=("Segoe UI", 10))
        desc_lbl.pack(anchor="w", pady=(2, 0))
        
        # Main content area container
        main_container = ttk.Frame(self, padding=(15, 0, 15, 15))
        main_container.pack(fill="both", expand=True)
        
        # 1. Drive Selection Panel (Card)
        drive_card = ttk.Frame(main_container, style="Card.TFrame", padding=15)
        drive_card.pack(fill="x", pady=(0, 10))
        
        ttk.Label(drive_card, text="1. Select Source RAW USB Drive", font=("Segoe UI", 11, "bold"), style="Card.TLabel").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))
        
        self.drive_var = tk.StringVar()
        self.drive_dropdown = ttk.Combobox(drive_card, textvariable=self.drive_var, state="readonly", width=60)
        self.drive_dropdown.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        drive_card.columnconfigure(0, weight=1)
        
        self.refresh_btn = ttk.Button(drive_card, text="Scan Drives", command=self.refresh_drives)
        self.refresh_btn.grid(row=1, column=1, sticky="e")
        
        # 2. Options and Destination Card
        options_card = ttk.Frame(main_container, style="Card.TFrame", padding=15)
        options_card.pack(fill="x", pady=(0, 10))
        
        ttk.Label(options_card, text="2. Recovery Options & Target Destination", font=("Segoe UI", 11, "bold"), style="Card.TLabel").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))
        
        # Recovery mode
        self.mode_var = tk.StringVar(value="filesystem")
        r_fs = ttk.Radiobutton(options_card, text="Fast File System Recovery (Reconstructs original folders/files)", variable=self.mode_var, value="filesystem", command=self.on_mode_change)
        r_fs.grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 5))
        
        r_carve = ttk.Radiobutton(options_card, text="Deep File Carving (Extracts files directly using signatures. Directory tree not preserved.)", variable=self.mode_var, value="carve", command=self.on_mode_change)
        r_carve.grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 15))
        
        # Target Path selection
        ttk.Label(options_card, text="Destination Folder to Copy Recovered Files:", style="Card.TLabel").grid(row=3, column=0, sticky="w", columnspan=3, pady=(0, 5))
        
        self.dest_var = tk.StringVar()
        self.dest_entry = ttk.Entry(options_card, textvariable=self.dest_var, width=60, background="#333333", foreground="#ffffff")
        self.dest_entry.grid(row=4, column=0, sticky="ew", padx=(0, 10))
        options_card.columnconfigure(0, weight=1)
        
        self.browse_btn = ttk.Button(options_card, text="Browse...", command=self.browse_dest)
        self.browse_btn.grid(row=4, column=1, sticky="e")
        
        # 3. Action Buttons and Scrolled Log
        self.start_btn = ttk.Button(main_container, text="Start Data Recovery", style="Accent.TButton", command=self.start_recovery)
        self.start_btn.pack(fill="x", pady=(0, 10))
        
        # Console/Log text box
        log_frame = ttk.Frame(main_container)
        log_frame.pack(fill="both", expand=True, pady=(0, 10))
        
        self.log_area = ScrolledText(log_frame, bg="#121212", fg="#8afc9f", font=("Consolas", 9), insertbackground="white", bd=0, highlightthickness=1, highlightcolor="#404040")
        self.log_area.pack(fill="both", expand=True)
        self.log_area.insert("end", "=== System Log Initialized. Awaiting input. ===\n")
        self.log_area.configure(state="disabled")
        
        # 4. Progress Bars
        progress_frame = ttk.Frame(main_container, style="Card.TFrame", padding=10)
        progress_frame.pack(fill="x")
        
        self.progress_lbl = ttk.Label(progress_frame, text="Progress: Idle", style="Card.TLabel")
        self.progress_lbl.pack(anchor="w", pady=(0, 5))
        
        self.progress_bar = ttk.Progressbar(progress_frame, mode="determinate", style="TProgressbar")
        self.progress_bar.pack(fill="x", pady=(0, 5))
        
        self.file_progress_lbl = ttk.Label(progress_frame, text="Current File: N/A", style="Card.TLabel", font=("Segoe UI", 9))
        self.file_progress_lbl.pack(anchor="w", pady=(0, 5))
        
        self.file_progress_bar = ttk.Progressbar(progress_frame, mode="determinate", style="TProgressbar")
        self.file_progress_bar.pack(fill="x")

    def log(self, text):
        self.log_area.configure(state="normal")
        self.log_area.insert("end", text + "\n")
        self.log_area.see("end")
        self.log_area.configure(state="disabled")

    def on_mode_change(self):
        mode = self.mode_var.get()
        if mode == "carve":
            self.log("[System] Selected Deep File Carving mode. Signature search will scan whole raw sectors.")
        else:
            self.log("[System] Selected Fast File System mode. Reconstruction of folders and paths enabled.")

    def browse_dest(self):
        dir_selected = filedialog.askdirectory()
        if dir_selected:
            self.dest_var.set(os.path.normpath(dir_selected))
            self.log(f"[System] Selected destination: {dir_selected}")

    def refresh_drives(self):
        self.log("[System] Scanning for drives...")
        self.drive_dropdown.configure(state="disabled")
        self.refresh_btn.configure(state="disabled")
        
        def run_scan():
            drives = []
            try:
                # 1. Get partition sizes using PowerShell
                sizes = {}
                try:
                    cmd_p = ["powershell", "-Command", "Get-Partition | Where-Object DriveLetter | Select-Object DriveLetter, Size | ConvertTo-Json"]
                    proc_p = subprocess.run(cmd_p, capture_output=True, text=True, shell=True)
                    if proc_p.returncode == 0 and proc_p.stdout.strip():
                        data_p = json.loads(proc_p.stdout)
                        if isinstance(data_p, dict):
                            volumes_p = [data_p]
                        elif isinstance(data_p, list):
                            volumes_p = data_p
                        else:
                            volumes_p = []
                        for p in volumes_p:
                            dl = p.get("DriveLetter")
                            sz = p.get("Size") or 0
                            if dl:
                                sizes[dl.upper()] = sz
                except Exception:
                    pass

                # 2. PowerShell volume query for names and filesystems
                cmd = ["powershell", "-Command", "Get-Volume | Select-Object DriveLetter, FriendlyName, FileSystemType, Size | ConvertTo-Json"]
                proc = subprocess.run(cmd, capture_output=True, text=True, shell=True)
                if proc.returncode == 0 and proc.stdout.strip():
                    try:
                        data = json.loads(proc.stdout)
                        if isinstance(data, dict):
                            volumes = [data]
                        elif isinstance(data, list):
                            volumes = data
                        else:
                            volumes = []
                    except Exception:
                        volumes = []
                else:
                    volumes = []
                
                # Format drive entries
                for vol in volumes:
                    letter = vol.get("DriveLetter")
                    if not letter:
                        continue
                    
                    fs_type = vol.get("FileSystemType") or "RAW/Unknown"
                    name = vol.get("FriendlyName") or "Local Disk"
                    
                    # Direct check of physical partition size
                    size_bytes = sizes.get(letter.upper(), 0)
                    if size_bytes == 0:
                        size_bytes = vol.get("Size") or 0
                        
                    size_gb = size_bytes / 1024 / 1024 / 1024
                    
                    label = f"{letter}: [{fs_type}] - {name} ({size_gb:.2f} GB)"
                    drives.append((letter, label))
            except Exception as e:
                self.recovery_queue.put(("log", f"[Error] Drive scan failed: {e}"))
            
            self.recovery_queue.put(("drives_done", drives))
            
        threading.Thread(target=run_scan, daemon=True).start()

    def start_recovery(self):
        if self.is_recovering:
            # Cancel clicked
            self.log("[System] Stop requested. Terminating current recovery process...")
            self.stop_requested = True
            self.start_btn.configure(state="disabled")
            return
            
        drive_str = self.drive_var.get()
        dest_dir = self.dest_var.get()
        
        if not drive_str:
            messagebox.showerror("Error", "Please select a source drive.")
            return
        if not dest_dir:
            messagebox.showerror("Error", "Please select a destination folder.")
            return
            
        letter = drive_str.split(":")[0].strip()
        drive_path = f"\\\\.\\{letter}:"
        
        if dest_dir.lower().startswith(letter.lower()):
            messagebox.showerror("Error", "Destination folder cannot be on the source recovery drive!")
            return
            
        # UI State Shift
        self.is_recovering = True
        self.stop_requested = False
        self.start_btn.configure(text="Cancel / Stop Recovery", style="TButton")
        self.drive_dropdown.configure(state="disabled")
        self.refresh_btn.configure(state="disabled")
        self.dest_entry.configure(state="disabled")
        self.browse_btn.configure(state="disabled")
        
        self.progress_bar["value"] = 0
        self.file_progress_bar["value"] = 0
        self.progress_lbl.configure(text="Progress: Starting recovery...")
        
        self.log(f"\n=== Starting Data Recovery from {letter}: to {dest_dir} ===")
        
        # Start thread
        self.recovery_thread = threading.Thread(
            target=self.run_recovery_loop,
            args=(drive_path, dest_dir, self.mode_var.get()),
            daemon=True
        )
        self.recovery_thread.start()

    def run_recovery_loop(self, drive_path, dest_dir, mode):
        try:
            self.raw_stream = RecoveryDiskStream(
                drive_path,
                status_callback=lambda msg: self.recovery_queue.put(("log", msg))
            )
            
            # File system mode
            if mode == "filesystem":
                self.recovery_queue.put(("log", "[Engine] Initializing partition mount..."))
                try:
                    vol = openvolume(self.raw_stream)
                except Exception as e:
                    self.recovery_queue.put(("log", f"[Error] FATtools mount failed: {e}"))
                    self.recovery_queue.put(("log", "[System] File system reconstruction failed. Fallback to deep signature carving recommended!"))
                    self.recovery_queue.put(("finished", {"success": False, "reason": str(e)}))
                    return
                    
                self.recovery_queue.put(("log", "[Engine] File system successfully mounted in memory."))
                
                # Traverse files to count them for progress metrics
                self.recovery_queue.put(("log", "[Engine] Counting items in root directory for progress calculation..."))
                total_files = 0
                try:
                    for entry in vol.iterator():
                        if getattr(entry, "type", 0) != 5:
                            continue
                        if not entry.IsDir():
                            total_files += 1
                except Exception as e:
                    self.recovery_queue.put(("log", f"[Warning] Directory counting warning: {e}"))
                    
                self.recovery_queue.put(("log", f"[Engine] Found {total_files} files in the root folder structure."))
                
                stats = {"files": 0, "folders": 0, "bytes": 0, "errors": 0}
                
                def progress_cb(filename, bytes_copied, total_size):
                    if self.stop_requested:
                        raise KeyboardInterrupt("Stop requested")
                    self.recovery_queue.put(("progress", (filename, bytes_copied, total_size, stats["files"], max(1, total_files))))
                
                def status_cb(msg):
                    self.recovery_queue.put(("log", msg))
                    
                recover_directory_recursive(vol, dest_dir, stats, progress_cb, status_cb)
                
                self.recovery_queue.put(("finished", {"success": True, "stats": stats}))
                
            # Carver mode
            else:
                def carve_progress_cb(current, total):
                    if self.stop_requested:
                        raise KeyboardInterrupt("Stop requested")
                    percent = (current / total) * 100 if total > 0 else 0
                    self.recovery_queue.put(("carve_progress", (percent, current, total)))
                    
                def status_cb(msg):
                    self.recovery_queue.put(("log", msg))
                    
                stats = carve_drive(self.raw_stream, dest_dir, carve_progress_cb, status_cb)
                self.recovery_queue.put(("finished", {"success": True, "stats": stats, "carved": True}))
                
        except KeyboardInterrupt:
            self.recovery_queue.put(("log", "[System] Recovery process stopped by user command."))
            self.recovery_queue.put(("finished", {"success": False, "cancelled": True}))
        except Exception as e:
            tb = traceback.format_exc()
            self.recovery_queue.put(("log", f"[Fatal Error] {e}\n{tb}"))
            self.recovery_queue.put(("finished", {"success": False, "reason": str(e)}))
        finally:
            if self.raw_stream:
                try:
                    self.raw_stream.close()
                except Exception:
                    pass

    def poll_queue(self):
        while not self.recovery_queue.empty():
            msg_type, data = self.recovery_queue.get()
            
            if msg_type == "log":
                self.log(data)
                
            elif msg_type == "drives_done":
                self.drive_dropdown.configure(state="readonly")
                self.refresh_btn.configure(state="normal")
                
                formatted_drives = [lbl for _, lbl in data]
                self.drive_dropdown["values"] = formatted_drives
                
                # Check for RAW drives to pre-select
                raw_idx = -1
                for i, (letter, lbl) in enumerate(data):
                    if "Unknown" in lbl or "RAW" in lbl:
                        raw_idx = i
                        break
                        
                if raw_idx != -1:
                    self.drive_dropdown.current(raw_idx)
                    self.log(f"[System] Selected default RAW/Unknown drive: {formatted_drives[raw_idx]}")
                elif formatted_drives:
                    self.drive_dropdown.current(0)
                    
                self.log("[System] Drive scan completed.")
                
            elif msg_type == "progress":
                filename, bytes_copied, total_size, completed_files, total_files = data
                
                # Update current file progress bar
                percent_file = (bytes_copied / total_size) * 100 if total_size > 0 else 100
                self.file_progress_bar["value"] = percent_file
                self.file_progress_lbl.configure(text=f"Current File: {filename} ({bytes_copied / 1024 / 1024:.2f} MB / {total_size / 1024 / 1024:.2f} MB)")
                
                # Update overall progress bar
                percent_overall = (completed_files / total_files) * 100
                self.progress_bar["value"] = percent_overall
                self.progress_lbl.configure(text=f"Progress: Copying files ({completed_files} / {total_files} completed, {percent_overall:.1f}%)")
                
            elif msg_type == "carve_progress":
                percent, current, total = data
                self.progress_bar["value"] = percent
                self.progress_lbl.configure(text=f"Progress: Carving raw drive... ({current / 1024 / 1024 / 1024:.2f} GB / {total / 1024 / 1024 / 1024:.2f} GB, {percent:.1f}%)")
                self.file_progress_lbl.configure(text="Sequential Sector Search Running...")
                
            elif msg_type == "finished":
                self.is_recovering = False
                self.start_btn.configure(text="Start Data Recovery", style="Accent.TButton", state="normal")
                self.drive_dropdown.configure(state="readonly")
                self.refresh_btn.configure(state="normal")
                self.dest_entry.configure(state="normal")
                self.browse_btn.configure(state="normal")
                
                if data.get("success"):
                    stats = data.get("stats", {})
                    if data.get("carved"):
                        self.log(f"\n[Complete] Data recovery completed successfully!")
                        self.log(f" - Carved files: {stats.get('carved', 0)}")
                        self.log(f" - Size recovered: {stats.get('bytes', 0) / 1024 / 1024:.2f} MB")
                    else:
                        self.log(f"\n[Complete] Data recovery completed successfully!")
                        self.log(f" - Recovered files: {stats.get('files', 0)}")
                        self.log(f" - Recovered folders: {stats.get('folders', 0)}")
                        self.log(f" - Bytes copied: {stats.get('bytes', 0) / 1024 / 1024:.2f} MB")
                        self.log(f" - Failures: {stats.get('errors', 0)}")
                        
                    messagebox.showinfo("Success", "Recovery process finished! Check the destination directory for recovered files.")
                elif data.get("cancelled"):
                    self.log("\n[Cancelled] Recovery process aborted by user request.")
                    self.progress_lbl.configure(text="Progress: Stopped")
                    messagebox.showwarning("Cancelled", "Recovery process cancelled.")
                else:
                    reason = data.get("reason", "Unknown error")
                    self.log(f"\n[Error] Recovery process failed: {reason}")
                    self.progress_lbl.configure(text="Progress: Failed")
                    messagebox.showerror("Error", f"Recovery process failed: {reason}")
                    
        self.after(100, self.poll_queue)

if __name__ == "__main__":
    app = RecoveryApp()
    app.mainloop()
