"""
SysForge - View de Rede, Modem e Segurança (SD-02)
Interface brutalista seguindo os design tokens do SysForge (#FFFFFF / #000000 / #D50000).
"""
import threading
import tkinter.filedialog as filedialog
import tkinter.messagebox as messagebox

import customtkinter as ctk

from gear.network_security import (
    DNS_PRESETS,
    apply_dns_preset,
    audit_windows_security,
    build_json_report,
    build_text_report,
    check_router_ports,
    detect_network_and_router,
    flush_dns_and_arp,
    get_bluetooth_devices,
    open_hosts_in_notepad,
    open_router_url,
    open_windows_security,
    renew_dhcp_ip,
    reset_windows_proxy,
    restore_default_hosts,
    run_security_cleanup,
    scan_lan_devices,
    update_defender_and_quick_scan,
)
from gear.repair_protocols import protocolo_reparo_rede
from worker.thread_manager import LOG

BG = "#FFFFFF"
BORDER = "#000000"
ACCENT = "#D50000"
ACCENT_HVR = "#B71C1C"
MUTED = "#F0F0F0"


def _safe_after(widget, fn):
    """Agenda callback na UI thread apenas se o widget ainda existir."""
    try:
        if widget.winfo_exists():
            widget.after(0, fn)
    except Exception:
        pass


