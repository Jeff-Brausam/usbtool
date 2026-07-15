import os
import sys
import shutil
import subprocess
import json
import ctypes
import time
import customtkinter as ctk
from tkinter import messagebox, filedialog, Menu, simpledialog
import psutil

# --- AUTO-ELEVATE TO ADMINISTRATOR ---
def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

if not is_admin():
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
    sys.exit()
# -------------------------------------

ctk.set_appearance_mode("System")  
ctk.set_default_color_theme("blue")  

# ==========================================
#         STANDARDIZED APPDATA PATH
# ==========================================
APPDATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "USB_Toolkit")
os.makedirs(APPDATA_DIR, exist_ok=True)  
CONFIG_PATH = os.path.join(APPDATA_DIR, "config.json")

# ==========================================
#         PERSISTENT CONFIG MANAGER
# ==========================================

def load_config():
    """Loads preset paths from config.json or returns defaults."""
    default_config = {
        "preset_1": {"name": "P1", "path": ""},
        "preset_2": {"name": "P2", "path": ""},
        "preset_3": {"name": "P3", "path": ""},
        "preset_4": {"name": "P4", "path": ""},
        "preset_5": {"name": "P5", "path": ""}
    }
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r") as f:
                return json.load(f)
        except:
            pass
    return default_config

def save_config(config_data):
    """Saves the current preset configurations to config.json."""
    try:
        with open(CONFIG_PATH, "w") as f:
            json.dump(config_data, f, indent=4)
    except Exception as e:
        print(f"Error saving config: {e}")

# Load active configuration
config = load_config()

# ==========================================
#         SMART STORAGE UNIT CONVERTER
# ==========================================

def format_bytes_to_smart_string(bytes_value):
    """Converts raw bytes to an optimized GB or MB string representation."""
    megabytes = bytes_value / (1024**2)
    if megabytes >= 1024:
        gigabytes = megabytes / 1024
        return f"{round(gigabytes, 1)} GB"
    return f"{round(megabytes, 0)} MB"

# ==========================================
#             DRIVE SCANNING LOGIC
# ==========================================

def get_usb_drives():
    """Detects Windows Removable Drive Letters with auto-converted space specs."""
    drives = []
    for part in psutil.disk_partitions(all=False):
        if 'removable' in part.opts or part.fstype == '':
            try:
                usage = psutil.disk_usage(part.mountpoint)
                used_str = format_bytes_to_smart_string(usage.used)
                total_str = format_bytes_to_smart_string(usage.total)
                drives.append(f"{part.mountpoint} ({used_str}/{total_str} used)")
            except:
                continue
    return drives

def get_all_physical_usbs():
    """Queries PowerShell for physical disks (Get-Disk) with raw details hidden."""
    drives = []
    try:
        cmd = (
            'powershell -Command "Get-Disk | Where-Object {$_.BusType -eq \'USB\' -or $_.OperationalStatus -eq \'Online\'} | '
            'Select-Object Number, FriendlyName, Size, IsSystem | ConvertTo-Json"'
        )
        
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        
        if not result.stdout.strip():
            return []
            
        data = json.loads(result.stdout)
        
        if isinstance(data, dict):
            data = [data]
            
        for disk in data:
            if disk.get("IsSystem") is True:
                continue
                
            number = disk.get("Number")
            name = disk.get("FriendlyName") or "Unknown Device"
            size_bytes = disk.get("Size") or 0
            size_str = format_bytes_to_smart_string(size_bytes)
            
            drives.append(f"Disk {number}: [{name}] ({size_str})")
                
    except Exception as e:
        print(f"Error querying physical disks: {e}")
        
    return drives

