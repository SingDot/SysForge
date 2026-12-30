import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

CURRENT_VERSION = "1.1.8"

# Fonte única de verdade para todas as rotas do GitHub usadas pelo OTA.
GITHUB_OWNER = "SingDot"
GITHUB_REPO = "SysForge"

API_URL = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases"
RELEASES_LATEST_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"


def _compare_versions(v1, v2):
    """Comparação semântica de versões. Retorna True se v2 > v1."""
    try:
        parts1 = [int(x) for x in v1.split(".")]
        parts2 = [int(x) for x in v2.split(".")]
        max_len = max(len(parts1), len(parts2))
        parts1.extend([0] * (max_len - len(parts1)))
        parts2.extend([0] * (max_len - len(parts2)))
        return parts2 > parts1
    except (ValueError, AttributeError):
        return False


def _extract_expected_sha256(changelog, asset_name):
    """Extrai hash SHA-256 opcional das notas da Release ou de metadados."""
    if not changelog:
        return ""
    pattern_named = rf"([0-9a-fA-F]{{64}})\s+\*?{re.escape(asset_name)}"
    match = re.search(pattern_named, changelog)
    if match:
        return match.group(1).lower()
    match = re.search(r"sha256\s*[:=]\s*([0-9a-fA-F]{64})", changelog, re.IGNORECASE)
    if match:
        return match.group(1).lower()
    return ""


def _fetch_sha256_asset(assets, target_name):
    """Se houver asset .sha256 na Release, baixa o hash esperado."""
    if not assets or not target_name:
        return ""
    for asset in assets:
        name = asset.get("name", "")
        if name.lower() == f"{target_name}.sha256".lower() or name.lower() == "sha256sums.txt":
            url = asset.get("browser_download_url", "")
            if not url:
                continue
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "SysForge-App"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    text = resp.read(8192).decode("utf-8", errors="ignore")
                found = _extract_expected_sha256(text, target_name)
                if found:
                    return found
                match = re.search(r"\b([0-9a-fA-F]{64})\b", text)
                if match:
                    return match.group(1).lower()
            except Exception:
                continue
    return ""


def _compute_sha256(file_path):
    digest = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def check_for_updates(root_window, manual=False):
    """Verifica se há atualizações no GitHub e notifica o usuário."""
    def _check():
        try:
            cache_buster_url = f"{API_URL}?t={int(time.time())}"
            headers = {"User-Agent": "SysForge-App", "Accept": "application/vnd.github.v3+json"}
            req = urllib.request.Request(cache_buster_url, headers=headers)
            try:
                response = urllib.request.urlopen(req, timeout=8)
                data = json.loads(response.read().decode("utf-8", errors="ignore"))
            except urllib.error.HTTPError as e:
                if e.code != 404 and manual:
                    from tkinter import messagebox
                    code = e.code
                    root_window.ui_queue.put(
                        lambda c=code: messagebox.showerror(
                            "Erro de Comunicação", f"Falha ao consultar a API do GitHub:\nHTTP Error {c}"
                        )
                    )
                return

            from gear.build_config import IS_PORTABLE

            tag_name = data.get("tag_name", "")
            latest_version = tag_name.lstrip("v") if tag_name else CURRENT_VERSION
            changelog = data.get("body", "Melhorias de estabilidade e segurança.")

            download_url = ""
            expected_sha256 = ""
            if IS_PORTABLE:
                assets = data.get("assets", [])
                matched_name = ""
                for asset in assets:
                    asset_name = asset.get("name", "")
                    if "SysForge_Portable" in asset_name and asset_name.lower().endswith(".exe"):
                        download_url = asset.get("browser_download_url", "")
                        matched_name = asset_name
                        break
                if matched_name:
                    expected_sha256 = (
                        _fetch_sha256_asset(assets, matched_name)
                        or _extract_expected_sha256(changelog, matched_name)
                    )
            else:
                download_url = data.get("html_url", RELEASES_LATEST_URL)

            if _compare_versions(CURRENT_VERSION, latest_version):
                root_window.ui_queue.put(
                    lambda: _show_update_dialog(root_window, latest_version, download_url, changelog, expected_sha256)
                )
            elif manual:
                root_window.ui_queue.put(lambda: _show_no_update_dialog(root_window))

        except Exception as e:
            if manual:
                from tkinter import messagebox
                err_msg = str(e)
                root_window.ui_queue.put(
                    lambda msg=err_msg: messagebox.showerror(
                        "Erro de Comunicação", f"Falha ao consultar a API do GitHub:\n{msg}"
                    )
                )

    threading.Thread(target=_check, daemon=True).start()


def _show_no_update_dialog(root_window):
    from tkinter import messagebox
    messagebox.showinfo("Atualização", f"O SysForge já está na última versão ({CURRENT_VERSION}).")


