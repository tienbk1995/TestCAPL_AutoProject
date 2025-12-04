import os
import html
import json
import xml.etree.ElementTree as ET
import re
import time
from datetime import datetime
from tkinter import Tk, filedialog, scrolledtext, messagebox, Frame, Button, Label, Menu, Toplevel, Checkbutton, IntVar, Canvas
from tkinter import ttk

BASE_DIR = "./output"

# Tạo thư mục output nếu không tồn tại
if not os.path.exists(BASE_DIR):
    os.makedirs(BASE_DIR)

# Config file
CONFIG_FILE = "config.json"

def load_config():
    """Load config từ JSON file"""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    # Nếu file không tồn tại, tạo mới với config mặc định
    default_config = {
        "ignored_shapes": ["cylinder3"],
        "shapes": [
            "cylinder3",
            "circle",
            "ellipse",
            "rectangle",
            "diamond",
            "triangle",
            "parallelogram",
            "hexagon",
            "pentagon",
            "star",
            "cloud",
            "actor",
            "callout"
        ]
    }
    save_config(default_config)
    return default_config

def save_config(config):
    """Save config vào JSON file"""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

def load_shapes():
    """Load available shapes từ config"""
    return config.get("shapes", [
        "cylinder3",
        "circle",
        "ellipse",
        "rectangle",
        "diamond",
        "triangle",
        "parallelogram",
        "hexagon",
        "pentagon",
        "star",
        "cloud",
        "actor",
        "callout"
    ])

# Load config khi khởi động
config = load_config()
available_shapes_list = load_shapes()

def get_pages_from_drawio(file_path):
    """Extract all page names from drawio file"""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        root = ET.fromstring(content)
        pages = []
        for diagram in root.findall(".//diagram"):
            page_name = diagram.get("name", "Untitled")
            page_id = diagram.get("id", "")
            pages.append((page_name, page_id, diagram))
        
        return pages
    except Exception as e:
        print(f"Error reading pages: {e}")
        return []

def get_name(cell):
    """Extract and clean cell name from HTML value"""
    val = cell.get("value") or ""
    val = html.unescape(val)
    val = re.sub(r"&lt;div&gt;", "\n", val)
    val = re.sub(r"&lt;/div&gt;", "", val)
    val = re.sub(r"<.*?>", "", val)
    return val.strip()

def is_cylinder3_shape(cell):
    """Check if cell has cylinder3 shape style"""
    style = cell.get("style") or ""
    return "shape=cylinder3" in style

def is_ignored_shape(cell):
    """Check if cell shape is in ignored list"""
    style = cell.get("style") or ""
    ignored_shapes = config.get("ignored_shapes", ["cylinder3"])
    for shape in ignored_shapes:
        if f"shape={shape}" in style:
            return True
    return False

def build_paths(node_id, path_so_far, vertices, parent_to_children):
    """Build file/folder paths from diagram structure"""
    cell = vertices[node_id]
    
    # Bỏ qua cell có shape được cấu hình ignore
    if is_ignored_shape(cell):
        return []
    
    name = get_name(cell)
    if not name:
        return []

    lines = [line.strip() for line in name.splitlines() if line.strip()]
    paths = []

    if len(lines) == 1:
        full_path = os.path.join(path_so_far, lines[0])
        is_file = "." in lines[0]
        paths.append((full_path, is_file))
        if not is_file:
            for child_id in parent_to_children.get(node_id, []):
                if child_id in vertices:
                    paths.extend(build_paths(child_id, full_path, vertices, parent_to_children))
    else:
        folder_path = path_so_far
        for line in lines:
            full_path = os.path.join(folder_path, line)
            is_file = "." in line
            paths.append((full_path, is_file))
    return paths

def create_paths(all_paths):
    """Tạo các folder và file từ danh sách paths (vào BASE_DIR)"""
    return create_paths_with_base(all_paths, BASE_DIR)