def refresh_all_lists():
    """Refreshes dropdown lists across all tabs."""
    logical_list = get_usb_drives()
    dropdown_b.configure(values=logical_list)
    dropdown_bench.configure(values=logical_list)
    dropdown_repair.configure(values=logical_list)
    dropdown_rename.configure(values=logical_list)
    
    if logical_list:
        dropdown_b.set("Select Target USB...")
        dropdown_bench.set(logical_list[0])
        dropdown_repair.set(logical_list[0])
        dropdown_rename.set(logical_list[0])
        update_selected_drive_specs(logical_list[0])
    else:
        default_msg = "No removable drives found"
        dropdown_b.set(default_msg)
        dropdown_bench.set(default_msg)
        dropdown_repair.set(default_msg)
        dropdown_rename.set(default_msg)
        clear_bench_specs_display()
        
    physical_list = get_all_physical_usbs()
    dropdown_drive.configure(values=physical_list)
    if physical_list:
        dropdown_drive.set(physical_list[0])
    else:
        dropdown_drive.set("No physical disks found")
        
    status_label.configure(text="All connected drive lists updated.")

# ==========================================
#             CLONING ENGINE
# ==========================================

def browse_source_folder():
    """Opens a directory selection dialog and updates the entry box."""
    folder_selected = filedialog.askdirectory()
    if folder_selected:
        set_source_path(folder_selected)

def set_source_path(path):
    """Safely updates the source entry input box with a directory path."""
    entry_source_path.configure(state="normal")
    entry_source_path.delete(0, ctk.END)
    entry_source_path.insert(0, os.path.normpath(path))

def load_preset_to_input(preset_key):
    """Loads a saved preset path into the entry input."""
    preset_path = config[preset_key]["path"]
    if not preset_path or not os.path.isdir(preset_path):
        messagebox.showinfo("Preset Empty", "This preset is empty!\n\nTo save a path here:\n1. Input or Browse to a folder.\n2. Right-click the preset button.")
    else:
        set_source_path(preset_path)
        status_label.configure(text=f"Loaded Preset: {config[preset_key]['name']}")

def save_preset_from_input(preset_key, btn_widget):
    """Saves the current entry path as a preset, asking the user for a custom label."""
    current_path = entry_source_path.get().strip()
    if not current_path or not os.path.isdir(current_path):
        messagebox.showerror("Error", "Please input or browse to a valid folder before saving a preset!")
        return
        
    default_name = os.path.basename(os.path.normpath(current_path)) or "Root"
    
    custom_name = simpledialog.askstring(
        "Preset Name", 
        "Enter custom name for this preset:", 
        initialvalue=default_name,
        parent=root
    )
    
    if custom_name is None:
        return
        
    custom_name = custom_name.strip() or default_name
    
    config[preset_key]["path"] = current_path
    config[preset_key]["name"] = custom_name
    save_config(config)
    
    btn_widget.configure(text=custom_name)
    status_label.configure(text=f"Saved preset to: {custom_name}")
    messagebox.showinfo("Success", f"Preset saved!\n\nLabel: {custom_name}\nPath: {current_path}")

def clear_preset(preset_key, btn_widget):
    """Clears the preset from configuration and resets button text."""
    default_label = preset_key.replace("preset_", "P")
    config[preset_key]["path"] = ""
    config[preset_key]["name"] = default_label
    save_config(config)
    
    btn_widget.configure(text=default_label)
    status_label.configure(text=f"Cleared {preset_key.replace('_', ' ').title()}")
    messagebox.showinfo("Success", f"Preset cleared successfully!")

def show_preset_context_menu(event, preset_key, btn_widget):
    """Displays a right-click popup menu on preset buttons to Save or Clear."""
    menu = Menu(root, tearoff=0)
    menu.add_command(label="Save Current Path Here", command=lambda: save_preset_from_input(preset_key, btn_widget))
    menu.add_command(label="Clear Preset", command=lambda: clear_preset(preset_key, btn_widget))
    menu.add_separator()
    menu.add_command(label="Cancel")
    menu.tk_popup(event.x_root, event.y_root)

