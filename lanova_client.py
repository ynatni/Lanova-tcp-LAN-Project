
import os
import queue
import re
import socket
import threading
import tkinter as tk
from tkinter import messagebox

FONT = "Segoe UI" if os.name == "nt" else "DejaVu Sans"

PRIMARY = "#2563EB"
PRIMARY_DARK = "#1D4ED8"
PRIMARY_SOFT = "#DBEAFE"
PRIMARY_DISABLED = "#93C5FD"
BG = "#F3F7FF"
WHITE = "#FFFFFF"
TEXT = "#0F172A"
MUTED = "#64748B"
OK = "#22C55E"
ERR = "#EF4444"
BORDER = "#BFDBFE"

DISCONNECTED = "__DISCONNECTED__"
# Format dari server: [HH:MM:SS] username: pesan
MSG_RE = re.compile(r"^\[(\d{2}:\d{2}:\d{2})\] (.+?): (.*)$")


class LanovaApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Lanova")
        self.root.geometry("780x640")
        self.root.minsize(540, 440)
        self.root.configure(bg=BG)

        self.sock = None
        self.username = ""
        self.incoming = queue.Queue()

        self.build_header()
        self.build_connection_bar()
        self.build_chat_area()
        self.build_input_bar()

        self.add_system("Isi IP server dan username, lalu tekan Connect.")
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.bind_all("<MouseWheel>", self.on_wheel)
        root.bind_all("<Button-4>", self.on_wheel)
        root.bind_all("<Button-5>", self.on_wheel)
        root.after(100, self.process_queue)

    # UI builders
    def make_entry(self, parent, width):
        return tk.Entry(
            parent, width=width, font=(FONT, 10), relief="flat", bg=WHITE,
            fg=TEXT, insertbackground=TEXT, highlightthickness=1,
            highlightbackground=BORDER, highlightcolor=PRIMARY,
        )

    def make_button(self, parent, text, command):
        return tk.Button(
            parent, text=text, command=command, font=(FONT, 10, "bold"),
            bg=PRIMARY, fg=WHITE, activebackground=PRIMARY_DARK,
            activeforeground=WHITE, disabledforeground="#EFF6FF",
            relief="flat", bd=0, padx=18, pady=7, cursor="hand2",
        )

    def build_header(self):
        header = tk.Frame(self.root, bg=PRIMARY)
        header.pack(fill="x")

        left = tk.Frame(header, bg=PRIMARY)
        left.pack(side="left", padx=18, pady=12)
        tk.Label(left, text="Lanova", bg=PRIMARY, fg=WHITE,
                 font=(FONT, 20, "bold")).pack(anchor="w")
        tk.Label(left, text="Chat antarkomputer lewat jaringan LAN", bg=PRIMARY,
                 fg="#BFDBFE", font=(FONT, 9)).pack(anchor="w")

        right = tk.Frame(header, bg=PRIMARY)
        right.pack(side="right", padx=18)
        self.dot = tk.Canvas(right, width=12, height=12, bg=PRIMARY,
                             highlightthickness=0)
        self.dot.pack(side="left", padx=(0, 6))
        self.dot_id = self.dot.create_oval(1, 1, 11, 11, fill=ERR, outline="")
        self.status = tk.Label(right, text="Terputus", bg=PRIMARY, fg=WHITE,
                               font=(FONT, 9, "bold"))
        self.status.pack(side="left")

    def build_connection_bar(self):
        bar = tk.Frame(self.root, bg=PRIMARY_SOFT)
        bar.pack(fill="x")
        inner = tk.Frame(bar, bg=PRIMARY_SOFT)
        inner.pack(fill="x", padx=14, pady=10)

        def label(text, col):
            tk.Label(inner, text=text, bg=PRIMARY_SOFT, fg=PRIMARY_DARK,
                     font=(FONT, 9, "bold")).grid(row=0, column=col, padx=(0, 4))

        label("IP Server", 0)
        self.ent_ip = self.make_entry(inner, 15)
        self.ent_ip.insert(0, "192.168.1.1")
        self.ent_ip.grid(row=0, column=1, padx=(0, 12), ipady=4)

        label("Port", 2)
        self.ent_port = self.make_entry(inner, 6)
        self.ent_port.insert(0, "5000")
        self.ent_port.grid(row=0, column=3, padx=(0, 12), ipady=4)

        label("Username", 4)
        self.ent_user = self.make_entry(inner, 12)
        self.ent_user.insert(0, "User")
        self.ent_user.grid(row=0, column=5, padx=(0, 12), ipady=4)

        self.btn_connect = self.make_button(inner, "Connect", self.toggle_connection)
        self.btn_connect.grid(row=0, column=6)

    def build_chat_area(self):
        wrap = tk.Frame(self.root, bg=BG)
        wrap.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.msgs = tk.Frame(self.canvas, bg=BG)
        self.win = self.canvas.create_window((0, 0), window=self.msgs, anchor="nw")
        self.msgs.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.bind(
            "<Configure>", lambda e: self.canvas.itemconfig(self.win, width=e.width)
        )

    def build_input_bar(self):
        bar = tk.Frame(self.root, bg=WHITE)
        bar.pack(fill="x")
        inner = tk.Frame(bar, bg=WHITE)
        inner.pack(fill="x", padx=14, pady=12)

        self.ent_msg = self.make_entry(inner, 10)
        self.ent_msg.configure(font=(FONT, 11), state="disabled")
        self.ent_msg.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 10))
        self.ent_msg.bind("<Return>", lambda e: self.send_message())

        self.btn_send = self.make_button(inner, "Kirim", self.send_message)
        self.btn_send.pack(side="left")
        self.set_send_enabled(False)

    # Helpers
    def set_send_enabled(self, enabled):
        self.btn_send.config(
            state="normal" if enabled else "disabled",
            bg=PRIMARY if enabled else PRIMARY_DISABLED,
        )
        self.ent_msg.config(state="normal" if enabled else "disabled")

    def set_status(self, text, color):
        self.status.config(text=text)
        self.dot.itemconfig(self.dot_id, fill=color)

    def bubble_wrap(self):
        return max(180, int(self.canvas.winfo_width() * 0.62))

    def scroll_bottom(self):
        self.root.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def on_wheel(self, event):
        if event.num == 4:
            units = -2
        elif event.num == 5:
            units = 2
        else:
            units = -int(event.delta / 120) * 2
        self.canvas.yview_scroll(units, "units")

    # Messages
    def add_message(self, name, text, ts, mine):
        row = tk.Frame(self.msgs, bg=BG)
        row.pack(fill="x", padx=16, pady=5)
        side = "e" if mine else "w"
        holder = tk.Frame(row, bg=BG)
        holder.pack(anchor=side)

        if not mine:
            tk.Label(holder, text=name, bg=BG, fg=PRIMARY,
                     font=(FONT, 8, "bold")).pack(anchor="w", padx=4)

        tk.Label(
            holder, text=text, justify="left", wraplength=self.bubble_wrap(),
            bg=PRIMARY if mine else WHITE, fg=WHITE if mine else TEXT,
            font=(FONT, 10), padx=14, pady=9,
        ).pack(anchor=side)

        tk.Label(holder, text=ts, bg=BG, fg=MUTED,
                 font=(FONT, 7)).pack(anchor=side, padx=4)
        self.scroll_bottom()

    def add_system(self, text):
        row = tk.Frame(self.msgs, bg=BG)
        row.pack(fill="x", padx=16, pady=6)
        tk.Label(row, text=text, bg=PRIMARY_SOFT, fg=PRIMARY_DARK,
                 font=(FONT, 8), padx=12, pady=4).pack()
        self.scroll_bottom()

    def show_line(self, line):
        m = MSG_RE.match(line)
        if m:
            ts, name, text = m.groups()
            self.add_message(name, text, ts, name == self.username)
        else:
            self.add_system(line.strip("* ").strip())

    # Koneksi
    def toggle_connection(self):
        if self.sock:
            self.disconnect()
        else:
            self.connect()

    def connect(self):
        ip = self.ent_ip.get().strip()
        user = self.ent_user.get().strip() or "User"
        try:
            port = int(self.ent_port.get().strip())
            s = socket.create_connection((ip, port), timeout=5)
            s.settimeout(None)
            s.sendall((user + "\n").encode("utf-8"))
        except (ValueError, OSError) as e:
            messagebox.showerror("Gagal terhubung", str(e))
            return

        self.sock = s
        self.username = user
        threading.Thread(target=self.receive_loop, args=(s,), daemon=True).start()
        self.set_status(f"Terhubung ke {ip}:{port}", OK)
        self.btn_connect.config(text="Disconnect")
        self.set_send_enabled(True)
        self.ent_msg.focus()

    def disconnect(self):
        s, self.sock = self.sock, None
        if s:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()
        self.set_status("Terputus", ERR)
        self.btn_connect.config(text="Connect")
        self.set_send_enabled(False)

    # Thread penerima: JANGAN sentuh widget di sini, cukup isi queue.
    def receive_loop(self, s):
        try:
            reader = s.makefile("r", encoding="utf-8", newline="\n")
            for line in reader:
                self.incoming.put(line.rstrip("\n"))
        except (OSError, UnicodeDecodeError):
            pass
        self.incoming.put(DISCONNECTED)

    # Dijalankan di thread GUI setiap 100 ms.
    def process_queue(self):
        try:
            while True:
                line = self.incoming.get_nowait()
                if line == DISCONNECTED:
                    if self.sock:
                        self.add_system("Koneksi terputus dari server")
                        self.disconnect()
                else:
                    self.show_line(line)
        except queue.Empty:
            pass
        self.root.after(100, self.process_queue)

    def send_message(self):
        msg = self.ent_msg.get().strip()
        if not msg or not self.sock:
            return
        try:
            self.sock.sendall((msg.replace("\n", " ") + "\n").encode("utf-8"))
            self.ent_msg.delete(0, "end")
        except OSError:
            self.add_system("Gagal mengirim, koneksi terputus")
            self.disconnect()

    def on_close(self):
        self.disconnect()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    LanovaApp(root)
    root.mainloop()
