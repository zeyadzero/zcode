import os, subprocess, shutil, webbrowser
import tkinter as tk
from tkinter import ttk, messagebox

T = {
 "ar": {"title":"Zeyad Runbook - مولد الـ Runbook","start":"ابدأ التسجيل","build":"ابني الـ Runbook","open":"افتح الـ HTML","folder":"افتح المجلد",
        "sessions":"الجلسات المسجلة","lang":"English","hint":"اضغط ابدأ التسجيل، اشتغل في الترمنال، واكتب exit. الـ runbook بيتبني تلقائيًا.",
        "noterm":"مفيش ترمنال متاح. شغل في ترمنال: zeyad-runbook record","keep":"اعرض الأوامر الفاشلة","done":"تم البناء"},
 "en": {"title":"Zeyad Runbook","start":"Start recording","build":"Build runbook","open":"Open HTML","folder":"Open folder",
        "sessions":"Recorded sessions","lang":"عربي","hint":"Press Start, work in the terminal, then type exit. The runbook is built automatically.",
        "noterm":"No terminal found. Run in a terminal: zeyad-runbook record","keep":"Include failed commands","done":"Built"},
}

def run(rb):
    lang = ["ar"]
    root = tk.Tk(); root.geometry("620x440")
    icon = "/usr/share/icons/hicolor/256x256/apps/zeyad-runbook.png"
    try: root.iconphoto(True, tk.PhotoImage(file=icon))
    except Exception: pass
    keep = tk.BooleanVar(value=False)
    hint = ttk.Label(root, wraplength=580, justify="center"); hint.pack(pady=10)
    bar = ttk.Frame(root); bar.pack()
    b_start = ttk.Button(bar); b_build = ttk.Button(bar); b_open = ttk.Button(bar); b_folder = ttk.Button(bar); b_lang = ttk.Button(bar)
    for b in (b_start, b_build, b_open, b_folder, b_lang): b.pack(side="left", padx=3, pady=4)
    chk = ttk.Checkbutton(root, variable=keep); chk.pack()
    lab = ttk.Label(root); lab.pack(pady=(10, 2))
    lb = tk.Listbox(root, height=10); lb.pack(fill="both", expand=True, padx=12)
    ttk.Label(root, text=rb.BANNER, anchor="center", relief="sunken").pack(fill="x", side="bottom")

    def refresh():
        lb.delete(0, "end")
        for s in rb.list_sessions(): lb.insert("end", s)
    def sel():
        i = lb.curselection()
        return lb.get(i[0]) if i else (rb.list_sessions() or [None])[0]
    def start():
        for t in ("x-terminal-emulator", "gnome-terminal", "mate-terminal", "xfce4-terminal", "konsole", "xterm"):
            p = shutil.which(t)
            if p:
                flag = "--" if t == "gnome-terminal" else "-e"
                subprocess.Popen([p, flag, "zeyad-runbook", "record"]); return
        messagebox.showinfo("", T[lang[0]]["noterm"])
    def build():
        s = sel()
        if s:
            rb.build(os.path.join(rb.SESSIONS, s + ".jsonl"), None, keep.get()); messagebox.showinfo("", T[lang[0]]["done"])
    def open_html():
        s = sel()
        if s:
            p = os.path.join(rb.OUT, s + ".html")
            if not os.path.exists(p): build()
            webbrowser.open("file://" + p)
    def folder():
        os.makedirs(rb.OUT, exist_ok=True); subprocess.Popen(["xdg-open", rb.OUT])
    def apply():
        t = T[lang[0]]; root.title(t["title"]); hint.config(text=t["hint"])
        b_start.config(text=t["start"], command=start); b_build.config(text=t["build"], command=build)
        b_open.config(text=t["open"], command=open_html); b_folder.config(text=t["folder"], command=folder)
        b_lang.config(text=t["lang"], command=toggle); chk.config(text=t["keep"]); lab.config(text=t["sessions"])
    def toggle():
        lang[0] = "en" if lang[0] == "ar" else "ar"; apply()
    apply(); refresh()
    root.bind("<FocusIn>", lambda e: refresh())
    root.mainloop()