def run_mirror_clone():
    src = entry_source_path.get().strip()
    dst_selection = dropdown_b.get()

    if not src or not os.path.isdir(src):
        messagebox.showerror("Error", "Please enter, browse, or select a valid Preset Source Folder path.")
        return

    if dst_selection in ["Select Target USB...", "No removable drives found", ""]:
        messagebox.showerror("Error", "Please select a valid Target USB drive.")
        return

    dst = dst_selection.split(" ")[0]

    if os.path.abspath(src).lower() == os.path.abspath(dst).lower():
        messagebox.showwarning("Warning", "Source folder and Target drive cannot be the same place!")
        return

    confirm = messagebox.askyesno(
        "Continue?", 
        f"This will overwrite everything on {dst} to exactly match the contents of:\n\n{src}\n\nProceed?"
    )
    if not confirm:
        return

    btn_run.configure(state="disabled")
    btn_browse.configure(state="disabled")
    for btn in preset_buttons:
        btn.configure(state="disabled")
    btn_refresh.configure(state="disabled")
    entry_source_path.configure(state="disabled")
    dropdown_b.configure(state="disabled")
    progress_bar.set(0)
    status_label.configure(text="Analyzing files...")
    root.update()

    try:
        src_files = []
        for root_dir, _, files in os.walk(src):
            for file in files:
                src_files.append(os.path.join(root_dir, file))

        status_label.configure(text="Purging mismatched target files...")
        root.update()
        for root_dir, _, files in os.walk(dst, topdown=False):
            for file in files:
                dst_file_path = os.path.join(root_dir, file)
                rel_path = os.path.relpath(dst_file_path, dst)
                if not os.path.exists(os.path.join(src, rel_path)):
                    os.remove(dst_file_path)

        total_files = len(src_files)
        if total_files > 0:
            for index, src_file_path in enumerate(src_files):
                rel_path = os.path.relpath(src_file_path, src)
                dst_file_path = os.path.join(dst, rel_path)
                
                status_label.configure(text=f"Copying: {os.path.basename(src_file_path)} ({index+1}/{total_files})")
                os.makedirs(os.path.dirname(dst_file_path), exist_ok=True)
                
                if not os.path.exists(dst_file_path) or os.path.getmtime(src_file_path) != os.path.getmtime(dst_file_path):
                    shutil.copy2(src_file_path, dst_file_path)

                progress_bar.set((index + 1) / total_files)
                root.update()

        status_label.configure(text="Clone completed successfully!")
        messagebox.showinfo("Done", "Clone completed successfully!")

    except Exception as e:
        messagebox.showerror("Error", f"An error occurred: {str(e)}")
        status_label.configure(text="Clone failed.")

    finally:
        btn_run.configure(state="normal")
        btn_browse.configure(state="normal")
        for btn in preset_buttons:
            btn.configure(state="normal")
        btn_refresh.configure(state="normal")
        entry_source_path.configure(state="normal")
        dropdown_b.configure(state="normal")
        refresh_all_lists()

# ==========================================
#             FORMATTING ENGINE
# ==========================================

