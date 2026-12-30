# [SD-02] SYSFORGE
> STATE: DEV (READY FOR LOCAL VALIDATION)
> VERSION: 1.1.8 · MODULE REDE & SEGURANÇA IMPLEMENTED

## Último Ponto de Execução (The Dot)
- [x] **Feature 1.1.8:** novo módulo `REDE & SEGURANÇA` (`gear/network_security.py` + `gui/security_view.py`) integrado ao `gui/app_window.py` nos modos Portable e Host — detecção de modem/gateway (HTTP/HTTPS + UPnP/SSDP + OUI), atalhos diretos ao painel, scanner LAN (/24), auditoria de segurança do Windows (Score 0–100), presets de DNS seguro, limpeza DNS/ARP/Temp, reset de proxy, restauração de `hosts` com backup, scan do Defender e exportação de relatório `.txt`.
- [x] Migração para a conta de marca **SingDot** com histórico git limpo (anonimato total — sem nome real em código, docs ou histórico).
- [x] Correção dos IDs do winget (AnyDesk e outros 7) — instalação de software funcional.
- [x] Feedback honesto em todos os subsistemas (instalação, limpeza, ativação, reparos).
- [x] **Feature 1.1.7:** retomada automática da instalação do Office após reboot (RunOnce + `gear/resume_office.py`), corrigindo o bug latente de reinstalar por cima do serviço C2R pendente.
- [x] Pipeline de deploy consolidado: `bump.bat` → `deploy.bat` (build Portable + Host + Inno Setup + push + Release/OTA). Scripts em CRLF, estrutura `goto` robusta.
- [x] **v1.1.7 publicada** no GitHub (Release com Portable + Setup, OTA validado).

## Próximo Ciclo
- [ ] Validar em campo (máquina real, admin): instalação de software, limpeza, ativação e a retomada do Office pós-reboot.
- [x] Segurança: token do GitHub rotacionado para Fine-grained (`Contents: Read and write` somente em `SingDot/SysForge`, `push=True` validado, `deploy.bat` ignorado pelo `.gitignore`).
