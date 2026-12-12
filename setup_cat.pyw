"""A small window that turns photos of your cat into your desktop cat."""
import subprocess
import sys
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox

from PIL import Image, ImageTk

import import_cat

HERE = Path(__file__).resolve().parent
MINE = HERE / "my_cat"
BG, CARD, INK, SOFT, GO = "#f6f1ea", "#ffffff", "#33261f", "#7a6a5f", "#b5652b"


class Setup:
    def __init__(self):
        self.root = r = tk.Tk()
        r.title("Make my desktop cat")
        r.configure(bg=BG, padx=22, pady=16)
        r.resizable(False, False)
        tk.Label(r, text="Put your cat on your taskbar", font=("Segoe UI Semibold", 18), bg=BG, fg=INK).pack(anchor="w")
        self.step("1.  Copy the instructions, then open an AI image maker",
                  "Any one that accepts photos works, such as ChatGPT or Gemini. Attach 4 or 5 clear photos\n"
                  "of your cat (face, side, tail), paste the instructions and send.",
                  ("Copy instructions", self.copy), ("Open ChatGPT", lambda: webbrowser.open("https://chatgpt.com/")),
                  ("Open Gemini", lambda: webbrowser.open("https://gemini.google.com/")))
        self.step("2.  Save the picture it makes, then choose it here",
                  "You should get one picture with 20 small cats: 4 across and 5 down.",
                  ("Choose picture", self.choose))
        self.view = tk.Label(r, bg=BG, fg=SOFT, font=("Segoe UI", 10))
        self.view.pack(pady=(10, 0))
        self.step("3.  Start your cat", "Pet, drag and right-click your cat. The icon by the clock has the on/off switch.",
                  ("Start my cat", self.start), ("Use the built-in cat", self.builtin))
        self.status = tk.Label(r, text="", bg=BG, fg=GO, font=("Segoe UI Semibold", 10), wraplength=560, justify="left")
        self.status.pack(anchor="w", pady=(10, 0))
        self.show()

    def step(self, title, text, *buttons):
        f = tk.Frame(self.root, bg=CARD, padx=16, pady=12)
        f.pack(fill="x", pady=(12, 0))
        tk.Label(f, text=title, font=("Segoe UI Semibold", 12), bg=CARD, fg=INK).pack(anchor="w")
        tk.Label(f, text=text, font=("Segoe UI", 10), bg=CARD, fg=SOFT, justify="left").pack(anchor="w", pady=(2, 8))
        row = tk.Frame(f, bg=CARD)
        row.pack(anchor="w")
        for i, (name, do) in enumerate(buttons):
            tk.Button(row, text=name, command=do, font=("Segoe UI Semibold", 10), relief="flat", padx=12, pady=5,
                      cursor="hand2", bg=GO if i == 0 else "#eee5da", fg="white" if i == 0 else INK).pack(side="left", padx=(0, 8))

    def say(self, text):
        self.status.configure(text=text)

    def copy(self):
        self.root.clipboard_clear()
        self.root.clipboard_append((HERE / "prompt.txt").read_text(encoding="utf-8"))
        self.say("Copied. Attach your photos in the image maker, then paste with Ctrl+V.")

    def choose(self):
        path = filedialog.askopenfilename(title="Choose the picture with 20 cats",
                                          filetypes=[("Pictures", "*.png *.jpg *.jpeg *.webp")])
        if path:
            self.load(path)

    def load(self, path):
        self.say("Cutting out the 20 poses...")
        self.root.update()
        try:
            sure = import_cat.build(path, MINE)
        except import_cat.SheetError as e:
            self.say("")
            messagebox.showwarning("That picture didn't work", str(e))
            return
        self.show()
        self.say("Found all 20 poses. If they look right, start your cat." if sure else
                 "Some poses were touching, so I split the picture evenly. Check the preview: if any cat is "
                 "cut off, ask the image maker for more space between poses.")

    def show(self):
        p = MINE / "preview.png"
        if p.exists():
            with Image.open(p) as im:
                im = im.convert("RGB")
            im.thumbnail((560, 300))
            self.photo = ImageTk.PhotoImage(im)
            self.view.configure(image=self.photo, text="")
        else:
            self.view.configure(image="", text="Your cat's poses will show here.")

    def start(self):
        subprocess.Popen([str(Path(sys.executable).with_name("pythonw.exe")), str(HERE / "pet.pyw"), "--restart"])
        self.say("Your cat is dropping in from the top of the screen.")

    def builtin(self):
        if MINE.exists() and not messagebox.askokcancel("Use the built-in cat", "This removes your imported cat. Continue?"):
            return
        for f in MINE.glob("*.png"):
            f.unlink()
        self.show()
        self.start()


if __name__ == "__main__":
    Setup().root.mainloop()
