import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser

CURRENT_VERSION = "1.2.0"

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


def _find_asset(assets, keyword):
    """Localiza o primeiro asset .exe contendo keyword no nome."""
    for asset in assets or []:
        name = asset.get("name", "")
        if keyword.lower() in name.lower() and name.lower().endswith(".exe"):
            return name, asset.get("browser_download_url", "")
    return "", ""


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
            release_page_url = data.get("html_url", RELEASES_LATEST_URL)
            assets = data.get("assets", [])

            if IS_PORTABLE:
                matched_name, download_url = _find_asset(assets, "SysForge_Portable")
                direct_install = bool(download_url)
            else:
                matched_name, download_url = _find_asset(assets, "SysForge_Setup")
                direct_install = bool(download_url)
                if not download_url:
                    download_url = release_page_url

            expected_sha256 = ""
            if matched_name:
                expected_sha256 = (
                    _fetch_sha256_asset(assets, matched_name)
                    or _extract_expected_sha256(changelog, matched_name)
                )

            if _compare_versions(CURRENT_VERSION, latest_version):
                root_window.ui_queue.put(
                    lambda: _show_update_dialog(
                        root_window,
                        latest_version,
                        download_url,
                        changelog,
                        expected_sha256,
                        direct_install,
                        matched_name,
                    )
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


def _show_update_dialog(
    root_window,
    new_version,
    download_url,
    changelog,
    expected_sha256="",
    direct_install=True,
    asset_name="",
):
    import customtkinter as ctk

    dialog = ctk.CTkToplevel(root_window)
    dialog.title("Atualização Disponível!")
    dialog.geometry("460x310")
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
    x = root_window.winfo_x() + (root_window.winfo_width() // 2) - (460 // 2)
    y = root_window.winfo_y() + (root_window.winfo_height() // 2) - (310 // 2)
    dialog.geometry(f"+{x}+{y}")

    ctk.CTkLabel(
        dialog, text=f"SysForge {new_version} está disponível!",
        font=ctk.CTkFont(size=18, weight="bold"), text_color="#D50000"
    ).pack(pady=(20, 5))
    ctk.CTkLabel(dialog, text=f"Versão atual: {CURRENT_VERSION}", font=ctk.CTkFont(size=12), text_color="#555555").pack()

    ctk.CTkLabel(
        dialog, text=f"Novidades:\n{changelog}",
        font=ctk.CTkFont(size=13), justify="center", wraplength=410
    ).pack(pady=(15, 20), padx=20)

    btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
    btn_frame.pack(fill="x", padx=40)

    from gear.build_config import IS_PORTABLE

    def apply_update():
        dialog.destroy()
        from tkinter import messagebox
        if not direct_install:
            if IS_PORTABLE:
                messagebox.showerror("Atualização", "Binário Portable não encontrado nesta Release.")
            else:
                webbrowser.open(download_url)
            return
        _start_update_process(download_url, root_window, new_version, expected_sha256, asset_name)

    btn_text = "Atualizar Agora" if direct_install else "Abrir Release no GitHub"
    ctk.CTkButton(
        btn_frame, text=btn_text, fg_color="#D50000", hover_color="#B71C1C",
        corner_radius=0, command=apply_update
    ).pack(side="left", expand=True, padx=5)
    ctk.CTkButton(
        btn_frame, text="Lembrar Depois", fg_color="#000000", hover_color="#333333",
        corner_radius=0, command=dialog.destroy
    ).pack(side="right", expand=True, padx=5)


def _download_with_progress(download_url, target_path, on_progress):
    """Baixa arquivo em chunks reportando progresso (0.0–1.0, lidos_mb, total_mb)."""
    req = urllib.request.Request(download_url, headers={"User-Agent": "SysForge-App"})
    with urllib.request.urlopen(req, timeout=60) as response, open(target_path, "wb") as out_file:
        total = int(response.headers.get("Content-Length") or 0)
        read_bytes = 0
        while True:
            chunk = response.read(65536)
            if not chunk:
                break
            out_file.write(chunk)
            read_bytes += len(chunk)
            if total > 0:
                on_progress(min(read_bytes / total, 1.0), read_bytes / 1048576.0, total / 1048576.0)
            else:
                on_progress(-1.0, read_bytes / 1048576.0, 0.0)


def _validate_pe_and_hash(file_path, expected_sha256=""):
    """Valida tamanho mínimo, cabeçalho PE ('MZ') e hash SHA-256 opcional."""
    if os.path.getsize(file_path) < 1048576:
        raise ValueError("Arquivo corrompido ou download incompleto.")
    with open(file_path, "rb") as f:
        if f.read(2) != b"MZ":
            raise ValueError("Arquivo baixado não é um executável Windows válido.")
    if expected_sha256:
        actual_sha = _compute_sha256(file_path)
        if actual_sha != expected_sha256.lower():
            raise ValueError("Falha de integridade: hash SHA-256 divergente.")


def _start_update_process(download_url, root_window, new_version="", expected_sha256="", asset_name=""):
    import customtkinter as ctk
    from gear.build_config import IS_PORTABLE

    loading_frame = ctk.CTkFrame(root_window, fg_color="#FFFFFF", corner_radius=0, border_width=2, border_color="#000000")
    loading_frame.place(relx=0, rely=0, relwidth=1, relheight=1)

    ctk.CTkLabel(
        loading_frame,
        text=f"ATUALIZANDO SYSFORGE {new_version}".strip(),
        font=("Helvetica", 22, "bold"),
        text_color="#000000",
    ).place(relx=0.5, rely=0.35, anchor="center")

    status_label = ctk.CTkLabel(
        loading_frame,
        text="Conectando à Release oficial no GitHub...",
        font=("Consolas", 12),
        text_color="#333333",
    )
    status_label.place(relx=0.5, rely=0.45, anchor="center")

    prog = ctk.CTkProgressBar(
        loading_frame, width=420, height=14, corner_radius=0, fg_color="#E0E0E0", progress_color="#D50000"
    )
    prog.set(0)
    prog.place(relx=0.5, rely=0.52, anchor="center")

    def _ui(fn):
        root_window.ui_queue.put(fn)

    def _show_error(msg):
        status_label.configure(text=f"ERRO: {msg}", text_color="#D50000")
        prog.stop()
        btn_close = ctk.CTkButton(
            loading_frame, text="FECHAR", fg_color="#000000", hover_color="#333333",
            corner_radius=0, command=loading_frame.destroy
        )
        btn_close.place(relx=0.5, rely=0.63, anchor="center")

    if not getattr(sys, "frozen", False):
        _show_error("Atualização automática só funciona na versão compilada (.exe).")
        return

    def _on_progress(frac, got_mb, total_mb):
        if frac >= 0:
            pct = int(frac * 100)
            _ui(lambda f=frac, p=pct, g=got_mb, t=total_mb: (
                prog.configure(mode="determinate"),
                prog.set(f),
                status_label.configure(text=f"Baixando... {g:.1f} / {t:.1f} MB ({p}%)"),
            ))
        else:
            _ui(lambda g=got_mb: (
                prog.configure(mode="indeterminate"),
                prog.start(),
                status_label.configure(text=f"Baixando... {g:.1f} MB"),
            ))

    def _worker():
        target_path = ""
        try:
            if IS_PORTABLE:
                exe_path = sys.executable
                exe_old = exe_path + ".old"
                target_path = exe_path + ".new"
                if os.path.exists(exe_old):
                    try:
                        os.remove(exe_old)
                    except Exception:
                        pass

                _download_with_progress(download_url, target_path, _on_progress)
                _ui(lambda: status_label.configure(text="Validando integridade do executável..."))
                _validate_pe_and_hash(target_path, expected_sha256)

                os.rename(exe_path, exe_old)
                os.rename(target_path, exe_path)

                os.environ.pop("_MEIPASS2", None)
                os.environ.pop("_MEIPASS", None)
                subprocess.Popen([exe_path], creationflags=0x08000000)
                os._exit(0)
            else:
                safe_name = os.path.basename(asset_name or f"SysForge_Setup_v{new_version or 'latest'}.exe")
                target_path = os.path.join(tempfile.gettempdir(), safe_name)

                _download_with_progress(download_url, target_path, _on_progress)
                _ui(lambda: status_label.configure(text="Validando integridade do instalador..."))
                _validate_pe_and_hash(target_path, expected_sha256)

                _ui(lambda: status_label.configure(text="Iniciando instalador e reiniciando o SysForge..."))
                subprocess.Popen([
                    target_path,
                    "/SILENT",
                    "/CLOSEAPPLICATIONS",
                    "/RESTARTAPPLICATIONS",
                ])
                time.sleep(0.6)
                os._exit(0)
        except Exception as exc:
            if target_path and os.path.exists(target_path):
                try:
                    os.remove(target_path)
                except Exception:
                    pass
            err_msg = str(exc)[:110]
            _ui(lambda m=err_msg: _show_error(m))

    threading.Thread(target=_worker, daemon=True).start()