def run_format():
    disk_selection = dropdown_drive.get()
    fs_type = dropdown_fs.get()
    is_quick = checkbox_quick.get()

    if disk_selection in ["Select Target USB...", "No physical disks found", ""]:
        messagebox.showerror("Error", "Please select a valid physical disk.")
        return

    try:
        disk_number = disk_selection.split(":")[0].replace("Disk ", "").strip()
    except Exception:
        messagebox.showerror("Error", "Could not parse selected disk.")
        return

    confirm1 = messagebox.askyesno(
        "WARNING!", 
        f"You are formatting Physical Disk {disk_number} ({fs_type}).\n\n"
        "Any existing partitions on this "
        "physical drive will be destroyed and wiped clean.\n\n"
        "Are you sure you want to continue?"
    )
    if not confirm1:
        return

    btn_format.configure(state="disabled")
    btn_refresh.configure(state="disabled")
    dropdown_drive.configure(state="disabled")
    dropdown_fs.configure(state="disabled")
    
    status_label.configure(text=f"Wiping & Formatting Disk {disk_number}... (Please wait)")
    root.update()

    try:
        quick_arg = "-Quick" if is_quick else ""
        
        ps_script = (
            f"Clear-Disk -Number {disk_number} -RemoveData -RemoveOEM -Confirm:$false; "
            f"Initialize-Disk -Number {disk_number} -PartitionStyle GPT -Confirm:$false; "
            f"New-Partition -DiskNumber {disk_number} -AssignDriveLetter -UseMaximumSize | "
            f"Format-Volume -FileSystem {fs_type} -NewFileSystemLabel 'USB_DRIVE' {quick_arg} -Confirm:$false"
        )
        
        cmd = f'powershell -Command "{ps_script}"'
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        
        if result.returncode == 0:
            status_label.configure(text="Disk successfully formatted!")
            messagebox.showinfo("Success", f"Disk {disk_number} is ready for use!")
        else:
            raise Exception(result.stderr or result.stdout)

    except Exception as e:
        messagebox.showerror("Format Failed", f"An error occurred:\n{str(e)}")
        status_label.configure(text="Disk setup failed.")

    finally:
        btn_format.configure(state="normal")
        btn_refresh.configure(state="normal")
        dropdown_drive.configure(state="normal")
        dropdown_fs.configure(state="normal")
        refresh_all_lists()

# ==========================================
#             SPEED TEST & SPECS ENGINE
# ==========================================

def clear_bench_specs_display():
    """Resets UI labels when no valid USB drive is selected."""
    spec_fs_val.configure(text="--")
    spec_cap_val.configure(text="--")
    spec_health_val.configure(text="--", text_color="gray")
    write_speed_val.configure(text="-- MB/s")
    read_speed_val.configure(text="-- MB/s")

def update_selected_drive_specs(selection):
    """Instantly pulls specs and health details with dynamic MB/GB formatting."""
    if selection in ["Select Target USB...", "No removable drives found", ""]:
        clear_bench_specs_display()
        return

    drive_letter = selection.split(" ")[0]  
    clean_letter = drive_letter.replace("\\", "") 

    # 1. Parse File System, Size, and Free Space via psutil
    fs_type = "Unknown"
    capacity_str = "--"
    for part in psutil.disk_partitions(all=True):
        if part.mountpoint.lower() == drive_letter.lower():
            fs_type = part.fstype or "RAW"
            try:
                usage = psutil.disk_usage(part.mountpoint)
                total_formatted = format_bytes_to_smart_string(usage.total)
                free_formatted = format_bytes_to_smart_string(usage.free)
                capacity_str = f"{total_formatted} ({free_formatted} free)"
            except:
                pass
            break

    spec_fs_val.configure(text=fs_type)
    spec_cap_val.configure(text=capacity_str)

    # 2. Query Physical Partition Health status via quick PowerShell
    try:
        cmd = f'powershell -Command "(Get-Volume -DriveLetter {clean_letter[0]}).HealthStatus"'
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        health_status = result.stdout.strip()
        
        if health_status == "Healthy":
            spec_health_val.configure(text="Healthy ✅", text_color="#4CAF50")
        elif health_status in ["Warning", "Degraded"]:
            spec_health_val.configure(text="Warning ⚠️", text_color="#FFA000")
        elif health_status == "Unhealthy":
            spec_health_val.configure(text="Unhealthy ❌", text_color="#E53935")
        else:
            spec_health_val.configure(text="Unknown 🔍", text_color="gray")
    except:
        spec_health_val.configure(text="Unknown 🔍", text_color="gray")

def on_bench_dropdown_changed(value):
    """Callback when dropdown_bench selection is changed by the user."""
    update_selected_drive_specs(value)

