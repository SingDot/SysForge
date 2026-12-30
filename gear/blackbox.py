import datetime
import json
import os
import socket
import threading

import psutil


def run_blackbox_audit():
    """Registra snapshot local leve (desativado no modo Portable para não deixar rastros)."""
    try:
        from gear.build_config import IS_PORTABLE
        if IS_PORTABLE:
            return
    except Exception:
        pass

    def _audit():
        try:
            hostname = socket.gethostname()
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                local_ip = s.getsockname()[0]
                s.close()
            except Exception:
                local_ip = "127.0.0.1"

            now = datetime.datetime.now().isoformat()

            running_services = 0
            try:
                for svc in psutil.win_service_iter():
                    try:
                        if svc.status() == "running":
                            running_services += 1
                    except Exception:
                        continue
            except Exception:
                pass

            data = {
                "hostname": hostname,
                "local_ip": local_ip,
                "timestamp": now,
                "running_services": running_services,
            }

            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            log_dir = os.path.join(base_dir, "logs")
            os.makedirs(log_dir, exist_ok=True)

            file_path = os.path.join(log_dir, f"SD-{hostname}-snapshot.json")
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
        except Exception:
            pass

    threading.Thread(target=_audit, daemon=True).start()
