# 🚀 Guia de Execução Passo a Passo

## ⏱️ Tempo Total Estimado
- Setup: 5 minutos
- Testes rápidos: 5 minutos  
- Testes completos: 15-20 minutos
- **Total: ~30-40 minutos**

---

## 📦 PASSO 1: Preparar o Ambiente

### 1.1 Verificar Docker Instalado

```bash
docker --version
docker-compose --version
```

Esperado:
```
Docker version 20.10+
docker-compose version 1.29+
```

### 1.2 Clonar/Baixar Arquivos

```bash
# Todos os arquivos devem estar em uma pasta (ex: projeto-trabalho-3)
ls -la
```

Deve conter:
```
dns_server.py
dns_client.py
http_server.py
http_client.py
hosts.txt
index.html
run_tests_http.py
generate_graphs_http.py
docker-compose.yml
Dockerfile.dns
Dockerfile.server
Dockerfile.client
README.md
```

---

## 🔨 PASSO 2: Build das Imagens Docker

```bash
docker-compose build
```

Esperado:
```
✓ Building dns-server
✓ Building http-server
✓ Building http-client
```

**Tempo:** ~2-3 minutos (primeira execução)

---

## ✅ PASSO 3: Iniciar Servidores (DNS + HTTP)

### 3.1 Iniciar em Background

```bash
docker-compose up -d dns server
```

### 3.2 Verificar Status

```bash
docker-compose ps
```

Esperado:
```
NAME                COMMAND                 STATUS
dns-server         "python3 dns_server.py" Up 10 seconds
http-server        "python3 http_server.py" Up 5 seconds
```

### 3.3 Verificar Logs

```bash
docker-compose logs dns
docker-compose logs server
```

Esperado:
```
dns-server     | 2026-06-26 10:00:00 [DNS] ✓ Zonas carregadas: 5 domínios
http-server    | 2026-06-26 10:00:05 [HTTP] 🟢 Servidor HTTP/TCP rodando em 0.0.0.0:8000
http-server    | 2026-06-26 10:00:05 [HTTP] 🟢 Servidor HTTP/R-UDP rodando em 0.0.0.0:8001
```

---

## 🧪 PASSO 4: Testes Manuais Rápidos

### 4.1 Iniciar Container Cliente

```bash
docker-compose run --rm client bash
```

Você está dentro do container cliente agora.

### 4.2 Teste 1: DNS

```bash
python3 dns_client.py servidor-web.local dns 53
```

Esperado:
```
2026-06-26 10:05:00 [DNS-Client] ✓ servidor-web.local = 192.168.1.10 (5.23ms)
192.168.1.10
```

### 4.3 Teste 2: HTTP via TCP

```bash
python3 http_client.py --mode tcp --domain servidor-web.local --dns-host dns
```

Esperado:
```
2026-06-26 10:05:10 [HTTP-Client] 🔍 Resolvendo 'servidor-web.local'...
2026-06-26 10:05:10 [HTTP-Client] ✓ servidor-web.local = 192.168.1.10 (4.56ms)
2026-06-26 10:05:10 [HTTP-Client] 🔗 Conectando a 192.168.1.10:8000 (TCP)...
2026-06-26 10:05:10 [HTTP-Client] 📤 GET / HTTP/1.1
2026-06-26 10:05:10 [HTTP-Client] ✓ HTTP/1.1 200 OK | 2847 bytes | 2.15ms (HTTP)

============================================================
Protocolo: TCP
Status: 200
DNS Time: 4.56ms
HTTP Time: 2.15ms
Total Time: 6.71ms
Body Size: 2847 bytes
Success: ✓
============================================================
```

### 4.4 Teste 3: HTTP via R-UDP

```bash
python3 http_client.py --mode rudp --domain servidor-web.local --dns-host dns
```

Esperado:
```
✓ SYN-ACK recebido
✓ FIN recebido
Success: ✓
```

### 4.5 Sair do Container

```bash
exit
```

---

## 📊 PASSO 5: Testes Automatizados (Com Traffic Control)

### 5.1 Executar Testes Completos

```bash
docker-compose run --rm client python3 run_tests_http.py
```

**O que acontece:**
- Aplica `tc netem` com delay + loss
- Executa 10 rodadas TCP em cada cenário
- Executa 10 rodadas R-UDP em cada cenário
- Salva resultados em `/app/logs/all_http_results.json`

**Tempo:** ~15-20 minutos

**Saída esperada:**
```
2026-06-26 10:20:00 [TEST] ============================================================
2026-06-26 10:20:00 [TEST] CENÁRIO A: 0% perda / 10ms
2026-06-26 10:20:00 [TEST] ============================================================
2026-06-26 10:20:00 [TEST] [tc] Interface eth0: delay=10ms loss=0%

--- Rodada 1/10 ---
[TCP] 8.23ms total
[R-UDP] 12.45ms total

--- Rodada 2/10 ---
...

TCP  → min=8.12ms | avg=8.67ms | max=9.23ms | std=0.45ms
RUDP → min=12.01ms | avg=13.12ms | max=14.56ms | std=0.89ms

============================================================
CENÁRIO B: 5% perda / 50ms
============================================================
...
```

### 5.2 Verificar Arquivo de Resultados

```bash
docker cp http-client:/app/logs/all_http_results.json ./
cat all_http_results.json
```

Esperado:
```json
{
  "scenario_A": {
    "label": "0% perda / 10ms",
    "tcp": [0.00823, 0.00845, 0.00812, ...],
    "rudp": [0.01245, 0.01312, 0.01401, ...]
  },
  ...
}
```

---

## 📈 PASSO 6: Gerar Gráficos

### 6.1 Gerar Análise e Gráficos

