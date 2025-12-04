import os
import re
import argparse
import sys
import shutil
from pathlib import Path
from datetime import datetime
# TBD
def find_cin_file(root_dir, cin_filename):
    """Find .cin file in the entire directory tree"""
    for root, dirs, files in os.walk(root_dir):
        if cin_filename in files:
            return os.path.join(root, cin_filename)
    return None

def get_relative_path(from_file, to_file):
    """Calculate relative path"""
    from_dir = os.path.dirname(from_file)
    rel_path = os.path.relpath(to_file, from_dir)
    return rel_path.replace('\\', '/')

def get_inc_filename(can_filename):
    """Generate _inc.cin filename from .can filename"""
    base_name = os.path.splitext(can_filename)[0]
    return f"{base_name}_inc.cin"

def create_backup(file_path, backup_folder):
    """Create backup of a file"""
    if not backup_folder:
        return None
    
    try:
        # Create backup folder if it doesn't exist
        os.makedirs(backup_folder, exist_ok=True)
        
        # Get relative path from current directory to maintain structure
        rel_path = os.path.relpath(file_path)
        backup_path = os.path.join(backup_folder, rel_path)
        
        # Create subdirectories if needed
        backup_dir = os.path.dirname(backup_path)
        os.makedirs(backup_dir, exist_ok=True)
        
        # Copy file to backup location
        shutil.copy2(file_path, backup_path)
        return backup_path
    except Exception as e:
        print(f"   ⚠️  Warning: Could not backup {file_path}: {e}")
        return None

def extract_includes_block(content):
    """Extract includes block and return includes list + remaining content + block position"""
    # Pattern to match includes block
    includes_pattern = r'includes\s*\{([^}]*)\}'
    
    match = re.search(includes_pattern, content, re.DOTALL)
    if match:
        includes_content = match.group(1)
        # Extract individual #include statements
        include_pattern = r'#include\s*"([^"]+\.cin)"'
        includes_list = re.findall(include_pattern, includes_content)
        
        # Remove the entire includes block from content
        content_without_includes = re.sub(includes_pattern, '', content, flags=re.DOTALL)
        
        return includes_list, content_without_includes.strip(), match.start(), match.end()
    else:
        # No includes block found, look for standalone #includes
        include_pattern = r'#include\s*"([^"]+\.cin)"'
        includes_list = re.findall(include_pattern, content)
        
        # Remove standalone includes
        content_without_includes = re.sub(r'#include\s*"[^"]+\.cin"\s*\n?', '', content)
        
        return includes_list, content_without_includes.strip(), None, None

def create_includes_block(includes_list):
    """Create includes block with given includes (with proper formatting)"""
    if not includes_list:
        return ""
    
    includes_content = "includes\n{\n"
    for include in includes_list:
        includes_content += f'\t#include "{include}"\n'
    includes_content += "}"
    
    return includes_content

def update_can_file_includes(original_content, target_includes):
    """Update includes in .can file, preserving exact position of includes block"""
    
    # First try to find includes{} block
    includes_pattern = r'(includes\s*\{)([^}]*)(})'
    match = re.search(includes_pattern, original_content, re.DOTALL)
    
    if match:
        # Replace existing includes{} block content at exact position
        def replace_includes_content(match_obj):
            prefix = match_obj.group(1)  # "includes\n{"
            suffix = match_obj.group(3)  # "}"
            
            # Create new includes content
            new_content = "\n"
            for include in target_includes:
                new_content += f'\t#include "{include}"\n'
            
            return prefix + new_content + suffix
        
        updated_content = re.sub(includes_pattern, replace_includes_content, original_content, flags=re.DOTALL)
        
    else:
        # No includes{} block, look for standalone #includes
        standalone_pattern = r'#include\s*"[^"]+\.cin"'
        matches = list(re.finditer(standalone_pattern, original_content))
        
        if matches:
            # Find the range of all standalone includes
            first_include_pos = matches[0].start()
            
            # Find the end of the last include line
            last_include_line_end = first_include_pos
            for match in matches:
                line_end = original_content.find('\n', match.end())
                if line_end == -1:
                    line_end = len(original_content)
                else:
                    line_end += 1  # Include the newline
                last_include_line_end = max(last_include_line_end, line_end)
            
            # Create new includes block
            new_includes_block = create_includes_block(target_includes)
            
            # Replace all standalone includes with includes{} block
            updated_content = (
                original_content[:first_include_pos] +
                new_includes_block +
                original_content[last_include_line_end:]
            )
        else:
            # No includes found, add at appropriate position
            # Try to find a good position (after initial comments/encoding, before main content)
            lines = original_content.split('\n')
            insert_pos = 0
            
            # Skip encoding header and initial comments
            for i, line in enumerate(lines):
                stripped = line.strip()
                if (stripped and 
                    not stripped.startswith('//') and 
                    not stripped.startswith('/*') and
                    not stripped.startswith('*') and
                    '!Encoding:' not in stripped):
                    insert_pos = i
                    break
            else:
                # If no main content found, add at end
                insert_pos = len(lines)
            
            new_includes_block = create_includes_block(target_includes)
            
            if insert_pos < len(lines):
                before_lines = lines[:insert_pos]
                after_lines = lines[insert_pos:]
                
                # Add empty line before includes if previous line is not empty
                if before_lines and before_lines[-1].strip():
                    before_lines.append('')
                
                # Add empty line after includes if next line is not empty
                if after_lines and after_lines[0].strip():
                    after_lines.insert(0, '')
                
                updated_content = '\n'.join(before_lines + [new_includes_block] + after_lines)
            else:
                # Add at end
                if original_content.strip():
                    updated_content = f"{original_content}\n\n{new_includes_block}"
                else:
                    updated_content = new_includes_block
    
    return updated_content