def build_security_view(view):
    state = {
        "net": None,
        "sec": None,
        "lan": [],
        "bt": [],
        "router_ports": [],
        "busy": False,
        "tab": "modem",
    }

    # ── Header ──────────────────────────────────────────────
    header = ctk.CTkFrame(view, fg_color="transparent")
    header.pack(fill="x", pady=(0, 6))

    ctk.CTkLabel(
        header, text="REDE & SEGURANÇA", font=("Helvetica", 24, "bold"), text_color="#000000"
    ).pack(anchor="w", padx=4)
    ctk.CTkLabel(
        header,
        text="DETECÇÃO DE MODEM, VARREDURA LAN, AUDITORIA DO SISTEMA E PROTEÇÃO",
        font=("Consolas", 12),
        text_color="#000000",
    ).pack(anchor="w", padx=4, pady=(2, 0))

    # ── Top Action Ribbon ───────────────────────────────────
    ribbon = ctk.CTkFrame(view, fg_color="transparent")
    ribbon.pack(fill="x", pady=(6, 6))

    # ── Segmented Tabs ──────────────────────────────────────
    tab_bar = ctk.CTkFrame(view, fg_color="transparent")
    tab_bar.pack(fill="x", pady=(2, 6))

    tab_btns = {}
    tab_frames = {}

    content = ctk.CTkFrame(view, fg_color="transparent")
    content.pack(fill="both", expand=True, pady=(0, 8))

    # ── Bottom Status Bar ───────────────────────────────────
    action_bar = ctk.CTkFrame(
        view, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0, height=50
    )
    action_bar.pack(fill="x", side="bottom")
    action_bar.pack_propagate(False)

    lbl_status = ctk.CTkLabel(
        action_bar,
        text="PRONTO — CLIQUE EM [ DIAGNOSTICAR TUDO ] PARA INICIAR.",
        font=("Consolas", 12, "bold"),
        text_color="#000000",
    )
    lbl_status.pack(side="left", padx=14)

    progress = ctk.CTkProgressBar(
        action_bar, width=140, height=10, corner_radius=0, fg_color="#E0E0E0", progress_color=ACCENT
    )
    progress.set(0)

    busy_buttons = []

    def set_busy(flag, msg=""):
        state["busy"] = flag
        if msg:
            lbl_status.configure(text=msg)
        for btn in busy_buttons:
            try:
                btn.configure(state="disabled" if flag else "normal")
            except Exception:
                pass
        if flag:
            progress.pack(side="right", padx=14)
            progress.configure(mode="indeterminate")
            progress.start()
        else:
            progress.stop()
            progress.pack_forget()

    def run_bg(status_msg, worker_fn, done_fn=None):
        if state["busy"]:
            return
        set_busy(True, status_msg)

        def _task():
            try:
                res = worker_fn()
                err = None
            except Exception as exc:
                res = None
                err = exc

            def _finish():
                set_busy(False)
                if err is not None:
                    lbl_status.configure(text=f"ERRO: {str(err)[:90]}")
                    LOG.add(f"[REDE & SEGURANÇA] Erro: {err}")
                elif done_fn:
                    done_fn(res)

            _safe_after(view, _finish)

        threading.Thread(target=_task, daemon=True).start()

    def switch_tab(key):
        state["tab"] = key
        for k, frame in tab_frames.items():
            frame.pack_forget()
            btn = tab_btns[k]
            if k == key:
                btn.configure(fg_color="#000000", text_color="#FFFFFF")
            else:
                btn.configure(fg_color="#FFFFFF", text_color="#000000")
        tab_frames[key].pack(fill="both", expand=True)

    for key, label in [
        ("modem", "MODEM & REDE"),
        ("lan", "DISPOSITIVOS LAN"),
        ("security", "AUDITORIA & LIMPEZA"),
    ]:
        b = ctk.CTkButton(
            tab_bar,
            text=label,
            font=("Consolas", 12, "bold"),
            corner_radius=0,
            border_width=1,
            border_color=BORDER,
            fg_color="#FFFFFF",
            hover_color="#333333",
            text_color="#000000",
            height=30,
            width=190,
            command=lambda k=key: switch_tab(k),
        )
        b.pack(side="left", padx=(0, 6))
        tab_btns[key] = b
        tab_frames[key] = ctk.CTkFrame(content, fg_color="transparent")

    # ════════════════════════════════════════════════════════
    #  TAB 1: MODEM & REDE
    # ════════════════════════════════════════════════════════
    t_modem = tab_frames["modem"]

    kpi_row = ctk.CTkFrame(t_modem, fg_color="transparent")
    kpi_row.pack(fill="x", pady=(0, 8))
    for i in range(4):
        kpi_row.grid_columnconfigure(i, weight=1, uniform="kpi")

    kpi_labels = {}
    kpi_specs = [
        ("gateway", "GATEWAY / MODEM"),
        ("local_ip", "IP LOCAL / CONEXÃO"),
        ("dns", "DNS ATIVO"),
        ("internet", "INTERNET / PING"),
    ]
    for idx, (k, title) in enumerate(kpi_specs):
        card = ctk.CTkFrame(kpi_row, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0)
        card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 6, 0))
        ctk.CTkLabel(card, text=title, font=("Consolas", 10, "bold"), text_color="#555555").pack(
            anchor="w", padx=10, pady=(6, 0)
        )
        val_lbl = ctk.CTkLabel(card, text="—", font=("Consolas", 13, "bold"), text_color="#000000")
        val_lbl.pack(anchor="w", padx=10, pady=(2, 2))
        sub_lbl = ctk.CTkLabel(card, text="Aguardando diagnóstico", font=("Consolas", 10), text_color="#555555")
        sub_lbl.pack(anchor="w", padx=10, pady=(0, 6))
        kpi_labels[k] = (val_lbl, sub_lbl)

    modem_scroll = ctk.CTkScrollableFrame(
        t_modem, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0
    )
    modem_scroll.pack(fill="both", expand=True)

    # Detalhes do Modem
    modem_box = ctk.CTkFrame(modem_scroll, fg_color=MUTED, border_width=1, border_color=BORDER, corner_radius=0)
    modem_box.pack(fill="x", padx=8, pady=(8, 6))

    ctk.CTkLabel(
        modem_box, text="MODEM / ROTEADOR ATIVO NA REDE", font=("Helvetica", 13, "bold"), text_color="#000000"
    ).pack(anchor="w", padx=12, pady=(8, 4))

    lbl_modem_detail = ctk.CTkLabel(
        modem_box,
        text="Clique em [ DIAGNOSTICAR TUDO ] para detectar o modem, MAC, fabricante, IP público e status Wi-Fi.",
        font=("Consolas", 11),
        text_color="#000000",
        justify="left",
        anchor="w",
    )
    lbl_modem_detail.pack(fill="x", padx=12, pady=(0, 8))

    modem_btns = ctk.CTkFrame(modem_box, fg_color="transparent")
    modem_btns.pack(fill="x", padx=12, pady=(0, 10))

    def _open_primary_router():
        net = state["net"]
        if not net or not net.get("admin_urls"):
            messagebox.showinfo("Modem", "Execute o diagnóstico primeiro para localizar o IP do modem.")
            return
        open_router_url(net["admin_urls"][0])
        lbl_status.configure(text=f"ABRINDO PAINEL: {net['admin_urls'][0]}")

    def _open_vivo_padrao():
        net = state["net"]
        gw = net.get("gateway_ip", "") if net else ""
        if not gw:
            messagebox.showinfo("Modem", "Execute o diagnóstico primeiro.")
            return
        url = f"http://{gw}/padrao"
        open_router_url(url)
        lbl_status.configure(text=f"ABRINDO PAINEL AVANÇADO: {url}")

    def _copy_gateway_ip():
        net = state["net"]
        gw = net.get("gateway_ip", "") if net else ""
        if not gw:
            messagebox.showinfo("Modem", "Execute o diagnóstico primeiro.")
            return
        view.clipboard_clear()
        view.clipboard_append(gw)
        lbl_status.configure(text=f"IP DO MODEM COPIADO: {gw}")

    def _check_modem_ports():
        net = state["net"]
        gw = net.get("gateway_ip", "") if net else ""
        if not gw:
            messagebox.showinfo("Modem", "Execute o diagnóstico primeiro.")
            return

        def _done(ports):
            state["router_ports"] = ports
            lines = []
            risky = 0
            for p in ports:
                st = "ABERTA" if p["open"] else "Fechada"
                flag = " [!]" if p["risk"] != "OK" else ""
                if p["risk"] != "OK":
                    risky += 1
                lines.append(f"  {p['port']:<5} {p['service']:<28} -> {st}{flag}")
            lbl_ports.configure(text="\n".join(lines))
            msg = f"PORTAS DO MODEM VERIFICADAS ({risky} alerta(s))."
            lbl_status.configure(text=msg)
            LOG.add(f"[MODEM] Portas checadas em {gw}: {risky} alerta(s).")

        run_bg(f"VERIFICANDO PORTAS EM {gw}...", lambda: check_router_ports(gw), _done)

    btn_open_modem = ctk.CTkButton(
        modem_btns,
        text="[ ABRIR PAINEL DO MODEM ]",
        font=("Helvetica", 11, "bold"),
        fg_color=ACCENT,
        hover_color=ACCENT_HVR,
        corner_radius=0,
        height=30,
        command=_open_primary_router,
    )
    btn_open_modem.pack(side="left", padx=(0, 6))

    btn_open_padrao = ctk.CTkButton(
        modem_btns,
        text="[ ABRIR /PADRAO ]",
        font=("Helvetica", 11, "bold"),
        fg_color="#000000",
        hover_color="#333333",
        corner_radius=0,
        height=30,
        command=_open_vivo_padrao,
    )
    btn_open_padrao.pack_forget()

    btn_copy_gw = ctk.CTkButton(
        modem_btns,
        text="[ COPIAR IP ]",
        font=("Helvetica", 11, "bold"),
        fg_color="#000000",
        hover_color="#333333",
        corner_radius=0,
        height=30,
        command=_copy_gateway_ip,
    )
    btn_copy_gw.pack(side="left", padx=(0, 6))

    btn_check_ports = ctk.CTkButton(
        modem_btns,
        text="[ CHECK PORTAS MODEM ]",
        font=("Helvetica", 11, "bold"),
        fg_color="#000000",
        hover_color="#333333",
        corner_radius=0,
        height=30,
        command=_check_modem_ports,
    )
    btn_check_ports.pack(side="left")
    busy_buttons.append(btn_check_ports)

    # Portas do Modem
    ports_box = ctk.CTkFrame(modem_scroll, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0)
    ports_box.pack(fill="x", padx=8, pady=6)
    ctk.CTkLabel(
        ports_box, text="PORTAS DO GATEWAY LOCAL (MODEM)", font=("Helvetica", 12, "bold"), text_color="#000000"
    ).pack(anchor="w", padx=12, pady=(8, 2))
    lbl_ports = ctk.CTkLabel(
        ports_box,
        text="Nenhuma verificação de portas executada ainda.",
        font=("Consolas", 11),
        text_color="#333333",
        justify="left",
        anchor="w",
    )
    lbl_ports.pack(fill="x", padx=12, pady=(0, 8))

    # DNS Seguro e Ações de Rede
    net_ops = ctk.CTkFrame(modem_scroll, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0)
    net_ops.pack(fill="x", padx=8, pady=(6, 8))

    ctk.CTkLabel(
        net_ops, text="DNS SEGURO & REPAROS DE REDE", font=("Helvetica", 12, "bold"), text_color="#000000"
    ).pack(anchor="w", padx=12, pady=(8, 6))

    dns_row = ctk.CTkFrame(net_ops, fg_color="transparent")
    dns_row.pack(fill="x", padx=12, pady=(0, 8))

    dns_menu = ctk.CTkOptionMenu(
        dns_row,
        values=list(DNS_PRESETS.keys()),
        font=("Consolas", 11),
        dropdown_font=("Consolas", 11),
        fg_color="#FFFFFF",
        button_color="#000000",
        button_hover_color="#333333",
        text_color="#000000",
        corner_radius=0,
        width=280,
    )
    dns_menu.set("Cloudflare (1.1.1.1 / 1.0.0.1)")
    dns_menu.pack(side="left", padx=(0, 8))

    def _apply_dns():
        net = state["net"]
        adapter = net.get("adapter_name", "") if net else ""
        if not adapter or adapter == "N/D":
            messagebox.showinfo("DNS", "Execute [ DIAGNOSTICAR TUDO ] primeiro para identificar o adaptador ativo.")
            return
        preset = dns_menu.get()

        def _done(res):
            ok, msg = res
            lbl_status.configure(text=msg.upper() if ok else f"FALHA: {msg}")
            LOG.add(f"[DNS] {msg}")
            if ok:
                messagebox.showinfo("DNS Atualizado", msg)
            else:
                messagebox.showwarning("DNS", msg)

        run_bg("APLICANDO DNS...", lambda: apply_dns_preset(adapter, preset), _done)

    btn_dns = ctk.CTkButton(
        dns_row,
        text="[ APLICAR DNS ]",
        font=("Helvetica", 11, "bold"),
        fg_color="#000000",
        hover_color="#333333",
        corner_radius=0,
        height=28,
        command=_apply_dns,
    )
    btn_dns.pack(side="left")
    busy_buttons.append(btn_dns)

    net_btns = ctk.CTkFrame(net_ops, fg_color="transparent")
    net_btns.pack(fill="x", padx=12, pady=(0, 10))

    def _flush_dns():
        def _done(res):
            ok, msg = res
            lbl_status.configure(text=msg)
            LOG.add(f"[REDE] {msg}")
        run_bg("LIMPANDO CACHE DNS & ARP...", flush_dns_and_arp, _done)

    def _renew_ip():
        if not messagebox.askyesno(
            "Renovar IP (DHCP)",
            "Isso libera e solicita um novo IP local ao roteador (a conexão cai por alguns segundos).\nContinuar?",
        ):
            return

        def _done(res):
            ok, msg = res
            lbl_status.configure(text=msg)
            LOG.add(f"[REDE] {msg}")
        run_bg("RENOVANDO IP DHCP...", renew_dhcp_ip, _done)

    def _full_net_repair():
        if not messagebox.askyesno(
            "Reparo Completo de Rede",
            "Executa reset de Winsock, TCP/IP e flush DNS.\nPode exigir reinicialização do PC.\nContinuar?",
        ):
            return

        def _done(msg):
            lbl_status.configure(text=msg)
            LOG.add(f"[REDE] {msg}")
            messagebox.showinfo("Reparo de Rede", f"{msg}\n\nReinicie o PC se notar instabilidade.")
        run_bg("REDEFININDO WINSOCK / TCP-IP...", protocolo_reparo_rede, _done)

    for txt, cmd in [
        ("[ LIMPAR CACHE DNS & ARP ]", _flush_dns),
        ("[ RENOVAR IP (DHCP) ]", _renew_ip),
        ("[ REPARO COMPLETO (WINSOCK) ]", _full_net_repair),
    ]:
        b = ctk.CTkButton(
            net_btns,
            text=txt,
            font=("Helvetica", 11, "bold"),
            fg_color="#000000",
            hover_color="#333333",
            corner_radius=0,
            height=28,
            command=cmd,
        )
        b.pack(side="left", padx=(0, 6))
        busy_buttons.append(b)

    # ════════════════════════════════════════════════════════
    #  TAB 2: DISPOSITIVOS LAN
    # ════════════════════════════════════════════════════════
    t_lan = tab_frames["lan"]

    lan_top = ctk.CTkFrame(t_lan, fg_color="transparent")
    lan_top.pack(fill="x", pady=(0, 6))

    lbl_lan_info = ctk.CTkLabel(
        lan_top,
        text="DISPOSITIVOS DETECTADOS: 0 (execute o scan da rede local)",
        font=("Consolas", 12, "bold"),
        text_color="#000000",
    )
    lbl_lan_info.pack(side="left", padx=4)

    lan_scroll = ctk.CTkScrollableFrame(
        t_lan, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0
    )
    lan_scroll.pack(fill="both", expand=True)

    def render_lan(devices, bt_devices=None):
        bt_devices = bt_devices if bt_devices is not None else []
        for w in lan_scroll.winfo_children():
            w.destroy()
        lbl_lan_info.configure(
            text=f"DISPOSITIVOS LAN: {len(devices)}  |  BLUETOOTH: {len(bt_devices)}"
        )

        hdr = ctk.CTkFrame(lan_scroll, fg_color="#000000", corner_radius=0, height=28)
        hdr.pack(fill="x", padx=2, pady=(2, 2))
        hdr.pack_propagate(False)
        cols = [("IP", 130), ("MAC", 160), ("PAPEL", 140), ("HOSTNAME", 210), ("FABRICANTE", 200)]
        for text, width in cols:
            ctk.CTkLabel(
                hdr, text=text, width=width, anchor="w", font=("Consolas", 11, "bold"), text_color="#FFFFFF"
            ).pack(side="left", padx=6)

        if not devices:
            ctk.CTkLabel(
                lan_scroll,
                text="Nenhum dispositivo LAN listado. Clique em [ SCAN REDE (LAN) ].",
                font=("Consolas", 11),
                text_color="#555555",
            ).pack(anchor="w", padx=12, pady=10)
        else:
            for idx, d in enumerate(devices):
                row_bg = "#FFFFFF" if idx % 2 == 0 else "#F5F5F5"
                row = ctk.CTkFrame(lan_scroll, fg_color=row_bg, corner_radius=0, height=26)
                row.pack(fill="x", padx=2, pady=1)
                row.pack_propagate(False)
                role_color = ACCENT if "GATEWAY" in d["role"] else ("#000000" if d["role"] == "ESTE PC" else "#333333")
                values = [
                    (d["ip"], 130, "#000000"),
                    (d["mac"], 160, "#333333"),
                    (d["role"], 140, role_color),
                    (d["hostname"][:26], 210, "#000000"),
                    (d["vendor"][:26], 200, "#333333"),
                ]
                for val, width, col in values:
                    ctk.CTkLabel(
                        row, text=val, width=width, anchor="w", font=("Consolas", 11), text_color=col
                    ).pack(side="left", padx=6)

        bt_box = ctk.CTkFrame(lan_scroll, fg_color=MUTED, border_width=1, border_color=BORDER, corner_radius=0)
        bt_box.pack(fill="x", padx=2, pady=(10, 4))
        ctk.CTkLabel(
            bt_box, text="DISPOSITIVOS BLUETOOTH ATIVOS", font=("Helvetica", 12, "bold"), text_color="#000000"
        ).pack(anchor="w", padx=10, pady=(6, 2))
        if not bt_devices:
            ctk.CTkLabel(
                bt_box,
                text="Nenhum dispositivo Bluetooth ativo detectado.",
                font=("Consolas", 11),
                text_color="#555555",
            ).pack(anchor="w", padx=12, pady=(0, 6))
        else:
            for b in bt_devices:
                ctk.CTkLabel(
                    bt_box,
                    text=f"• {b['name']}  [{b['status']}]",
                    font=("Consolas", 11),
                    text_color="#000000",
                    anchor="w",
                ).pack(anchor="w", padx=12, pady=1)
            ctk.CTkFrame(bt_box, height=4, fg_color="transparent").pack()

    render_lan([], [])

    # ════════════════════════════════════════════════════════
    #  TAB 3: AUDITORIA & LIMPEZA DE SEGURANÇA
    # ════════════════════════════════════════════════════════
    t_sec = tab_frames["security"]

    sec_top = ctk.CTkFrame(t_sec, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0)
    sec_top.pack(fill="x", pady=(0, 6))

    lbl_score = ctk.CTkLabel(
        sec_top, text="SCORE DE SEGURANÇA: -- / 100", font=("Helvetica", 16, "bold"), text_color="#000000"
    )
    lbl_score.pack(side="left", padx=14, pady=10)

    lbl_verdict = ctk.CTkLabel(
        sec_top, text="AGUARDANDO", font=("Consolas", 12, "bold"), text_color="#555555"
    )
    lbl_verdict.pack(side="left", padx=10, pady=10)

    score_bar = ctk.CTkProgressBar(
        sec_top, width=220, height=12, corner_radius=0, fg_color="#E0E0E0", progress_color="#000000"
    )
    score_bar.set(0)
    score_bar.pack(side="right", padx=14, pady=12)

    sec_actions = ctk.CTkFrame(t_sec, fg_color="transparent")
    sec_actions.pack(fill="x", pady=(0, 6))

    def _run_sec_cleanup():
        def _done(res):
            ok, msg = res
            lbl_status.configure(text=msg)
            LOG.add(f"[SEGURANÇA] Limpeza: {msg}")
            messagebox.showinfo("Limpeza de Segurança", msg)
        run_bg("EXECUTANDO LIMPEZA DE SEGURANÇA...", run_security_cleanup, _done)

    def _reset_proxy():
        ok, msg = reset_windows_proxy()
        lbl_status.configure(text=msg)
        LOG.add(f"[SEGURANÇA] {msg}")
        if ok:
            messagebox.showinfo("Proxy", msg)
        else:
            messagebox.showwarning("Proxy", msg)

    def _restore_hosts():
        if not messagebox.askyesno(
            "Restaurar arquivo hosts",
            "Será criado um backup (hosts.sysforge.bak) antes de restaurar o arquivo hosts padrão.\nDeseja continuar?",
        ):
            return
        ok, msg = restore_default_hosts()
        lbl_status.configure(text=msg)
        LOG.add(f"[SEGURANÇA] {msg}")
        if ok:
            messagebox.showinfo("Hosts", msg)
        else:
            messagebox.showwarning("Hosts", msg)

    for txt, cmd, fg in [
        ("[ LIMPEZA DE SEGURANÇA ]", _run_sec_cleanup, ACCENT),
        ("[ RESETAR PROXY ]", _reset_proxy, "#000000"),
        ("[ VER HOSTS ]", open_hosts_in_notepad, "#000000"),
        ("[ RESTAURAR HOSTS ]", _restore_hosts, "#000000"),
        ("[ SEGURANÇA WINDOWS ]", open_windows_security, "#000000"),
    ]:
        b = ctk.CTkButton(
            sec_actions,
            text=txt,
            font=("Helvetica", 11, "bold"),
            fg_color=fg,
            hover_color=ACCENT_HVR if fg == ACCENT else "#333333",
            corner_radius=0,
            height=28,
            command=cmd,
        )
        b.pack(side="left", padx=(0, 6))
        if cmd == _run_sec_cleanup:
            busy_buttons.append(b)

    sec_scroll = ctk.CTkScrollableFrame(
        t_sec, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0
    )
    sec_scroll.pack(fill="both", expand=True)

    def render_security(sec):
        for w in sec_scroll.winfo_children():
            w.destroy()

        score = sec["score"]
        verdict = sec["verdict"]
        color = "#15803D" if score >= 85 else ("#B45309" if score >= 60 else ACCENT)
        lbl_score.configure(text=f"SCORE DE SEGURANÇA: {score} / 100")
        lbl_verdict.configure(text=f"[{verdict}]", text_color=color)
        score_bar.configure(progress_color=color)
        score_bar.set(score / 100.0)

        for level, area, detail in sec.get("findings", []):
            badge_col = "#15803D" if level == "OK" else ("#B45309" if level == "ALERTA" else ACCENT)
            card = ctk.CTkFrame(sec_scroll, fg_color=MUTED, border_width=1, border_color=BORDER, corner_radius=0)
            card.pack(fill="x", padx=6, pady=3)
            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=10, pady=(5, 2))
            ctk.CTkLabel(
                top, text=f"[{level}]", font=("Consolas", 11, "bold"), text_color=badge_col, width=78, anchor="w"
            ).pack(side="left")
            ctk.CTkLabel(
                top, text=area.upper(), font=("Helvetica", 12, "bold"), text_color="#000000", anchor="w"
            ).pack(side="left")
            ctk.CTkLabel(
                card, text=detail, font=("Consolas", 11), text_color="#000000", anchor="w", justify="left", wraplength=880
            ).pack(anchor="w", padx=14, pady=(0, 6))

        # Histórico de ameaças / PUAs
        threats = sec.get("threats", [])
        if threats:
            box = ctk.CTkFrame(sec_scroll, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0)
            box.pack(fill="x", padx=6, pady=(8, 3))
            ctk.CTkLabel(
                box, text="HISTÓRICO DE AMEAÇAS (WINDOWS DEFENDER)", font=("Helvetica", 12, "bold"), text_color="#000000"
            ).pack(anchor="w", padx=10, pady=(6, 2))
            for t in threats:
                status = "ATIVA!" if t.get("IsActive") else "Inativa/Bloqueada"
                exec_s = "Sim" if t.get("DidThreatExecute") else "Não"
                col = ACCENT if t.get("IsActive") else "#333333"
                ctk.CTkLabel(
                    box,
                    text=f"• {t.get('ThreatName')}  |  Status: {status}  |  Executou: {exec_s}",
                    font=("Consolas", 11),
                    text_color=col,
                    anchor="w",
                ).pack(anchor="w", padx=12, pady=1)
            for d in sec.get("detections", [])[:6]:
                ctk.CTkLabel(
                    box,
                    text=f"   [{d.get('Time')}] OK={d.get('ActionSuccess')} -> {str(d.get('Resources', ''))[:110]}",
                    font=("Consolas", 10),
                    text_color="#555555",
                    anchor="w",
                ).pack(anchor="w", padx=12, pady=(0, 2))
            ctk.CTkFrame(box, height=4, fg_color="transparent").pack()

        # Entradas do arquivo hosts
        hosts_entries = sec.get("hosts", {}).get("entries", [])
        if hosts_entries:
            box = ctk.CTkFrame(sec_scroll, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0)
            box.pack(fill="x", padx=6, pady=3)
            ctk.CTkLabel(
                box, text="ENTRADAS ATIVAS NO ARQUIVO HOSTS", font=("Helvetica", 12, "bold"), text_color="#B45309"
            ).pack(anchor="w", padx=10, pady=(6, 2))
            for entry in hosts_entries[:15]:
                ctk.CTkLabel(box, text=f"• {entry}", font=("Consolas", 10), text_color="#000000", anchor="w").pack(
                    anchor="w", padx=12, pady=1
                )
            ctk.CTkFrame(box, height=4, fg_color="transparent").pack()

        # Portas TCP em escuta
        ports = sec.get("listening_ports", [])
        if ports:
            box = ctk.CTkFrame(sec_scroll, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0)
            box.pack(fill="x", padx=6, pady=3)
            ctk.CTkLabel(
                box, text="PORTAS TCP EM ESCUTA (EXPOSTAS NA REDE)", font=("Helvetica", 12, "bold"), text_color="#000000"
            ).pack(anchor="w", padx=10, pady=(6, 2))
            for p in ports[:15]:
                col = ACCENT if p["risk"] == "CRÍTICO" else ("#B45309" if p["risk"] == "ALERTA" else "#333333")
                lbl = f" — {p['label']}" if p["label"] else ""
                ctk.CTkLabel(
                    box,
                    text=f"[{p['risk']:<7}] {p['ip']}:{p['port']:<5}  {p['process']}{lbl}",
                    font=("Consolas", 10),
                    text_color=col,
                    anchor="w",
                ).pack(anchor="w", padx=12, pady=1)
            ctk.CTkFrame(box, height=4, fg_color="transparent").pack()

        # Itens de inicialização flagrados ou resumo
        startup = sec.get("startup", [])
        if startup:
            box = ctk.CTkFrame(sec_scroll, fg_color=BG, border_width=1, border_color=BORDER, corner_radius=0)
            box.pack(fill="x", padx=6, pady=(3, 8))
            ctk.CTkLabel(
                box, text=f"INICIALIZAÇÃO DO WINDOWS (RUN/RUNONCE — {len(startup)} ITENS)", font=("Helvetica", 12, "bold"), text_color="#000000"
            ).pack(anchor="w", padx=10, pady=(6, 2))
            for s in startup[:20]:
                col = "#B45309" if s["flagged"] else "#333333"
                tag = "[REVISAR]" if s["flagged"] else "[OK]"
                ctk.CTkLabel(
                    box,
                    text=f"{tag:<9} {s['name'][:26]:<26} ({s['source']}) -> {s['command'][:70]}",
                    font=("Consolas", 10),
                    text_color=col,
                    anchor="w",
                ).pack(anchor="w", padx=12, pady=1)
            ctk.CTkFrame(box, height=4, fg_color="transparent").pack()

    # ── Render Modem Data Helper ────────────────────────────
    def render_network(net):
        gw = net.get("gateway_ip") or "N/D"
        kpi_labels["gateway"][0].configure(text=gw)
        kpi_labels["gateway"][1].configure(text=net.get("gateway_vendor", "Desconhecido")[:28])

        lip = net.get("local_ip") or "N/D"
        kpi_labels["local_ip"][0].configure(text=lip)
        kpi_labels["local_ip"][1].configure(text=f"{net.get('connection_type')} · {net.get('link_speed')}")

        dns_txt = ", ".join(net.get("dns_servers", [])[:2]) or "N/D"
        kpi_labels["dns"][0].configure(text=dns_txt)
        dns_col = "#15803D" if net.get("dns_level") == "OK" else "#B45309"
        kpi_labels["dns"][1].configure(text=net.get("dns_label", "N/D"), text_color=dns_col)

        if net.get("internet_ok"):
            ms = net.get("ping_8888_ms")
            if ms is None:
                ms = net.get("ping_1111_ms")
            kpi_labels["internet"][0].configure(text=f"ONLINE ({ms} ms)" if ms is not None else "ONLINE")
            kpi_labels["internet"][1].configure(
                text=f"DNS: {'OK' if net.get('dns_resolve_ok') else 'FALHA'}",
                text_color="#15803D" if net.get("dns_resolve_ok") else ACCENT,
            )
        else:
            kpi_labels["internet"][0].configure(text="OFFLINE")
            kpi_labels["internet"][1].configure(text="Sem resposta de ping", text_color=ACCENT)

        http_info = net.get("router_http", {})
        http_status = (
            f"Respondendo (HTTP {http_info.get('status')} — {http_info.get('title') or 'sem título'})"
            if http_info.get("responding")
            else "Sem resposta HTTP/HTTPS direta"
        )
        urls_txt = "  |  ".join(net.get("admin_urls", [])) or "N/D"
        wifi = net.get("wifi", {})
        cgnat_note = net.get("cgnat_note") or ""
        pub_txt = f"{net.get('public_ip')}  [{cgnat_note}]" if cgnat_note else f"{net.get('public_ip')}"
        detail = (
            f"Identificação  : {net.get('router_name')}\n"
            f"MAC do Modem   : {net.get('gateway_mac') or 'N/D'}  ({net.get('gateway_vendor')})\n"
            f"Adaptador Ativo: {net.get('adapter_name')} — {net.get('adapter_desc')}\n"
            f"IP Público     : {pub_txt}\n"
            f"Painel Admin   : {http_status}\n"
            f"Atalhos        : {urls_txt}\n"
            f"Wi-Fi deste PC : {wifi.get('note', 'N/D')}  [wlansvc: {wifi.get('service_status', 'N/D')}]"
        )
        lbl_modem_detail.configure(text=detail)
        if any(u.endswith("/padrao") for u in net.get("admin_urls", [])):
            btn_open_padrao.pack(side="left", padx=(0, 6), after=btn_open_modem)
        else:
            btn_open_padrao.pack_forget()

    # ── Top Ribbon Actions ──────────────────────────────────
    def _run_full_diag():
        def _worker():
            net = detect_network_and_router()
            sec = audit_windows_security()
            return net, sec

        def _done(res):
            net, sec = res
            state["net"] = net
            state["sec"] = sec
            render_network(net)
            render_security(sec)
            msg = (
                f"DIAGNÓSTICO CONCLUÍDO — MODEM: {net.get('gateway_ip') or 'N/D'} "
                f"| SCORE SEGURANÇA: {sec['score']}/100 ({sec['verdict']})"
            )
            lbl_status.configure(text=msg)
            LOG.add(f"[REDE & SEGURANÇA] {msg}")

        run_bg("DIAGNOSTICANDO MODEM, REDE E SEGURANÇA...", _worker, _done)

    def _run_lan_scan():
        def _worker():
            if not state["net"] or not state["net"].get("local_ip"):
                state["net"] = detect_network_and_router()
            net = state["net"]
            devices = scan_lan_devices(net.get("local_ip"), net.get("prefix_len", 24), net.get("gateway_ip", ""))
            bt = get_bluetooth_devices()
            return net, devices, bt

        def _done(res):
            net, devices, bt = res
            state["lan"] = devices
            state["bt"] = bt
            render_network(net)
            render_lan(devices, bt)
            switch_tab("lan")
            msg = f"SCAN CONCLUÍDO — {len(devices)} DISPOSITIVO(S) LAN E {len(bt)} BLUETOOTH."
            lbl_status.configure(text=msg)
            LOG.add(f"[LAN] {msg}")

        run_bg("VARRENDO REDE LOCAL (SUB-REDE /24) E BLUETOOTH...", _worker, _done)

    def _run_defender_scan():
        def _done(res):
            ok, msg = res
            lbl_status.configure(text=msg)
            LOG.add(f"[DEFENDER] {msg}")
            if ok:
                messagebox.showinfo("Windows Defender", msg)
            else:
                messagebox.showwarning("Windows Defender", msg)

        run_bg("ATUALIZANDO DEFENDER E EXECUTANDO SCAN RÁPIDO...", update_defender_and_quick_scan, _done)

    def _export_report():
        if not state["net"] and not state["sec"] and not state["lan"]:
            messagebox.showinfo("Relatório", "Execute um diagnóstico ou scan antes de exportar.")
            return
        path = filedialog.asksaveasfilename(
            title="Salvar Relatório de Rede & Segurança",
            defaultextension=".txt",
            filetypes=[("Texto", "*.txt"), ("JSON", "*.json"), ("Todos os arquivos", "*.*")],
            initialfile="sysforge_relatorio_seguranca.txt",
        )
        if not path:
            return
        try:
            if path.lower().endswith(".json"):
                content_out = build_json_report(
                    state["net"], state["sec"], state["lan"], state["router_ports"], state["bt"]
                )
            else:
                content_out = build_text_report(
                    state["net"], state["sec"], state["lan"], state["router_ports"], state["bt"]
                )
            with open(path, "w", encoding="utf-8") as f:
                f.write(content_out)
            lbl_status.configure(text=f"RELATÓRIO SALVO EM: {path}")
            LOG.add(f"[SEGURANÇA] Relatório exportado: {path}")
        except Exception as exc:
            messagebox.showerror("Erro ao Exportar", str(exc))

    for txt, cmd, fg in [
        ("[ DIAGNOSTICAR TUDO ]", _run_full_diag, ACCENT),
        ("[ SCAN REDE (LAN) ]", _run_lan_scan, "#000000"),
        ("[ SCAN DEFENDER ]", _run_defender_scan, "#000000"),
        ("[ EXPORTAR RELATÓRIO ]", _export_report, "#000000"),
    ]:
        b = ctk.CTkButton(
            ribbon,
            text=txt,
            font=("Helvetica", 12, "bold"),
            fg_color=fg,
            hover_color=ACCENT_HVR if fg == ACCENT else "#333333",
            corner_radius=0,
            height=34,
            command=cmd,
        )
        b.pack(side="left", padx=(0, 6))
        if cmd != _export_report:
            busy_buttons.append(b)

    switch_tab("modem")