def create_paths_with_base(all_paths, base_dir):
    """Tạo các folder và file từ danh sách paths vào base_dir"""
    try:
        for path, is_file in all_paths:
            full_path = os.path.join(base_dir, path)
            
            if is_file:
                # Tạo folder chứa file nếu chưa tồn tại
                dir_path = os.path.dirname(full_path)
                if dir_path and not os.path.exists(dir_path):
                    os.makedirs(dir_path)
                # Tạo file nếu chưa tồn tại
                if not os.path.exists(full_path):
                    # Kiểm tra extension và thêm nội dung mặc định
                    file_ext = os.path.splitext(full_path)[1].lower()
                    if file_ext in ['.cin', '.can']:
                        current_time = datetime.now().strftime("%Y %m %d")
                        content = f"""/*@!Encoding:1252*/\n
/* Generated by d2c tool for airbag CAPL CANoe {current_time}*/
"""
                        with open(full_path, 'w', encoding='utf-8') as f:
                            f.write(content)
                    else:
                        open(full_path, 'a').close()
            else:
                # Tạo folder
                if not os.path.exists(full_path):
                    os.makedirs(full_path)
    except Exception as e:
        return f"❌ Error creating paths: {str(e)}"
    return "✅ Folders and files created successfully!"

def find_module_folder(module_name):
    """Find module folder by name in output directory
    
    Returns:
        Tuple: (folder_path, error_message)
        - If found exactly 1: (full_path, None)
        - If found multiple: (None, error message)
        - If not found: (None, error message)
    """
    if not os.path.exists(BASE_DIR):
        return None, f"Output directory '{BASE_DIR}' not found!"
    
    found_paths = []
    for root, dirs, files in os.walk(BASE_DIR):
        for dir_name in dirs:
            if dir_name == module_name:
                found_paths.append(os.path.join(root, dir_name))
    
    if len(found_paths) == 0:
        return None, f"Module folder '{module_name}' not found in output directory!"
    elif len(found_paths) > 1:
        return None, f"Multiple folders named '{module_name}' found:\n" + "\n".join(found_paths) + "\nPlease make folder name unique!"
    else:
        return found_paths[0], None