def update_includes_block_content(original_content, target_includes):
    """Update includes block by modifying only the content inside includes{} (for _inc.cin files)"""
    includes_pattern = r'(includes\s*\{)([^}]*)(})'
    
    def replace_includes_content(match):
        prefix = match.group(1)  # "includes\n{"
        suffix = match.group(3)  # "}"
        
        # Create new includes content
        new_content = "\n"
        for include in target_includes:
            new_content += f'\t#include "{include}"\n'
        
        return prefix + new_content + suffix
    
    # Replace the includes block content
    updated_content = re.sub(includes_pattern, replace_includes_content, original_content, flags=re.DOTALL)
    
    # If no includes block found, create one at the end of the file
    if not re.search(r'includes\s*\{', original_content):
        new_includes_block = create_includes_block(target_includes)
        if original_content.strip():
            updated_content = f"{original_content}\n\n{new_includes_block}"
        else:
            updated_content = new_includes_block
    
    return updated_content

def format_includes_block_for_display(includes_list, prefix=""):
    """Format includes block for display in diff"""
    if not includes_list:
        return []
    
    lines = []
    lines.append(f"{prefix}includes")
    lines.append(f"{prefix}{{")
    for include in includes_list:
        lines.append(f"{prefix}\t#include \"{include}\"")
    lines.append(f"{prefix}}}")
    
    return lines

class ChangeTracker:
    """Track changes for dry run display"""
    
    def __init__(self):
        self.changes = []
    
    def add_file_change(self, file_path, old_content, new_content, description=""):
        """Add a file change"""
        self.changes.append({
            'file': file_path,
            'old_content': old_content,
            'new_content': new_content,
            'description': description
        })
    
    def add_file_creation(self, file_path, content, description=""):
        """Add a file creation"""
        self.changes.append({
            'file': file_path,
            'old_content': None,  # File doesn't exist
            'new_content': content,
            'description': description
        })
    
    def has_changes(self):
        """Check if there are any changes"""
        return len(self.changes) > 0
    
    def display_changes(self):
        """Display all changes in diff format"""
        if not self.has_changes():
            print("📝 No changes needed")
            return
        
        print(f"🔍 Changes to be made ({len(self.changes)} files):")
        print("=" * 60)
        
        for change in self.changes:
            file_path = change['file']
            old_content = change['old_content']
            new_content = change['new_content']
            description = change['description']
            
            print(f"\nFile: {file_path}")
            if description:
                print(f"  {description}")
            
            if old_content is None:
                # File creation
                print("  (New file)")
                if new_content:
                    lines = new_content.split('\n')
                    for line in lines:
                        if line.strip():  # Only show non-empty lines
                            print(f"+ {line}")
            else:
                # File modification - show diff for includes block
                old_includes, _, _, _ = extract_includes_block(old_content)
                new_includes, _, _, _ = extract_includes_block(new_content)
                
                if old_includes != new_includes:
                    # Show old includes block
                    if old_includes:
                        old_lines = format_includes_block_for_display(old_includes, "- ")
                        for line in old_lines:
                            print(line)
                    else:
                        print("- (no includes block)")
                    
                    # Show new includes block
                    if new_includes:
                        new_lines = format_includes_block_for_display(new_includes, "+ ")
                        for line in new_lines:
                            print(line)
                    else:
                        print("+ (no includes block)")

