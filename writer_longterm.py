import tkinter as tk
from tkinter import ttk, filedialog, font
import os
import time
import threading

root = tk.Tk()
root.title("NovelEditor")
root.geometry("900x600")

# ================= 布局 =================
main = ttk.PanedWindow(root, orient=tk.HORIZONTAL)
main.pack(fill=tk.BOTH, expand=True)

# 左侧大纲
outline_frame = ttk.Frame(main, width=220)
outline = tk.Listbox(outline_frame)
outline.pack(fill=tk.BOTH, expand=True)
main.add(outline_frame, weight=1)

# 右侧再分
right = ttk.PanedWindow(main, orient=tk.VERTICAL)
main.add(right, weight=4)

# 右上：规划
plan_frame = ttk.Frame(right)
ttk.Label(plan_frame, text="规划").pack(anchor="w")
plan_text = tk.Text(plan_frame, height=8, wrap=tk.WORD)
plan_text.pack(fill=tk.BOTH, expand=True)
right.add(plan_frame, weight=1)

# 右下：正文
editor_frame = ttk.Frame(right)
ttk.Label(editor_frame, text="正文").pack(anchor="w")
editor = tk.Text(editor_frame, undo=True, wrap=tk.WORD)
editor.pack(fill=tk.BOTH, expand=True)
right.add(editor_frame, weight=3)

# ================= 状态变量 =================
folded = False
focused = False
full_text_cache = ""
current_file = None
backup_interval = 120  # 自动保存间隔（秒）
stop_autosave = False

# ================= 工具函数 =================
def is_outline_line(line):
    s = line.strip()
    if not s:
        return False
    return not s.endswith(("。", "！", "？","，","：","”","——","\""))

def indent_level(line):
    return len(line) - len(line.lstrip("\t"))

# ================= 更新大纲 =================
def update_outline(event=None):
    outline.delete(0, tk.END)
    lines = editor.get("1.0", tk.END).splitlines()

    for i, line in enumerate(lines):
        if not is_outline_line(line):
            continue

        level = indent_level(line)
        title = line.strip()
        has_body = False
        for later in lines[i+1:]:
            if indent_level(later) <= level and is_outline_line(later):
                break
            if later.strip().endswith(("。", "！", "？")):
                has_body = True
                break
        mark = "●" if has_body else "○"
        display = "  " * level + title + "  " + mark
        outline.insert(tk.END, display)

editor.bind("<KeyRelease>", update_outline)

# ================= 跳转 =================
def jump_to_section(event):
    sel = outline.curselection()
    if not sel:
        return
    target = outline.get(sel[0]).strip(" ○●")
    for i, line in enumerate(editor.get("1.0", tk.END).splitlines(), start=1):
        if line.strip() == target:
            editor.mark_set(tk.INSERT, f"{i}.0")
            editor.see(tk.INSERT)
            break

outline.bind("<<ListboxSelect>>", jump_to_section)

# ================= Tab / Shift+Tab =================
def indent(event, delta):
    try:
        start = editor.index("sel.first")
        end = editor.index("sel.last")
    except:
        return "break"
    lines = editor.get(start, end).splitlines()
    new = []
    for line in lines:
        if delta > 0:
            new.append("\t" + line)
        else:
            new.append(line[1:] if line.startswith("\t") else line)
    editor.delete(start, end)
    editor.insert(start, "\n".join(new))
    update_outline()
    return "break"

editor.bind("<Tab>", lambda e: indent(e, 1))
editor.bind("<Shift-Tab>", lambda e: indent(e, -1))

# ================= 折叠非结构行 =================
def toggle_fold(event=None):
    global folded, full_text_cache
    if not folded:
        full_text_cache = editor.get("1.0", tk.END)
        editor.delete("1.0", tk.END)
        for line in full_text_cache.splitlines():
            if is_outline_line(line):
                editor.insert(tk.END, line + "\n")
        folded = True
    else:
        editor.delete("1.0", tk.END)
        editor.insert("1.0", full_text_cache)
        folded = False
    update_outline()

root.bind("<Control-l>", toggle_fold)

# ================= 聚焦章节 =================
def toggle_focus(event=None):
    global focused, full_text_cache
    sel = outline.curselection()
    if not sel:
        return
    target = outline.get(sel[0]).strip(" ○●")
    lines = editor.get("1.0", tk.END).splitlines()
    global focused
    if not focused:
        full_text_cache = "\n".join(lines)
        new = []
        found = False
        base_level = None
        for line in lines:
            if line.strip() == target and is_outline_line(line):
                found = True
                base_level = indent_level(line)
            if found:
                if is_outline_line(line) and indent_level(line) < base_level:
                    break
                new.append(line)
        editor.delete("1.0", tk.END)
        editor.insert("1.0", "\n".join(new))
        focused = True
    else:
        editor.delete("1.0", tk.END)
        editor.insert("1.0", full_text_cache)
        focused = False
    update_outline()

root.bind("<Control-f>", toggle_focus)

# ================= 保存 / 加载 =================
def save_file(as_new=False):
    global current_file
    if as_new or not current_file:
        path = filedialog.asksaveasfilename(defaultextension=".wtxt")
        if not path:
            return
        current_file = path
    # 自动生成备份
    if os.path.exists(current_file):
        backup_path = current_file + ".bak"
        with open(current_file, "r", encoding="utf-8") as f:
            with open(backup_path, "w", encoding="utf-8") as bf:
                bf.write(f.read())
    with open(current_file, "w", encoding="utf-8") as f:
        f.write("---PLAN---\n")
        f.write(plan_text.get("1.0", tk.END))
        f.write("\n---CONTENT---\n")
        f.write(editor.get("1.0", tk.END))
    update_outline()

def load_file():
    global current_file
    path = filedialog.askopenfilename(filetypes=[("Writer Text", "*.wtxt")])
    if not path:
        return
    current_file = path
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if "---CONTENT---" not in text:
        return
    plan, content = text.split("---CONTENT---", 1)
    plan_text.delete("1.0", tk.END)
    editor.delete("1.0", tk.END)
    plan_text.insert("1.0", plan.replace("---PLAN---", "").strip())
    editor.insert("1.0", content.strip())
    update_outline()

# ================= 自动保存 =================
def autosave_loop():
    global stop_autosave
    while not stop_autosave:
        time.sleep(backup_interval)
        if current_file:
            save_file()
threading.Thread(target=autosave_loop, daemon=True).start()

# ================= 字体与行距 =================
default_font = font.Font(family="Consolas", size=12)
editor.configure(font=default_font)
plan_text.configure(font=default_font)
outline.configure(font=default_font)

# ================= 菜单 =================
menu = tk.Menu(root)
fm = tk.Menu(menu, tearoff=0)
fm.add_command(label="打开", command=load_file, accelerator="Ctrl+O")
fm.add_command(label="保存", command=lambda: save_file(False), accelerator="Ctrl+S")
fm.add_command(label="另存为", command=lambda: save_file(True))
menu.add_cascade(label="文件", menu=fm)
root.config(menu=menu)

# 快捷键
root.bind("<Control-o>", lambda e: load_file())
root.bind("<Control-s>", lambda e: save_file(False))

# ================= 退出时关闭自动保存 =================
def on_close():
    global stop_autosave
    stop_autosave = True
    root.destroy()
root.protocol("WM_DELETE_WINDOW", on_close)

root.mainloop()