def _show_update_dialog(root_window, new_version, download_url, changelog, expected_sha256=""):
    import customtkinter as ctk

    dialog = ctk.CTkToplevel(root_window)
    dialog.title("Atualização Disponível!")
    dialog.geometry("450x310")
    dialog.attributes("-topmost", True)
    dialog.resizable(False, False)

    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    icon_path = os.path.join(base_dir, "icon.ico")
    if os.path.exists(icon_path):
        try:
            dialog.iconbitmap(icon_path)
        except Exception:
            pass

    dialog.update_idletasks()
    x = root_window.winfo_x() + (root_window.winfo_width() // 2) - (450 // 2)
    y = root_window.winfo_y() + (root_window.winfo_height() // 2) - (310 // 2)
    dialog.geometry(f"+{x}+{y}")

    ctk.CTkLabel(
        dialog, text=f"SysForge {new_version} está disponível!",
        font=ctk.CTkFont(size=18, weight="bold"), text_color="#3B82F6"
    ).pack(pady=(20, 5))
    ctk.CTkLabel(dialog, text=f"Versão atual: {CURRENT_VERSION}", font=ctk.CTkFont(size=12), text_color="gray").pack()

    ctk.CTkLabel(
        dialog, text=f"Novidades:\n{changelog}",
        font=ctk.CTkFont(size=13), justify="center", wraplength=400
    ).pack(pady=(15, 20), padx=20)

    btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
    btn_frame.pack(fill="x", padx=40)

    from gear.build_config import IS_PORTABLE

    def apply_update():
        dialog.destroy()
        from tkinter import messagebox
        if IS_PORTABLE:
            if not download_url:
                messagebox.showerror("Atualização", "Binário Portable não encontrado nesta Release.")
                return
            messagebox.showinfo(
                "Atualização Iniciada",
                "Baixando o novo executável Portable em background. O SysForge será reiniciado automaticamente ao concluir.",
            )
            _start_update_process(download_url, root_window, expected_sha256)
        else:
            messagebox.showinfo(
                "Atualização Direcionada",
                "Como você está usando a versão Host, o navegador será aberto para baixar o novo Instalador de bancada.",
            )
            import webbrowser
            webbrowser.open(download_url)

    btn_text = "Atualizar Agora" if IS_PORTABLE else "Baixar Novo Instalador"
    ctk.CTkButton(btn_frame, text=btn_text, fg_color="#16A34A", hover_color="#15803D", command=apply_update).pack(side="left", expand=True, padx=5)
    ctk.CTkButton(btn_frame, text="Lembrar Depois", fg_color="#334155", hover_color="#1E293B", command=dialog.destroy).pack(side="right", expand=True, padx=5)


def _start_update_process(download_url, root_window, expected_sha256=""):
    import customtkinter as ctk

    loading_frame = ctk.CTkFrame(root_window, fg_color="#0F172A", corner_radius=0)
    loading_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
    ctk.CTkLabel(
        loading_frame, text="Atualização do SysForge",
        font=("Inter", 24, "bold"), text_color="#F8FAFC"
    ).place(relx=0.5, rely=0.35, anchor="center")
    status_label = ctk.CTkLabel(
        loading_frame, text="Baixando atualização em background...",
        font=("Inter", 14), text_color="#94A3B8"
    )
    status_label.place(relx=0.5, rely=0.45, anchor="center")
    root_window.update()

    if not getattr(sys, "frozen", False):
        status_label.configure(text="Atualização automática só funciona na versão compilada (.exe)")
        root_window.update()
        return

    exe_path = sys.executable
    exe_old = exe_path + ".old"
    exe_new = exe_path + ".new"

    try:
        if os.path.exists(exe_old):
            try:
                os.remove(exe_old)
            except Exception:
                pass

        req = urllib.request.Request(download_url, headers={"User-Agent": "SysForge-App"})
        with urllib.request.urlopen(req, timeout=30) as response, open(exe_new, "wb") as out_file:
            out_file.write(response.read())

        if os.path.getsize(exe_new) < 1048576:
            raise ValueError("Arquivo corrompido ou download incompleto.")

        with open(exe_new, "rb") as f:
            if f.read(2) != b"MZ":
                raise ValueError("Arquivo baixado não é um executável Windows válido.")

        if expected_sha256:
            actual_sha = _compute_sha256(exe_new)
            if actual_sha != expected_sha256.lower():
                raise ValueError("Falha de integridade: hash SHA-256 divergente.")

        os.rename(exe_path, exe_old)
        os.rename(exe_new, exe_path)

        os.environ.pop("_MEIPASS2", None)
        os.environ.pop("_MEIPASS", None)

        subprocess.Popen([exe_path], creationflags=0x08000000)
        os._exit(0)
    except Exception as e:
        status_label.configure(text=f"Erro fatal: {e}")
        root_window.update()
        if os.path.exists(exe_new):
            try:
                os.remove(exe_new)
            except Exception:
                pass