def process_cin_files(main_folder, backup_folder=None, verbose=True):
    """Process all .cin files (not _inc.cin) to convert includes to relative paths"""
    
    # Find all .cin files (exclude _inc.cin files)
    cin_files = []
    for root, dirs, files in os.walk(main_folder):
        for file in files:
            if file.endswith('.cin') and not file.endswith('_inc.cin'):
                cin_files.append(os.path.join(root, file))
    
    if not cin_files:
        if verbose:
            print("📝 No regular .cin files found to process")
        return True
    
    if verbose:
        print(f"\n🔧 Processing {len(cin_files)} regular .cin files for relative paths...")
        print("=" * 60)
    
    for cin_file in cin_files:
        if verbose:
            print(f"\n📄 Processing .cin file: {os.path.basename(cin_file)}")
        
        # Create backup before modifying
        if backup_folder:
            backup_path = create_backup(cin_file, backup_folder)
            if backup_path and verbose:
                print(f"   💾 Backed up to: {backup_path}")
        
        # Read .cin file content
        try:
            with open(cin_file, 'r', encoding='utf-8') as f:
                cin_content = f.read()
        except UnicodeDecodeError:
            with open(cin_file, 'r', encoding='latin-1') as f:
                cin_content = f.read()
        except Exception as e:
            if verbose:
                print(f"   ❌ Error reading {cin_file}: {e}")
            continue
        
        # Extract includes from .cin file
        includes_in_cin, _, _, _ = extract_includes_block(cin_content)
        
        if not includes_in_cin:
            if verbose:
                print(f"   📝 No includes found in {os.path.basename(cin_file)}")
            continue
        
        if verbose:
            print(f"   🔍 Found {len(includes_in_cin)} includes:")
            for inc in includes_in_cin:
                print(f"      - {inc}")
        
        updated_includes = []
        changed = False
        
        # Convert includes to relative paths (same logic as Step 3 for _inc.cin)
        for cin_filename_in_inc in includes_in_cin:
            # Skip if it's _inc.cin file (avoid recursion)
            if cin_filename_in_inc.endswith('_inc.cin'):
                updated_includes.append(cin_filename_in_inc)
                if verbose:
                    print(f"      ⏭️  Skipping _inc file: {cin_filename_in_inc}")
                continue
            
            # Lấy tên file (bỏ path) để tìm trong directory tree
            just_filename = os.path.basename(cin_filename_in_inc)
            
            # Tìm file thực tế trong directory tree
            target_cin_path = find_cin_file(main_folder, just_filename)
            
            if target_cin_path:
                # Tính relative path mới
                rel_path = get_relative_path(cin_file, target_cin_path)
                
                # So sánh với path hiện tại
                if cin_filename_in_inc != rel_path:
                    updated_includes.append(rel_path)
                    changed = True
                    if verbose:
                        if '/' in cin_filename_in_inc or '\\' in cin_filename_in_inc:
                            print(f"      🔄 Fixing outdated path: {cin_filename_in_inc} → {rel_path}")
                        else:
                            print(f"      ✅ Adding path: {cin_filename_in_inc} → {rel_path}")
                else:
                    updated_includes.append(cin_filename_in_inc)
                    if verbose:
                        print(f"      ✅ Path already correct: {cin_filename_in_inc}")
            else:
                # Giữ nguyên nếu không tìm thấy file
                updated_includes.append(cin_filename_in_inc)
                if verbose:
                    print(f"      ❌ File not found, keeping original: {cin_filename_in_inc}")
        
        # Save updated .cin file only if there were changes
        if changed:
            # Update includes block content
            new_cin_content = update_includes_block_content(cin_content, updated_includes)
            
            try:
                with open(cin_file, 'w', encoding='utf-8') as f:
                    f.write(new_cin_content)
                if verbose:
                    print(f"   💾 Updated {os.path.basename(cin_file)}")
            except Exception as e:
                if verbose:
                    print(f"   ❌ Error saving {cin_file}: {e}")
        else:
            if verbose:
                print(f"   📝 No changes needed in {os.path.basename(cin_file)}")
    
    return True

