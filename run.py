import uvicorn
import socket
import sys

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('127.0.0.1', port)) == 0

if __name__ == "__main__":
    local_ip = get_local_ip()
    port = 8080 if is_port_in_use(8000) else 8000
    
    # Allow manual override via command line: python run.py 8080
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])

    print("\n" + "="*65)
    print(" 🚀 BUJANG - BUDGET URIP JAWA TENGAH")
    print("    Aplikasi Budgeting & Rekap Biaya Rumah Tangga")
    print("="*65)
    print(f" ▶ Web Dashboard & UI       : http://localhost:{port}")
    print(f" ▶ Dokumentasi API (Swagger): http://localhost:{port}/docs")
    print(f" ▶ Android Emulator URL     : http://10.0.2.2:{port}")
    print(f" ▶ HP Android Fisik (WiFi)  : http://{local_ip}:{port}")
    print("="*65 + "\n")

    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=False)