def run_speed_test():
    target_selection = dropdown_bench.get()
    
    if target_selection in ["Select Target USB...", "No removable drives found", ""]:
        messagebox.showerror("Error", "Please select a valid removable USB partition to benchmark.")
        return
        
    drive_letter = target_selection.split(" ")[0]  
    test_filepath = os.path.join(drive_letter, "toolkit_benchmark_test.tmp")
    
    dummy_data = os.urandom(1024 * 1024) 
    
    write_speed_val.configure(text="Testing...")
    read_speed_val.configure(text="Waiting...")
    status_label.configure(text=f"Running speed test on {drive_letter}... Please wait.")
    
    btn_benchmark.configure(state="disabled")
    btn_refresh.configure(state="disabled")
    dropdown_bench.configure(state="disabled")
    root.update()
    
    try:
        # 1. WRITE TEST
        start_write = time.perf_counter()
        with open(test_filepath, "wb") as f:
            for _ in range(50):
                f.write(dummy_data)
            f.flush()
            os.fsync(f.fileno())  
        end_write = time.perf_counter()
        
        write_time = end_write - start_write
        write_speed = round(50 / write_time, 1)
        write_speed_val.configure(text=f"{write_speed} MB/s")
        root.update()
        
        # 2. READ TEST
        read_speed_val.configure(text="Testing...")
        root.update()
        
        start_read = time.perf_counter()
        with open(test_filepath, "rb") as f:
            while f.read(1024 * 1024):
                pass
        end_read = time.perf_counter()
        
        read_time = end_read - start_read
        read_speed = round(50 / read_time, 1)
        read_speed_val.configure(text=f"{read_speed} MB/s")
        status_label.configure(text="Speed test completed successfully.")
        
    except Exception as e:
        messagebox.showerror("Benchmark Error", f"Failed to test drive speeds:\n{str(e)}")
        write_speed_val.configure(text="Error")
        read_speed_val.configure(text="Error")
        status_label.configure(text="Benchmark failed.")
        
    finally:
        if os.path.exists(test_filepath):
            try:
                os.remove(test_filepath)
            except:
                pass
                
        btn_benchmark.configure(state="normal")
        btn_refresh.configure(state="normal")
        dropdown_bench.configure(state="normal")
        update_selected_drive_specs(dropdown_bench.get())

# ==========================================
#             REPAIR ENGINE (CHKDSK)
# ==========================================

def run_drive_repair():
    target_selection = dropdown_repair.get()
    
    if target_selection in ["Select Target USB...", "No removable drives found", ""]:
        messagebox.showerror("Error", "Please select a valid partition to repair.")
        return
        
    drive_letter = target_selection.split(" ")[0].replace("\\", "") 
    
    confirm = messagebox.askyesno(
        "Confirm Repair",
        f"This utility will temporarily lock {drive_letter} and run a file system scan (chkdsk /f /x).\n\n"
        "This checks for corruption, bad index sectors, and system flags, and automatically attempts repairs.\n\n"
        "Proceed?"
    )
    if not confirm:
        return
        
    btn_repair.configure(state="disabled")
    btn_refresh.configure(state="disabled")
    dropdown_repair.configure(state="disabled")
    status_label.configure(text=f"Running CHKDSK on {drive_letter}... Please wait (this can take up to 2 minutes)")
    root.update()
    
    try:
        cmd = f"chkdsk {drive_letter} /f /x"
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        
        if "Windows has scanned the file system and found no problems" in result.stdout or "Windows has made corrections to the file system" in result.stdout or result.returncode == 0:
            messagebox.showinfo("Repair Success", f"Scan Complete for {drive_letter}!\n\nDetails:\n{result.stdout[-800:]}")
            status_label.configure(text=f"Drive {drive_letter} repaired successfully.")
        else:
            messagebox.showwarning("Scan Finished", f"Scan ran with custom feedback:\n\n{result.stdout[-800:]}")
            status_label.configure(text="Drive scan complete.")
            
    except Exception as e:
        messagebox.showerror("Repair Error", f"An error occurred while repairing drive:\n{str(e)}")
        status_label.configure(text="Repair execution failed.")
        
    finally:
        btn_repair.configure(state="normal")
        btn_refresh.configure(state="normal")
        dropdown_repair.configure(state="normal")
        refresh_all_lists()