def analyze_changes(main_folder):
    """Analyze what changes would be made without actually making them"""
    
    tracker = ChangeTracker()
    
    # Find all .can files
    can_files = []
    for root, dirs, files in os.walk(main_folder):
        for file in files:
            if file.endswith('.can'):
                can_files.append(os.path.join(root, file))
    
    # Find all .cin files (not _inc.cin)
    cin_files = []
    for root, dirs, files in os.walk(main_folder):
        for file in files:
            if file.endswith('.cin') and not file.endswith('_inc.cin'):
                cin_files.append(os.path.join(root, file))
    
    if not can_files and not cin_files:
        print(f"❌ No .can or .cin files found in '{main_folder}'")
        return tracker
    
    # Process .can files (existing logic)
    for can_file in can_files:
        # Create _inc.cin file path
        can_dir = os.path.dirname(can_file)
        can_filename = os.path.basename(can_file)
        inc_filename = get_inc_filename(can_filename)
        inc_file = os.path.join(can_dir, inc_filename)
        
        # Read .can file content
        try:
            with open(can_file, 'r', encoding='utf-8') as f:
                can_content = f.read()
        except UnicodeDecodeError:
            with open(can_file, 'r', encoding='latin-1') as f:
                can_content = f.read()
        except Exception as e:
            continue
        
        # Extract includes from .can file
        includes_in_can, _, _, _ = extract_includes_block(can_content)
        
        # Process includes: separate _inc.cin from others
        other_includes = []
        has_inc_include = False
        
        for inc in includes_in_can:
            if inc == inc_filename:
                has_inc_include = True
            else:
                other_includes.append(inc)
        
        # Check if .can file needs changes
        target_includes_in_can = [inc_filename]  # Only _inc.cin should remain
        needs_can_update = (not has_inc_include) or (len(other_includes) > 0)
        
        if needs_can_update:
            # .can file will be modified
            new_can_content = update_can_file_includes(can_content, target_includes_in_can)
            
            change_description = []
            if not has_inc_include:
                change_description.append(f"Add #include \"{inc_filename}\" to includes block")
            if other_includes:
                change_description.append(f"Remove {len(other_includes)} other includes from includes block")
            
            tracker.add_file_change(
                can_file, 
                can_content, 
                new_can_content, 
                "; ".join(change_description)
            )
        
        # Check _inc.cin file
        inc_file_exists = os.path.exists(inc_file)
        
        if inc_file_exists:
            # Read existing _inc.cin
            try:
                with open(inc_file, 'r', encoding='utf-8') as f:
                    inc_content = f.read()
            except UnicodeDecodeError:
                with open(inc_file, 'r', encoding='latin-1') as f:
                    inc_content = f.read()
            except:
                inc_content = ""
        else:
            # Will create new _inc.cin
            inc_content = ""
        
        # Calculate what _inc.cin should contain
        if inc_file_exists:
            existing_includes, _, _, _ = extract_includes_block(inc_content)
        else:
            existing_includes = []
            inc_content = f"/*@!Encoding:1252*/\n// Auto-generated include file for {can_filename}\n// Created by script\n"
        
        # Only process if there are other includes to move or if file doesn't exist or needs path conversion
        needs_inc_analysis = other_includes or not inc_file_exists or existing_includes
        
        if needs_inc_analysis:
            # Merge includes (avoid duplicates)
            all_includes = list(existing_includes)
            added_includes = []
            
            for inc in other_includes:
                if inc not in all_includes:
                    all_includes.append(inc)
                    added_includes.append(inc)
            
            # Convert to relative paths - FIXED SECTION
            final_includes = []
            path_changes = []
            
            for cin_filename_in_inc in all_includes:
                # Skip if it's _inc.cin file (avoid recursion)
                if cin_filename_in_inc.endswith('_inc.cin'):
                    final_includes.append(cin_filename_in_inc)
                    continue
                
                # Lấy tên file (bỏ path) để tìm trong directory tree
                just_filename = os.path.basename(cin_filename_in_inc)
                
                # Find .cin file in directory tree
                cin_path = find_cin_file(main_folder, just_filename)
                
                if cin_path:
                    # Tính relative path mới
                    rel_path = get_relative_path(inc_file, cin_path)
                    
                    # So sánh với path hiện tại
                    if cin_filename_in_inc != rel_path:
                        final_includes.append(rel_path)
                        if '/' in cin_filename_in_inc or '\\' in cin_filename_in_inc:
                            path_changes.append(f"{cin_filename_in_inc} → {rel_path} (fix outdated path)")
                        else:
                            path_changes.append(f"{cin_filename_in_inc} → {rel_path}")
                    else:
                        final_includes.append(cin_filename_in_inc)
                else:
                    final_includes.append(cin_filename_in_inc)
            
            # Create new _inc.cin content - only modify includes block
            if final_includes:
                new_inc_content = update_includes_block_content(inc_content, final_includes)
            else:
                new_inc_content = inc_content
            
            # Check if _inc.cin needs update
            needs_inc_update = (inc_content != new_inc_content)
            
            if needs_inc_update:
                change_description = []
                if not inc_file_exists:
                    change_description.append("Create new file")
                if added_includes:
                    change_description.append(f"Add {len(added_includes)} includes from .can")
                if path_changes:
                    change_description.append(f"Convert {len(path_changes)} paths to relative")
                
                if not inc_file_exists:
                    tracker.add_file_creation(
                        inc_file,
                        new_inc_content,
                        "; ".join(change_description)
                    )
                else:
                    tracker.add_file_change(
                        inc_file,
                        inc_content,
                        new_inc_content,
                        "; ".join(change_description)
                    )
    
    # Process .cin files  
    for cin_file in cin_files:
        try:
            with open(cin_file, 'r', encoding='utf-8') as f:
                cin_content = f.read()
        except UnicodeDecodeError:
            with open(cin_file, 'r', encoding='latin-1') as f:
                cin_content = f.read()
        except Exception as e:
            continue
        
        # Extract includes from .cin file
        includes_in_cin, _, _, _ = extract_includes_block(cin_content)
        
        if not includes_in_cin:
            continue
        
        # Convert to relative paths
        final_includes = []
        path_changes = []
        
        for cin_filename_in_inc in includes_in_cin:
            # Skip if it's _inc.cin file
            if cin_filename_in_inc.endswith('_inc.cin'):
                final_includes.append(cin_filename_in_inc)
                continue
            
            # Get filename only
            just_filename = os.path.basename(cin_filename_in_inc)
            
            # Find file in directory tree
            target_cin_path = find_cin_file(main_folder, just_filename)
            
            if target_cin_path:
                # Calculate relative path
                rel_path = get_relative_path(cin_file, target_cin_path)
                
                # Compare with current path
                if cin_filename_in_inc != rel_path:
                    final_includes.append(rel_path)
                    if '/' in cin_filename_in_inc or '\\' in cin_filename_in_inc:
                        path_changes.append(f"{cin_filename_in_inc} → {rel_path} (fix outdated path)")
                    else:
                        path_changes.append(f"{cin_filename_in_inc} → {rel_path}")
                else:
                    final_includes.append(cin_filename_in_inc)
            else:
                final_includes.append(cin_filename_in_inc)
        
        # Check if .cin file needs update
        if includes_in_cin != final_includes:
            new_cin_content = update_includes_block_content(cin_content, final_includes)
            
            change_description = []
            if path_changes:
                change_description.append(f"Convert {len(path_changes)} paths to relative")
            
            tracker.add_file_change(
                cin_file,
                cin_content,
                new_cin_content,
                "; ".join(change_description)
            )
    
    return tracker