def process_html_file(file_path, diagram_element=None, root_folder=None):
    """Process HTML or DRAWIO file and generate report
    
    Args:
        file_path: Path to diagram file
        diagram_element: XML element of diagram (optional)
        root_folder: For Structure Module, this is the root folder name (optional)
    """
    start_time = time.time()
    try:
        # Nếu không pass diagram_element, đọc từ file
        if diagram_element is None:
            with open(file_path, "r", encoding="utf-8") as f:
                file_content = f.read()

            # Xử lý file .drawio (XML trực tiếp)
            if file_path.endswith('.drawio'):
                xml_text = file_content
            # Xử lý file .html (tìm data-mxgraph)
            else:
                match = re.search(r'data-mxgraph="([^"]+)"', file_content)
                if not match:
                    return "❌ Error: data-mxgraph not found in HTML file", False

                data_mxgraph_encoded = match.group(1)
                data_mxgraph_json = html.unescape(data_mxgraph_encoded)
                data_mxgraph = json.loads(data_mxgraph_json)
                xml_text = data_mxgraph["xml"]

            root = ET.fromstring(xml_text)
        else:
            # Sử dụng diagram_element được truyền vào
            root = diagram_element.find(".//mxGraphModel")
            if root is None:
                root = ET.Element("root")

        id_to_cell = {cell.get("id"): cell for cell in root.findall(".//mxCell")}
        vertices = {cid: c for cid, c in id_to_cell.items() if c.get("vertex") == "1"}
        edges = [c for c in id_to_cell.values() if c.get("edge") == "1"]

        parent_to_children = {}
        child_to_parent = {}
        for edge in edges:
            source = edge.get("source")
            target = edge.get("target")
            if source and target:
                parent_to_children.setdefault(source, []).append(target)
                child_to_parent[target] = source

        root_nodes = [vid for vid in vertices.keys() if vid not in child_to_parent]

        all_paths = []
        for root_id in root_nodes:
            all_paths.extend(build_paths(root_id, "", vertices, parent_to_children))

        # Nếu là Structure Module, kiểm tra module folder tồn tại
        # Path trong diagram đã bắt đầu từ PageName rồi (root folder)
        module_folder_path = None
        working_dir = BASE_DIR  # Thư mục làm việc mặc định
        
        if root_folder:
            module_folder_path, error_msg = find_module_folder(root_folder)
            if error_msg:
                elapsed_time = time.time() - start_time
                return f"❌ Error: {error_msg}\n⏱️  Execution time: {elapsed_time:.2f}s", False
            
            # Xóa root_folder khỏi path vì ta sẽ gen vào folder module
            # Path trong diagram: PageName/core_configure/ -> Thành: core_configure/
            all_paths = [(path[len(root_folder):].lstrip("/").lstrip("\\"), is_file) 
                        for path, is_file in all_paths 
                        if path.startswith(root_folder)]
            
            # Set working_dir thành folder module
            working_dir = module_folder_path

        # Tạo tất cả các folder và file từ diagram (vào working_dir)
        create_result = create_paths_with_base(all_paths, working_dir)
        
        # Convert HTML paths to set for easy checking
        html_items = set()
        for path, is_file in all_paths:
            full_path = os.path.join(working_dir, path).replace("\\", "/")
            html_items.add(full_path)

        # Generate report
        report_text = ""
        current_time = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        report_text += f"📅 Execution Time: {current_time}\n"
        report_text += create_result + "\n"
        report_text += "=" * 60 + "\n"
        report_text += "CHECK: Files/folders on disk but NOT in diagram\n"
        report_text += "=" * 60 + "\n"

        missing_count = 0
        
        # Xác định phạm vi kiểm tra
        check_dir = module_folder_path if module_folder_path else BASE_DIR
        
        for root_dir, dirs, files in os.walk(check_dir):
            # Check files
            for file in files:
                file_path = os.path.join(root_dir, file).replace("\\", "/")
                if file_path not in html_items:
                    report_text += f"❌ EXTRA FILE: {file_path}\n"
                    missing_count += 1
            
            # Check folders
            for dir_name in dirs:
                dir_path = os.path.join(root_dir, dir_name).replace("\\", "/")
                has_html_content = any(item.startswith(dir_path + "/") for item in html_items)
                if not has_html_content and dir_path not in html_items:
                    report_text += f"❌ EXTRA FOLDER: {dir_path}/\n"
                    missing_count += 1

        report_text += "=" * 60 + "\n"
        if missing_count == 0:
            elapsed_time = time.time() - start_time
            report_text += f"✅ All files/folders in 'output' are defined in diagram!\n"
            report_text += f"⏱️  Execution time: {elapsed_time:.2f}s"
            return report_text, True
        else:
            elapsed_time = time.time() - start_time
            report_text += f"⚠️  Found {missing_count} items not defined in diagram\n"
            report_text += f"⏱️  Execution time: {elapsed_time:.2f}s"
            return report_text, False

    except Exception as e:
        elapsed_time = time.time() - start_time
        return f"❌ Error: {str(e)}\n⏱️  Execution time: {elapsed_time:.2f}s", False

# Global variables
current_file = None
pages_data = []

