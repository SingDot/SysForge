# [SD-02] SYSFORGE
> STATE: DEV (READY FOR LOCAL BUILD & DEPLOY)
> VERSION: 1.2.0 · HOST AUTO-UPDATER IMPLEMENTED

## Último Ponto de Execução (The Dot)
- [x] **Feature 1.2.0:** auto-update in-app no modo **Host** (`gear/updater.py` com download em background, barra de progresso, validação PE/SHA-256 e instalação silenciosa via Inno Setup), `setup_script.iss` com `AppId` fixo + `[InstallDelete]` + relançamento automático, `builder.py` exibindo SHA-256 e `force_restore_point` unificado.
- [x] **Feature 1.1.8 publicada no GitHub** (commit `830889e`): novo módulo `REDE & SEGURANÇA` (`gear/network_security.py` + `gui/security_view.py`), deduplicação de rede, correções de segurança/bugs (Firefox, `blackbox`, `updater` com PE/SHA-256, `DISM -> SFC`, GPU honesta, `_diag_btn_container`, `ui_queue`), CGNAT, exportação `.txt`/`.json` e docs sincronizados.
- [x] Migração para a conta de marca **SingDot** com histórico git limpo (anonimato total — sem nome real em código, docs ou histórico).
- [x] Correção dos IDs do winget (AnyDesk e outros 7) — instalação de software funcional.
- [x] Feedback honesto em todos os subsistemas (instalação, limpeza, ativação, reparos).
- [x] **Feature 1.1.7:** retomada automática da instalação do Office após reboot (RunOnce + `gear/resume_office.py`), corrigindo o bug latente de reinstalar por cima do serviço C2R pendente.
- [x] Pipeline de deploy consolidado: `bump.bat` → `deploy.bat` (build Portable + Host + Inno Setup + push + Release/OTA). Scripts em CRLF, estrutura `goto` robusta.
- [x] **v1.1.7 publicada** no GitHub (Release com Portable + Setup, OTA validado).

## Próximo Ciclo
- [ ] Validar em campo (máquina real, admin): instalação de software, limpeza, ativação e a retomada do Office pós-reboot.
- [x] Segurança: token do GitHub rotacionado para Fine-grained (`Contents: Read and write` somente em `SingDot/SysForge`, `push=True` validado, `deploy.bat` ignorado pelo `.gitignore`).