def process_can_files(main_folder, backup_folder=None, verbose=True):
    """Process all .can files following the 3-step procedure"""
    
    # Find all .can files
    can_files = []
    for root, dirs, files in os.walk(main_folder):
        for file in files:
            if file.endswith('.can'):
                can_files.append(os.path.join(root, file))
    
    if verbose:
        print(f"🔍 Found {len(can_files)} .can files in '{main_folder}'")
        if backup_folder:
            print(f"💾 Backup folder: {backup_folder}")
        print("=" * 60)
    
    if not can_files:
        print(f"❌ No .can files found in '{main_folder}'")
        return False
    
    for can_file in can_files:
        if verbose:
            print(f"\n📄 Processing: {can_file}")
        
        # Create _inc.cin file path
        can_dir = os.path.dirname(can_file)
        can_filename = os.path.basename(can_file)
        inc_filename = get_inc_filename(can_filename)
        inc_file = os.path.join(can_dir, inc_filename)
        
        if verbose:
            print(f"   📝 Corresponding _inc file: {inc_filename}")
        
        # Read .can file content
        try:
            with open(can_file, 'r', encoding='utf-8') as f:
                can_content = f.read()
        except UnicodeDecodeError:
            with open(can_file, 'r', encoding='latin-1') as f:
                can_content = f.read()
        except Exception as e:
            if verbose:
                print(f"   ❌ Error reading {can_file}: {e}")
            continue
        
        # Extract includes from .can file
        includes_in_can, _, _, _ = extract_includes_block(can_content)
        
        # Process includes: separate _inc.cin from others
        other_includes = []
        has_inc_include = False
        
        for inc in includes_in_can:
            if inc == inc_filename:
                has_inc_include = True
            else:
                other_includes.append(inc)
        
        if verbose:
            if includes_in_can:
                print(f"   🔍 Found {len(includes_in_can)} includes in {can_filename}")
                for inc in includes_in_can:
                    print(f"      - {inc}")
            else:
                print(f"   📝 No includes found in {can_filename}")
        
        # ===== STEP 1: Create _inc.cin if it doesn't exist =====
        if not os.path.exists(inc_file):
            if verbose:
                print(f"   🆕 STEP 1: Creating file {inc_filename}")
            try:
                with open(inc_file, 'w', encoding='utf-8') as f:
                    f.write("/*@!Encoding:1252*/\n")
                    f.write(f"// Auto-generated include file for {can_filename}\n")
                    f.write(f"// Created by script\n\n")
            except Exception as e:
                if verbose:
                    print(f"   ❌ Error creating {inc_file}: {e}")
                continue
        else:
            if verbose:
                print(f"   ✅ STEP 1: File {inc_filename} already exists")
        
        # ===== STEP 1.5: Update .can file includes block =====
        if verbose:
            print(f"   🔍 STEP 1.5: Checking includes block in {can_filename}")
        
        # Check what should be in .can file: only _inc.cin
        target_includes = [inc_filename]
        needs_can_update = (not has_inc_include) or (len(other_includes) > 0)
        
        if needs_can_update:
            # Create backup before modifying
            if backup_folder:
                backup_path = create_backup(can_file, backup_folder)
                if backup_path and verbose:
                    print(f"      💾 Backed up to: {backup_path}")
            
            if verbose:
                if not has_inc_include:
                    print(f"      ➕ Adding #include \"{inc_filename}\" to includes block")
                if other_includes:
                    print(f"      ➖ Removing {len(other_includes)} other includes from includes block")
                print(f"   🔄 Updating includes block in {can_filename}")
            
            # Update includes block content using specialized function for .can files
            new_can_content = update_can_file_includes(can_content, target_includes)
            
            # Save updated .can file
            try:
                with open(can_file, 'w', encoding='utf-8') as f:
                    f.write(new_can_content)
                if verbose:
                    print(f"      💾 Updated {can_filename}")
            except Exception as e:
                if verbose:
                    print(f"   ❌ Error saving {can_file}: {e}")
                continue
        else:
            if verbose:
                print(f"   ✅ STEP 1.5: {can_filename} already has correct includes block")
        
        # ===== STEP 2: Move other #includes to _inc.cin =====
        if other_includes:
            if verbose:
                print(f"   📋 STEP 2: Moving {len(other_includes)} includes to {inc_filename}")
            
            # Create backup before modifying
            if backup_folder and os.path.exists(inc_file):
                backup_path = create_backup(inc_file, backup_folder)
                if backup_path and verbose:
                    print(f"      💾 Backed up to: {backup_path}")
            
            # Read current content of _inc.cin
            try:
                with open(inc_file, 'r', encoding='utf-8') as f:
                    inc_content = f.read()
            except UnicodeDecodeError:
                with open(inc_file, 'r', encoding='latin-1') as f:
                    inc_content = f.read()
            except Exception as e:
                if verbose:
                    print(f"   ❌ Error reading {inc_file}: {e}")
                continue
            
            # Extract existing includes from _inc.cin
            existing_includes, _, _, _ = extract_includes_block(inc_content)
            
            # Merge includes (avoid duplicates)
            all_includes = list(existing_includes)
            added_count = 0
            for inc in other_includes:
                if inc not in all_includes:
                    all_includes.append(inc)
                    added_count += 1
                    if verbose:
                        print(f"      ➕ Added: {inc}")
                else:
                    if verbose:
                        print(f"      ✅ Already exists: {inc}")
            
            # Only update if there were actual additions
            if added_count > 0:
                # Update includes block content (only modify inside includes{})
                new_inc_content = update_includes_block_content(inc_content, all_includes)
                
                # Save _inc.cin with updated includes block
                try:
                    with open(inc_file, 'w', encoding='utf-8') as f:
                        f.write(new_inc_content)
                    if verbose:
                        print(f"      💾 Updated {inc_filename}")
                except Exception as e:
                    if verbose:
                        print(f"   ❌ Error saving {inc_file}: {e}")
                    continue
            else:
                if verbose:
                    print(f"      📝 No new includes to add to {inc_filename}")
        else:
            if verbose:
                print(f"   ⏭️  STEP 2: No other includes to move")
        
        # ===== STEP 3: Convert #includes in _inc.cin to relative paths =====
        if verbose:
            print(f"   🔧 STEP 3: Converting includes to relative paths in {inc_filename}")
        
        # Create backup before modifying (if not already backed up in step 2)
        if backup_folder and os.path.exists(inc_file) and not other_includes:
            backup_path = create_backup(inc_file, backup_folder)
            if backup_path and verbose:
                print(f"      💾 Backed up to: {backup_path}")
        
        # Re-read _inc.cin content
        try:
            with open(inc_file, 'r', encoding='utf-8') as f:
                inc_content = f.read()
        except UnicodeDecodeError:
            with open(inc_file, 'r', encoding='latin-1') as f:
                inc_content = f.read()
        except Exception as e:
            if verbose:
                print(f"   ❌ Error reading {inc_file}: {e}")
            continue
        
        # Extract includes from _inc.cin
        includes_in_inc, _, _, _ = extract_includes_block(inc_content)
        
        if not includes_in_inc:
            if verbose:
                print(f"      ⏭️  No includes found in {inc_filename}")
            continue
        
        if verbose:
            print(f"      🔍 Found {len(includes_in_inc)} includes in {inc_filename}")
        
        updated_includes = []
        changed = False
        
        # FIXED SECTION - Handle both existing relative paths and filename-only includes
        for cin_filename_in_inc in includes_in_inc:
            # Skip if it's _inc.cin file (avoid recursion)
            if cin_filename_in_inc.endswith('_inc.cin'):
                updated_includes.append(cin_filename_in_inc)
                if verbose:
                    print(f"      ⏭️  Skipping _inc file: {cin_filename_in_inc}")
                continue
            
            # Lấy tên file (bỏ path) để tìm trong directory tree
            just_filename = os.path.basename(cin_filename_in_inc)
            
            # Tìm file thực tế trong directory tree
            cin_path = find_cin_file(main_folder, just_filename)
            
            if cin_path:
                # Tính relative path mới
                rel_path = get_relative_path(inc_file, cin_path)
                
                # So sánh với path hiện tại
                if cin_filename_in_inc != rel_path:
                    updated_includes.append(rel_path)
                    changed = True
                    if verbose:
                        if '/' in cin_filename_in_inc or '\\' in cin_filename_in_inc:
                            print(f"      🔄 Fixing outdated path: {cin_filename_in_inc} → {rel_path}")
                        else:
                            print(f"      ✅ Adding path: {cin_filename_in_inc} → {rel_path}")
                else:
                    updated_includes.append(cin_filename_in_inc)
                    if verbose:
                        print(f"      ✅ Path already correct: {cin_filename_in_inc}")
            else:
                # Giữ nguyên nếu không tìm thấy file
                updated_includes.append(cin_filename_in_inc)
                if verbose:
                    print(f"      ❌ File not found, keeping original: {cin_filename_in_inc}")
        
        # Save updated _inc.cin only if there were changes
        if changed:
            # Update includes block content (only modify inside includes{})
            new_inc_content = update_includes_block_content(inc_content, updated_includes)
            
            try:
                with open(inc_file, 'w', encoding='utf-8') as f:
                    f.write(new_inc_content)
                if verbose:
                    print(f"      💾 Updated {inc_filename}")
            except Exception as e:
                if verbose:
                    print(f"   ❌ Error saving {inc_file}: {e}")
        else:
            if verbose:
                print(f"      📝 No changes needed in {inc_filename}")
    
    return True