def open_settings():
    """Open settings dialog"""
    settings_window = Toplevel(main_window)
    settings_window.title("Settings")
    settings_window.geometry("400x500")
    settings_window.resizable(True, True)
    
    # Title
    title_label = Label(settings_window, text="Select shapes to IGNORE:", font=("Arial", 12, "bold"))
    title_label.pack(pady=10)
    
    # Description
    desc_label = Label(settings_window, text="Cells with these shapes will NOT be\nincluded when generating files/folders", 
                       font=("Arial", 9), fg="gray")
    desc_label.pack(pady=5)
    
    # Separator
    separator = ttk.Separator(settings_window, orient="horizontal")
    separator.pack(fill="x", pady=10)
    
    # Create a frame with scrollbar
    main_frame = Frame(settings_window)
    main_frame.pack(fill="both", expand=True, padx=10, pady=10)
    
    # Create canvas and scrollbar
    canvas = Canvas(main_frame, bg="white")
    scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
    scrollable_frame = Frame(canvas, bg="white")
    
    scrollable_frame.bind(
        "<Configure>",
        lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
    )
    
    canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    
    # Pack canvas and scrollbar
    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    
    # Mouse wheel scrolling
    def on_mousewheel(event):
        canvas.yview_scroll(int(-1*(event.delta/120)), "units")
    canvas.bind_all("<MouseWheel>", on_mousewheel)
    
    # Store checkbox variables
    shape_vars = {}
    ignored_shapes = config.get("ignored_shapes", ["cylinder3"])
    
    for shape in available_shapes_list:
        var = IntVar(value=1 if shape in ignored_shapes else 0)
        shape_vars[shape] = var
        cb = Checkbutton(scrollable_frame, text=shape, variable=var, font=("Arial", 10), bg="white")
        cb.pack(anchor="w", pady=5)
    
    # Separator
    separator2 = ttk.Separator(settings_window, orient="horizontal")
    separator2.pack(fill="x", pady=10)
    
    # Buttons frame
    buttons_frame = Frame(settings_window)
    buttons_frame.pack(fill="x", padx=10, pady=10)
    
    def save_settings():
        """Save settings and close"""
        ignored = [shape for shape, var in shape_vars.items() if var.get() == 1]
        config["ignored_shapes"] = ignored
        save_config(config)
        messagebox.showinfo("Success", "Settings saved successfully!")
        settings_window.destroy()
    
    save_btn = Button(buttons_frame, text="Save", command=save_settings, 
                     bg="#4CAF50", fg="white", font=("Arial", 10), padx=15, pady=5)
    save_btn.pack(side="left", padx=5)
    
    close_btn = Button(buttons_frame, text="Cancel", command=settings_window.destroy,
                      bg="#f44336", fg="white", font=("Arial", 10), padx=15, pady=5)
    close_btn.pack(side="left", padx=5)

def open_help():
    """Open help dialog"""
    help_window = Toplevel(main_window)
    help_window.title("Help")
    help_window.geometry("500x300")
    help_window.resizable(False, False)
    
    help_text = """
D2C - Diagram to Code Generator

Version: 1.0

Description:
This tool generates folder and file structures from DrawIO diagrams.

Features:
- Support for .drawio and .html files
- Multiple pages support
- Configurable shape filtering
- Real-time execution time display

How to use:
1. Click "Browse Diagram File" to select a .drawio or .html file
2. Select diagram type and page
3. Click "Generate" to create the structure
4. Review the report for any warnings

Settings:
- Go to Menu > Settings to configure which shapes to ignore
- Cells with ignored shapes will not be included in generation

Support:
For more information, visit the project repository.
    """
    
    text_widget_help = scrolledtext.ScrolledText(help_window, wrap="word", font=("Courier", 10), bg="#f0f0f0")
    text_widget_help.pack(fill="both", expand=True, padx=10, pady=10)
    text_widget_help.insert(1.0, help_text)
    text_widget_help.config(state="disabled")

def browse_file():
    """Open file dialog and process file"""
    global current_file, pages_data
    
    diagram_file = filedialog.askopenfilename(
        title="Chọn file Diagram (.drawio hoặc .html)",
        filetypes=[("DRAWIO files", "*.drawio"), ("HTML files", "*.html"), ("All files", "*.*")]
    )
    
    if diagram_file:
        current_file = diagram_file
        file_label.config(text=f"Selected: {diagram_file}")
        
        # Load pages if drawio file
        if diagram_file.endswith('.drawio'):
            pages_data = get_pages_from_drawio(diagram_file)
            page_names = [name for name, _, _ in pages_data]
            page_combo.config(values=page_names)
            if page_names:
                page_combo.set(page_names[0])
        else:
            pages_data = []
            page_combo.config(values=["Default"])
            page_combo.set("Default")
        
        # Enable generate button
        generate_btn.config(state="normal")
        
        # Clear report
        text_widget.config(state="normal")
        text_widget.delete(1.0, "end")
        text_widget.insert(1.0, "Ready to generate. Select diagram type and page, then click 'Generate'")
        text_widget.config(state="disabled")