```bash
docker-compose run --rm client python3 generate_graphs_http.py
```

Esperado:
```
✓ Resultados carregados com sucesso!
Iniciando geração de gráficos...

→ Gerando Gráfico 1: Barras Comparativas...
→ Gerando Gráfico 2: Boxplot...
→ Gerando Gráfico 3: Linha por Rodada...
→ Gerando Gráfico 4: Tabela Estatística...
→ Gerando Gráfico 5: Curva de Degradação...

✓ SUCESSO! Todos os 5 gráficos foram salvos!
  - 01_bar_comparison_http.png
  - 02_boxplot_http.png
  - 03_runs_line_http.png
  - 04_stats_table_http.png
  - 05_degradation_http.png
  - stats_http.csv
```

### 6.2 Copiar Gráficos para Host

```bash
mkdir -p graficos
docker cp http-client:/app/. graficos/
ls graficos/*.png
```

---

## 🔍 PASSO 7: Capturar Pacotes (Wireshark)

### 7.1 Iniciar Captura DNS

```bash
docker-compose exec client tcpdump -i eth0 -w /app/captures/dns.pcap udp port 53 &
```

### 7.2 Executar Query DNS

```bash
docker-compose exec client python3 dns_client.py servidor-web.local dns 53
```

### 7.3 Parar Captura

```bash
pkill tcpdump
```

### 7.4 Copiar Capture para Host

```bash
docker cp http-client:/app/captures/dns.pcap ./
```

### 7.5 Analisar no Wireshark (Host)

```bash
wireshark dns.pcap
```

Você deve ver:
- Query DNS para `servidor-web.local`
- Response com IP `192.168.1.10`

---

## 📝 PASSO 8: Preparar Relatório SBC

### 8.1 Coletar Dados

Copiar para seu relatório:

```bash
# Gráficos
cp graficos/*.png relatorio/

# Dados brutos
cp all_http_results.json relatorio/
cp graficos/stats_http.csv relatorio/

# Logs
docker cp http-server:/app/logs/http_server.log relatorio/
docker cp dns-server:/app/logs/dns_server.log relatorio/
```

### 8.2 Estrutura do Relatório

Deve incluir:

1. **Objetivo** - Implementação de HTTP/1.1 sobre R-UDP + DNS
2. **Metodologia**
   - Descrição do R-UDP (Stop-and-Wait)
   - Protocolo HTTP/1.1
   - Testes com `tc qdisc` (3 cenários)
3. **Resultados**
   - 5 gráficos gerados
   - Tabelas com estatísticas
   - Logs de execução
4. **Análise**
   - Responder 3 perguntas obrigatórias
   - Comparar TCP vs R-UDP
   - Impacto de perda/delay
5. **Conclusão**

---

## 🎥 PASSO 9: Gravar Vídeo Demonstrativo

### 9.1 Roteiro (máx 15 min)

1. **1-2 min:** Explicar arquitetura (DNS → HTTP)
2. **2-3 min:** Demonstrar teste manual (TCP + R-UDP)
3. **3-4 min:** Mostrar logs e dados coletados
4. **3-4 min:** Apresentar gráficos e análise
5. **2-3 min:** Conclusões

### 9.2 Gravar com OBS Studio

```bash
# Ubuntu/Linux
sudo apt install obs-studio

# Gravar tela do terminal enquanto executa:
python3 http_client.py --mode tcp --domain servidor-web.local
python3 http_client.py --mode rudp --domain servidor-web.local
```

### 9.3 Upload para YouTube

1. `youtube.com` → criar conta ou usar existente
2. Upload → selecionar arquivo de vídeo
3. Título: "Servidor HTTP/1.1 com R-UDP e DNS - Redes II UFPI"
4. Descrição: incluir links para código, gráficos, etc.
5. Visibilidade: **Unlisted** (enviável via link)

---

## 🧹 PASSO 10: Limpeza (Opcional)

### 10.1 Parar Todos os Containers

```bash
docker-compose down
```

### 10.2 Remover Volumes (dados)

```bash
docker-compose down -v
```

### 10.3 Limpar Imagens Não Usadas

```bash
docker system prune -a
```

---

## ✔️ Checklist de Entrega

- [ ] DNS Server resolve domínios (teste manual OK)
- [ ] HTTP Server responde GET (teste manual OK)
- [ ] Cliente HTTP integrado com DNS
- [ ] Testes completos com 10+ rodadas por cenário
- [ ] Gráficos gerados (5 PNG + 1 CSV)
- [ ] Logs capturados em JSONL e JSON
- [ ] Pacotes capturados em .pcap (Wireshark)
- [ ] Headers HTTP incluem X-Custom-Auth
- [ ] R-UDP Stop-and-Wait com retransmissão
- [ ] `tc qdisc` aplica loss/delay corretos
- [ ] Relatório SBC com análise
- [ ] Vídeo demonstrativo (YouTube)

---

## 🆘 Troubleshooting Rápido

| Problema | Solução |
|----------|---------|
| DNS não responde | `docker-compose restart dns` |
| HTTP servidor não abre | Verificar porta 8000/8001 com `netstat -tuln` |
| Testes timeout | Aumentar timeout em `run_tests_http.py` |
| tc não funciona | Usar `--skip-tc` em testes |
| Gráficos não gerados | Verificar JSON em `/app/logs/all_http_results.json` |
| Container não inicia | Ver logs: `docker-compose logs <nome>` |

---

## 📞 Dúvidas?

Verifique `README.md` para:
- Estrutura de arquivos
- Configuração de cenários
- Estrutura de pacotes R-UDP
- Personalização (matrícula, domínios, etc.)

**Data de Entrega:** 26/06/2026 ⏰