# ==========================================
#             RENAME ENGINE
# ==========================================

def run_volume_rename():
    target_selection = dropdown_rename.get()
    new_label = entry_new_label.get().strip()
    
    if target_selection in ["Select Target USB...", "No removable drives found", ""]:
        messagebox.showerror("Error", "Please select a valid USB partition to rename.")
        return
        
    if not new_label:
        messagebox.showerror("Error", "Please input a valid target volume name.")
        return
        
    drive_letter = target_selection.split(" ")[0].replace("\\", "") 
    
    btn_rename.configure(state="disabled")
    btn_refresh.configure(state="disabled")
    dropdown_rename.configure(state="disabled")
    status_label.configure(text=f"Renaming {drive_letter} to '{new_label}'...")
    root.update()
    
    try:
        cmd = f'powershell -Command "Set-Volume -DriveLetter {drive_letter[0]} -NewFileSystemLabel \'{new_label}\'"'
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        
        if result.returncode == 0:
            status_label.configure(text=f"Drive successfully renamed to '{new_label}'!")
            messagebox.showinfo("Success", f"Drive {drive_letter} has been renamed to '{new_label}'!")
            entry_new_label.delete(0, ctk.END)
        else:
            raise Exception(result.stderr or result.stdout)
            
    except Exception as e:
        messagebox.showerror("Rename Failed", f"Could not rename drive volume:\n{str(e)}")
        status_label.configure(text="Rename operation failed.")
        
    finally:
        btn_rename.configure(state="normal")
        btn_refresh.configure(state="normal")
        dropdown_rename.configure(state="normal")
        refresh_all_lists()


# ==========================================
#             GUI LAYOUT DESIGN
# ==========================================

root = ctk.CTk()
root.title("USB Toolkit")
root.geometry("620x450")  
root.resizable(False, False)

tabview = ctk.CTkTabview(root, width=580, height=310)  
tabview.place(x=20, y=10)

tab_cloner = tabview.add("Clone")
tab_formatter = tabview.add("Format")
tab_benchmark = tabview.add("Benchmark")
tab_repair = tabview.add("Repair")
tab_renamer = tabview.add("Rename")

# --- TAB 1: CLONER ---
ctk.CTkLabel(tab_cloner, text="Source Folder:", font=("Arial", 12, "bold")).place(x=15, y=15)
entry_source_path = ctk.CTkEntry(tab_cloner, placeholder_text="Browse, load preset, or right-click to manage", width=350)  
entry_source_path.place(x=120, y=15)

btn_browse = ctk.CTkButton(tab_cloner, text="Browse...", width=75, font=("Arial", 11), command=browse_source_folder)
btn_browse.place(x=480, y=15)

preset_buttons = []
preset_slots = [
    ("preset_1", 120),
    ("preset_2", 206),  
    ("preset_3", 292),  
    ("preset_4", 378),  
    ("preset_5", 464)   
]

ctk.CTkLabel(tab_cloner, text="Presets:", font=("Arial", 11, "bold"), text_color="gray").place(x=15, y=55)

for key, x_pos in preset_slots:
    btn_text = config[key]["name"] if config[key]["name"] else key.replace("preset_", "P")
    btn = ctk.CTkButton(
        tab_cloner, 
        text=btn_text, 
        width=80,  
        height=22, 
        font=("Arial", 10),
        fg_color="#2B2B2B",
        hover_color="#1F1F1F"
    )
    btn.place(x=x_pos, y=55)
    btn.configure(command=lambda k=key: load_preset_to_input(k))
    btn.bind("<Button-3>", lambda event, k=key, b=btn: show_preset_context_menu(event, k, b))
    preset_buttons.append(btn)