def on_generate():
    """Generate files based on selected options"""
    if not current_file:
        messagebox.showwarning("Warning", "Please select a diagram file first!")
        return
    
    diagram_type = diagram_type_combo.get()
    page_name = page_combo.get()
    
    # Get the diagram element
    diagram_element = None
    if current_file.endswith('.drawio') and pages_data:
        for name, _, diagram in pages_data:
            if name == page_name:
                diagram_element = diagram
                break
    
    # Determine root_folder based on diagram type
    root_folder = None
    if diagram_type == "Structure Module":
        root_folder = page_name
    
    report_text, is_success = process_html_file(current_file, diagram_element, root_folder)
    
    # Update text widget
    text_widget.config(state="normal")
    text_widget.delete(1.0, "end")
    text_widget.insert(1.0, report_text)
    text_widget.config(state="disabled")

# Create main window
main_window = Tk()
main_window.title("D2C - Diagram to Code Generator")
main_window.geometry("900x700")

# Create menu bar
menu_bar = Menu(main_window)
main_window.config(menu=menu_bar)

# Menu - Settings
menu_menu = Menu(menu_bar, tearoff=0)
menu_bar.add_cascade(label="Menu", menu=menu_menu)
menu_menu.add_command(label="Settings", command=open_settings)
menu_menu.add_separator()
menu_menu.add_command(label="Exit", command=main_window.quit)

# Help menu
help_menu = Menu(menu_bar, tearoff=0)
menu_bar.add_cascade(label="Help", menu=help_menu)
help_menu.add_command(label="About", command=open_help)

# Top frame for button and label
top_frame = Frame(main_window)
top_frame.pack(fill="x", padx=10, pady=10)

# Browse button
browse_btn = Button(top_frame, text="📁 Browse Diagram File", command=browse_file, 
                    font=("Arial", 12), bg="#4CAF50", fg="white", padx=15, pady=8)
browse_btn.pack(side="left", padx=5)

# File label
file_label = Label(top_frame, text="No file selected", font=("Arial", 10), fg="gray")
file_label.pack(side="left", padx=10)

# Separator
separator = ttk.Separator(main_window, orient="horizontal")
separator.pack(fill="x", padx=10)

# Options frame
options_frame = Frame(main_window)
options_frame.pack(fill="x", padx=10, pady=10)

# Diagram type label
diagram_type_label = Label(options_frame, text="Diagram Type:", font=("Arial", 10))
diagram_type_label.pack(side="left", padx=5)

# Diagram type combo
# Diagram type combo
diagram_type_combo = ttk.Combobox(options_frame, values=["Structure Project", "Structure Module"], state="readonly", width=20)
diagram_type_combo.set("Structure Project")
diagram_type_combo.pack(side="left", padx=5)

# Page label
page_label = Label(options_frame, text="Select Page:", font=("Arial", 10))
page_label.pack(side="left", padx=5)

# Page combo
page_combo = ttk.Combobox(options_frame, values=["No file selected"], state="readonly", width=20)
page_combo.set("No file selected")
page_combo.pack(side="left", padx=5)

# Generate button
generate_btn = Button(options_frame, text="🚀 Generate", command=on_generate, 
                      font=("Arial", 11), bg="#2196F3", fg="white", padx=15, pady=5, state="disabled")
generate_btn.pack(side="left", padx=10)

# Separator
separator2 = ttk.Separator(main_window, orient="horizontal")
separator2.pack(fill="x", padx=10)

# Report label
report_label = Label(main_window, text="Report:", font=("Arial", 11, "bold"), justify="left")
report_label.pack(anchor="w", padx=10, pady=(10, 5))

# Text widget with scrollbar
text_widget = scrolledtext.ScrolledText(main_window, wrap="word", font=("Courier", 10))
text_widget.pack(fill="both", expand=True, padx=10, pady=10)
text_widget.insert(1.0, "Click 'Browse Diagram File' to get started...")
text_widget.config(state="disabled")

main_window.mainloop()
