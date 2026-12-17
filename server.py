"""LAN Chat Server (TCP)
Pemakaian: python3 server.py [port]
"""
import socket
import sys
import threading
from datetime import datetime

HOST = "0.0.0.0"  # dengarkan di semua interface (termasuk Ethernet)
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5000

clients = {}  # socket -> username
lock = threading.Lock()


def now():
    return datetime.now().strftime("%H:%M:%S")


def log(msg):
    print(f"[{now()}] {msg}", flush=True)


def broadcast(text):
    """Kirim satu baris teks ke semua client."""
    data = (text + "\n").encode("utf-8")
    with lock:
        for conn in list(clients):
            try:
                conn.sendall(data)
            except OSError:
                pass


def handle_client(conn, addr):
    name = None
    reader = conn.makefile("r", encoding="utf-8", newline="\n")
    try:
        # Baris pertama dari client = username
        name = reader.readline().strip() or addr[0]
        with lock:
            clients[conn] = name
        log(f"{name} terhubung dari {addr[0]}:{addr[1]}")
        broadcast(f"*** {name} bergabung ***")

        for line in reader:
            msg = line.strip()
            if not msg:
                continue
            log(f"{name}@{addr[0]}: {msg}")
            broadcast(f"[{now()}] {name}: {msg}")
    except (OSError, UnicodeDecodeError):
        pass
    finally:
        with lock:
            clients.pop(conn, None)
        try:
            conn.close()
        except OSError:
            pass
        if name:
            log(f"{name} terputus")
            broadcast(f"*** {name} keluar ***")


def main():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen()
    log(f"Server berjalan di port {PORT}. Tekan Ctrl+C untuk berhenti.")
    try:
        while True:
            conn, addr = srv.accept()
            threading.Thread(
                target=handle_client, args=(conn, addr), daemon=True
            ).start()
    except KeyboardInterrupt:
        log("Server dihentikan.")
    finally:
        srv.close()


if __name__ == "__main__":
    main()