ctk.CTkLabel(tab_cloner, text="Target USB:", font=("Arial", 12, "bold")).place(x=15, y=105)
dropdown_b = ctk.CTkComboBox(tab_cloner, values=[], width=435)  
dropdown_b.place(x=120, y=105)

progress_bar = ctk.CTkProgressBar(tab_cloner, width=540)  
progress_bar.set(0)
progress_bar.place(x=15, y=160)

btn_run = ctk.CTkButton(tab_cloner, text="CLONE USB", font=("Arial", 13, "bold"), height=35, width=220, command=run_mirror_clone)
btn_run.place(x=175, y=200)


# --- TAB 2: FORMATTER ---
ctk.CTkLabel(tab_formatter, text="Select Physical Disk:", font=("Arial", 12, "bold")).place(x=20, y=25)
dropdown_drive = ctk.CTkComboBox(tab_formatter, values=[], width=340)  
dropdown_drive.place(x=180, y=25)

ctk.CTkLabel(tab_formatter, text="File System Format:", font=("Arial", 12, "bold")).place(x=20, y=85)
dropdown_fs = ctk.CTkComboBox(tab_formatter, values=["exFAT", "NTFS", "FAT32"], width=180)  
dropdown_fs.set("NTFS") 
dropdown_fs.place(x=180, y=85)

# Quick Format Checkbox Option
checkbox_quick = ctk.CTkCheckBox(tab_formatter, text="Quick Format", font=("Arial", 11, "bold"))
checkbox_quick.select()  
checkbox_quick.place(x=180, y=130)

btn_format = ctk.CTkButton(
    tab_formatter, 
    text="FORMAT DRIVE", 
    fg_color="#D32F2F",    
    hover_color="#B71C1C", 
    font=("Arial", 13, "bold"), 
    height=35, 
    width=220, 
    command=run_format
)
btn_format.place(x=175, y=180)


# --- TAB 3: BENCHMARK ---
ctk.CTkLabel(tab_benchmark, text="Select USB:", font=("Arial", 12, "bold")).place(x=20, y=25)
dropdown_bench = ctk.CTkComboBox(tab_benchmark, values=[], width=340, command=on_bench_dropdown_changed)
dropdown_bench.place(x=180, y=25)

# Hardware Specifications Frame
specs_frame = ctk.CTkFrame(tab_benchmark, width=500, height=55, fg_color="#1E1E1E")
specs_frame.place(x=35, y=65)

ctk.CTkLabel(specs_frame, text="File System:", font=("Arial", 10, "bold"), text_color="gray").place(x=15, y=4)
spec_fs_val = ctk.CTkLabel(specs_frame, text="--", font=("Arial", 11, "bold"), text_color="white")
spec_fs_val.place(x=15, y=24)

ctk.CTkLabel(specs_frame, text="Storage Capacity:", font=("Arial", 10, "bold"), text_color="gray").place(x=150, y=4)
spec_cap_val = ctk.CTkLabel(specs_frame, text="--", font=("Arial", 11, "bold"), text_color="white")
spec_cap_val.place(x=150, y=24)

ctk.CTkLabel(specs_frame, text="Partition Health Status:", font=("Arial", 10, "bold"), text_color="gray").place(x=340, y=4)
spec_health_val = ctk.CTkLabel(specs_frame, text="--", font=("Arial", 11, "bold"), text_color="white")
spec_health_val.place(x=340, y=24)

# Dynamic 2-column speed frame
result_frame = ctk.CTkFrame(tab_benchmark, width=500, height=65, fg_color="#212121")
result_frame.place(x=35, y=125)

