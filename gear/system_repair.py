import subprocess
import os

CREATE_NO_WINDOW = 0x08000000

def _run_bg(cmd, cb=None):
    try:
        p = subprocess.run(cmd, creationflags=CREATE_NO_WINDOW, capture_output=True, text=True, encoding='cp850', errors='ignore')
        if p.returncode == 0:
            if cb: cb("✅ Concluído.")
            return True
        else:
            if cb: cb(f"⚠️ Aviso (código {p.returncode}).")
            return False
    except Exception as e:
        if cb: cb(f"❌ Falha: {e}")
        return False

def force_restore_point(cb=None):
    if cb: cb("⏳ Criando Ponto de Restauração...")
    subprocess.run(["powershell", "-NoProfile", "-Command", "Enable-ComputerRestore -Drive 'C:\'"], creationflags=CREATE_NO_WINDOW)
    return _run_bg(["powershell", "-NoProfile", "-Command", "Checkpoint-Computer -Description 'SysForge_Backup' -RestorePointType 'MODIFY_SETTINGS'"], cb)

def repair_sfc_dism(cb=None):
    if cb: cb("⏳ DISM: restaurando a imagem do Windows (pode levar 10-20 min, aguarde)...")
    dism_ok = _run_bg(["dism", "/Online", "/Cleanup-Image", "/RestoreHealth"])
    if cb: cb("✅ DISM concluído." if dism_ok else "⚠️ DISM retornou aviso (seguindo para o SFC).")
    if cb: cb("⏳ SFC: verificando arquivos do sistema (pode levar alguns minutos)...")
    sfc_ok = _run_bg(["sfc", "/scannow"])
    if cb:
        if sfc_ok:
            cb("✅ Reparo concluído (DISM + SFC). Nenhum problema pendente.")
        else:
            cb("⚠️ SFC finalizou com avisos. Se persistir, reinicie e rode novamente.")
    return dism_ok and sfc_ok

def repair_disk_chkdsk(cb=None):
    if cb: cb("⏳ Agendando Chkdsk (Reparo físico/lógico) para o próximo Boot...")
    cmd = ["cmd", "/c", "echo Y | chkdsk C: /f /r /x"]
    return _run_bg(cmd, cb)

def reset_windows_update(cb=None):
    if cb: cb("⏳ Recriando cache do Windows Update...")
    cmd = [
        "cmd", "/c",
        "net stop wuauserv & net stop cryptSvc & net stop bits & net stop msiserver & "
        "ren C:\\Windows\\SoftwareDistribution SoftwareDistribution.old & "
        "ren C:\\Windows\\System32\\catroot2 catroot2.old & "
        "net start wuauserv & net start cryptSvc & net start bits & net start msiserver"
    ]
    return _run_bg(cmd, cb)