def main():
    parser = argparse.ArgumentParser(
        description="🎯 Include Organizer - Organize #includes in .can and .cin files\n\nAutomatically organize includes and convert to relative paths.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
📋 PROCESSING STEPS:
  1. Create _inc.cin file if it doesn't exist (with encoding header)
  2. Ensure .can file only contains #include "_inc.cin" in includes{} block
  3. Move other includes to _inc.cin file
  4. Convert ALL includes in _inc.cin to relative paths
  5. Convert ALL includes in regular .cin files to relative paths

💡 QUICK START:
  %(prog)s                          # Run in current folder
  %(prog)s --force                  # Run without confirmation
  %(prog)s --force --quiet          # Silent mode, no output

🔧 ADVANCED USAGE:
  %(prog)s C:\\Projects\\MyProject          # Specify target folder
  %(prog)s --dry-run                        # Preview changes
  %(prog)s --backup-folder ./backup         # Backup files before modification
  %(prog)s --force --backup-folder ./bk    # Backup + auto-run

📝 REAL-WORLD EXAMPLES:
  # Preview changes without modifying anything
  python %(prog)s --dry-run
  
  # Run with backup, no confirmation needed
  python %(prog)s --force --backup-folder ./backup
  
  # Specify folder and run automatically
  python %(prog)s D:\\MyProject --force

✅ NOTES:
  - Without --force, script will ask for confirmation before modifying files
  - Use --dry-run to preview what will change
  - Use --backup-folder to save backups before modification
  - Use --quiet to suppress detailed output (only show summary)
  - Only includes{} blocks are modified, other content is preserved
  - Handles outdated relative paths automatically

📞 For detailed information about each option, run: %(prog)s -h
        """
    )
    
    parser.add_argument(
        'folder',
        nargs='?',
        default='.',
        help='Path to the main folder containing .can files (default: current folder)'
    )
    
    parser.add_argument(
        '--dry-run', '-d',
        action='store_true',
        help='Show what changes would be made without actually making them'
    )
    
    parser.add_argument(
        '--backup-folder', '-b',
        help='Folder to store backup files before modification'
    )
    
    parser.add_argument(
        '--force', '-f',
        action='store_true',
        help='Execute without confirmation prompt'
    )
    
    parser.add_argument(
        '--quiet', '-q',
        action='store_true',
        help='Minimal output (only errors and summary)'
    )
    
    parser.add_argument(
        '--version', '-v',
        action='version',
        version='Include Organizer 1.5.1 - Process all .cin files for relative paths'
    )
    
    args = parser.parse_args()
    
    # Validate folder path
    folder_path = os.path.abspath(args.folder)
    if not os.path.exists(folder_path):
        print(f"❌ Error: Folder '{folder_path}' does not exist")
        sys.exit(1)
    
    if not os.path.isdir(folder_path):
        print(f"❌ Error: '{folder_path}' is not a directory")
        sys.exit(1)
    
    # Validate backup folder if provided
    backup_folder = None
    if args.backup_folder:
        backup_folder = os.path.abspath(args.backup_folder)
        if os.path.exists(backup_folder) and not os.path.isdir(backup_folder):
            print(f"❌ Error: Backup path '{backup_folder}' exists but is not a directory")
            sys.exit(1)
    
  # Show header
    if not args.quiet:
        print("🎯 Include Organizer - Organize includes{} blocks for .can and .cin files")
        print("🔧 v1.5.1 - Now processes ALL .cin files for relative paths!")
        print("=" * 70)
        print(f"📁 Target folder: {folder_path}")
        if backup_folder:
            print(f"💾 Backup folder: {backup_folder}")
        print("=" * 70)
    
    # Dry run mode
    if args.dry_run:
        tracker = analyze_changes(folder_path)
        tracker.display_changes()
        return
    
    # Execution mode
    if not args.force and not args.quiet:
        confirm_msg = f"\n⚠️  Are you sure you want to modify files in '{folder_path}'?"
        if backup_folder:
            confirm_msg += f"\n💾 Backups will be stored in '{backup_folder}'"
        confirm_msg += " (y/N): "
        
        confirm = input(confirm_msg)
        if confirm.lower() != 'y':
            print("❌ Cancelled")
            return
    
    # Process files
    verbose = not args.quiet
    
    # Process .can files (existing)
    success = process_can_files(folder_path, backup_folder=backup_folder, verbose=verbose)
    
    if success:
        # NEW: Process .cin files
        success = process_cin_files(folder_path, backup_folder=backup_folder, verbose=verbose)
    
    if success:
        if not args.quiet:
            print("\n🎉 Completed process with includes{} blocks!")
            print("✅ Processed both .can and .cin files!")
            print("✅ Now handles outdated relative paths correctly!")
            if backup_folder:
                print(f"💾 Backup files stored in: {backup_folder}")
        else:
            print(f"✅ Successfully processed .can and .cin files in '{folder_path}'")
    else:
        print("❌ Process failed or no files processed")
        sys.exit(1)

if __name__ == "__main__":
    main()