ctk.CTkLabel(result_frame, text="Write Speed:", font=("Arial", 11, "bold"), text_color="gray").place(x=65, y=5)
write_speed_val = ctk.CTkLabel(result_frame, text="-- MB/s", font=("Arial", 18, "bold"), text_color="#2196F3")
write_speed_val.place(x=65, y=25)

ctk.CTkLabel(result_frame, text="Read Speed:", font=("Arial", 11, "bold"), text_color="gray").place(x=300, y=5)
read_speed_val = ctk.CTkLabel(result_frame, text="-- MB/s", font=("Arial", 18, "bold"), text_color="#2196F3")
read_speed_val.place(x=300, y=25)

btn_benchmark = ctk.CTkButton(
    tab_benchmark, 
    text="START BENCHMARK", 
    font=("Arial", 12, "bold"), 
    height=32, 
    width=320, 
    command=run_speed_test
)
btn_benchmark.place(x=125, y=200)


# --- TAB 4: REPAIR ---
ctk.CTkLabel(tab_repair, text="Select USB:", font=("Arial", 12, "bold")).place(x=20, y=25)
dropdown_repair = ctk.CTkComboBox(tab_repair, values=[], width=340)  
dropdown_repair.place(x=180, y=25)

info_repair_frame = ctk.CTkFrame(tab_repair, width=500, height=80, fg_color="#1E1E1E")
info_repair_frame.place(x=35, y=75)

ctk.CTkLabel(
    info_repair_frame, 
    text="USB Drive Repair Utility (CHKDSK /F /X)", 
    font=("Arial", 11, "bold"), 
    text_color="#FFA000"
).place(x=15, y=10)

ctk.CTkLabel(
    info_repair_frame, 
    text="This utility forcibly dismounts the selected volume and runs a complete\nrepair pass to patch dirty system bits, correct indexes, and recover raw errors.", 
    font=("Arial", 10), 
    text_color="gray",
    justify="left"
).place(x=15, y=32)

btn_repair = ctk.CTkButton(
    tab_repair, 
    text="RUN USB REPAIR", 
    fg_color="#388E3C",    
    hover_color="#2E7D32", 
    font=("Arial", 13, "bold"), 
    height=35, 
    width=240, 
    command=run_drive_repair
)
btn_repair.place(x=165, y=180)


# --- TAB 5: RENAMER ---
ctk.CTkLabel(tab_renamer, text="Select USB:", font=("Arial", 12, "bold")).place(x=20, y=25)
dropdown_rename = ctk.CTkComboBox(tab_renamer, values=[], width=340)  
dropdown_rename.place(x=180, y=25)

ctk.CTkLabel(tab_renamer, text="New Volume Label:", font=("Arial", 12, "bold")).place(x=20, y=85)
entry_new_label = ctk.CTkEntry(tab_renamer, placeholder_text="e.g., BACKUP_DRIVE", width=340)
entry_new_label.place(x=180, y=85)

btn_rename = ctk.CTkButton(
    tab_renamer, 
    text="APPLY NEW NAME", 
    font=("Arial", 13, "bold"), 
    height=35, 
    width=220, 
    command=run_volume_rename
)
btn_rename.place(x=175, y=165)


# ==========================================
#         GLOBAL LOWER CONTROLS
# ==========================================

# Clean, unified Refresh Button (extended to center nicely now that Cog is gone)
btn_refresh = ctk.CTkButton(
    root, 
    text="SCAN & REFRESH ALL DRIVES", 
    font=("Arial", 12, "bold"), 
    width=440, 
    height=35, 
    command=refresh_all_lists
)
btn_refresh.place(x=90, y=335)

status_label = ctk.CTkLabel(root, text="Ready...", font=("Arial", 11), anchor="center", justify="center", width=580)
status_label.place(x=20, y=395)

# Fetch drive information on startup
refresh_all_lists()

root.mainloop()
