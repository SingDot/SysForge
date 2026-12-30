# ⚡ SysForge
**Motor de Implantação e Manutenção de Sistemas TI**
*(Versão 1.2.0 - Produção)*

O SysForge é uma suíte de engenharia de software nativa para Windows, desenhada para automação de setups, telemetria de hardware e limpeza profunda de SO. Construído sob uma **Arquitetura Dual-Build**, ele opera tanto como uma ferramenta tática de pendrive quanto como um serviço residente na máquina do cliente.

## ⚙️ Arquitetura e Recursos
* **Modo Portable (Bancada):** Executável único (`.exe`). Ideal para técnicos. Não deixa rastros no registro.
* **Modo Host (Cliente):** Instalador comprimido via LZMA2. Requer elevação UAC (Ring 0) para manutenção profunda de discos locais.
* **Motor de Expurgo Profundo:** Varredura granular de lixo de sistema (Cache, Temp, Update Logs) com interceptação de processos (Process Termination) via `psutil`.
* **Matriz de Vigilância:** Dashboard de telemetria em tempo real (CPU, RAM, I/O, Rede).
* **Rede & Segurança:** Detecção automática do modem/roteador ativo (gateway, MAC, OUI, HTTP/HTTPS, UPnP/SSDP e CGNAT), atalhos diretos ao painel admin, scanner LAN (`/24`) + Bluetooth, auditoria de segurança do Windows (Score 0–100), presets de DNS seguro (DHCP, Cloudflare, Google, Quad9), limpeza de segurança (`DNS/ARP + %TEMP%`), reset de proxy, restauração do `hosts` com backup e exportação de relatório (`.txt` / `.json`).
* **Auto-Updater Consciente (Edition-Aware):** Conectado à REST API do GitHub com download em background, barra de progresso, validação de cabeçalho PE (`MZ`) e suporte a hash **SHA-256**. Tanto o modo **Portable** quanto o modo **Host** atualizam diretamente dentro do app (o Host baixa o `SysForge_Setup_v*.exe` para `%TEMP%`, atualiza por cima via Inno Setup `/SILENT` e reabre automaticamente).

## 🚀 Instalação
Para baixar a versão mais recente, acesse a aba [Releases](../../releases/latest) e escolha sua versão:
* `SysForge_Portable.exe` (Para Pendrives)
* `SysForge_Setup_vX.exe` (Para Instalação Local)

Para documentação técnica avançada, consulte o [DOCUMENTATION.md](DOCUMENTATION.md).

---
**SINGULARITY DOT // VETOR SD-02**
*Engenharia e Implantação Autônoma.*
