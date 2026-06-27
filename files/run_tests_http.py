#!/usr/bin/env python3
"""
Script de Automação dos Testes HTTP - Cenários A, B e C
Redes de Computadores II - UFPI 2026-1

Executa N rodadas de requisições HTTP (GET /) em cada cenário de rede,
coletando tempo de resposta para análise estatística posterior.
"""

import subprocess
import time
import os
import json
import argparse
import logging

LOG_DIR = "/app/logs"
DNS_HOST = os.getenv("DNS_HOST", "localhost")
DNS_PORT = int(os.getenv("DNS_PORT", "53"))
SERVER_HOST = os.getenv("SERVER_HOST", "server")
HTTP_TCP_PORT = int(os.getenv("HTTP_TCP_PORT", "8000"))
HTTP_RUDP_PORT = int(os.getenv("HTTP_RUDP_PORT", "8001"))
N_RUNS = int(os.getenv("N_RUNS", "10"))

DOMAIN = "servidor-web.local"
PATH = "/"

# Cenários de rede
SCENARIOS = {
    "A": {"loss": "0%",  "delay": "10ms",  "label": "0% perda / 10ms"},
    "B": {"loss": "5%",  "delay": "50ms",  "label": "5% perda / 50ms"},
    "C": {"loss": "10%", "delay": "100ms", "label": "10% perda / 100ms"},
}

os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [TEST] %(message)s",
)
log = logging.getLogger("tests")


def apply_tc(iface, loss, delay):
    """Aplica regras tc qdisc na interface"""
    # Remove regra anterior
    subprocess.run(["tc", "qdisc", "del", "dev", iface, "root"], capture_output=True)
    
    # Aplica nova regra
    cmd = ["tc", "qdisc", "add", "dev", iface, "root", "netem", "delay", delay, "loss", loss]
    r = subprocess.run(cmd, capture_output=True, text=True)
    
    if r.returncode != 0:
        log.error(f"[tc] Erro: {r.stderr.strip()}")
    else:
        log.info(f"[tc] Interface {iface}: delay={delay} loss={loss}")


def remove_tc(iface):
    """Remove regras tc"""
    subprocess.run(["tc", "qdisc", "del", "dev", iface, "root"], capture_output=True)


def run_http_client(mode, domain, path, dns_host, dns_port, http_port):
    """
    Executa cliente HTTP e retorna tempo total em segundos
    
    Retorna: (dns_time, http_time, total_time) ou (None, None, None) se falhar
    """
    try:
        result = subprocess.run(
            [
                "python3", "http_client.py",
                "--mode", mode,
                "--domain", domain,
                "--path", path,
                "--dns-host", dns_host,
                "--dns-port", str(dns_port),
                "--http-port", str(http_port),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            cwd="/app"
        )
        
        if result.returncode != 0:
            log.warning(f"[{mode.upper()}] Erro de execução")
            return None, None, None
        
        # Parse output para extrair tempos
        # Esperado no stdout:
        # DNS Time: XXms
        # HTTP Time: XXms
        # Total Time: XXms
        
        dns_time = None
        http_time = None
        total_time = None
        
        for line in result.stdout.splitlines():
            if "DNS Time:" in line:
                try:
                    dns_time = float(line.split(":")[1].replace("ms", "").strip()) / 1000
                except:
                    pass
            elif "HTTP Time:" in line:
                try:
                    http_time = float(line.split(":")[1].replace("ms", "").strip()) / 1000
                except:
                    pass
            elif "Total Time:" in line:
                try:
                    total_time = float(line.split(":")[1].replace("ms", "").strip()) / 1000
                except:
                    pass
        
        if total_time is not None:
            log.info(f"[{mode.upper()}] {total_time*1000:.2f}ms total")
            return dns_time, http_time, total_time
        else:
            return None, None, None
    
    except subprocess.TimeoutExpired:
        log.warning(f"[{mode.upper()}] Timeout após 30s")
        return None, None, None
    except Exception as e:
        log.error(f"[{mode.upper()}] Erro: {e}")
        return None, None, None


def main():
    parser = argparse.ArgumentParser(description="Testes de HTTP com DNS")
    parser.add_argument("--iface", default="eth0", help="Interface de rede para tc")
    parser.add_argument("--runs", type=int, default=N_RUNS, help=f"Número de rodadas (padrão: {N_RUNS})")
    parser.add_argument("--skip-tc", action="store_true", help="Não aplica tc")
    args = parser.parse_args()
    
    log.info(f"DNS_HOST={DNS_HOST}, SERVER_HOST={SERVER_HOST}")
    log.info(f"N_RUNS={args.runs}, SKIP_TC={args.skip_tc}")
    
    all_results = {}
    
    for sc_id, sc in SCENARIOS.items():
        log.info(f"\n{'='*60}")
        log.info(f"CENÁRIO {sc_id}: {sc['label']}")
        log.info(f"{'='*60}")
        
        if not args.skip_tc:
            apply_tc(args.iface, sc["loss"], sc["delay"])
            time.sleep(1)
        
        results_tcp = []
        results_rudp = []
        
        for run in range(1, args.runs + 1):
            log.info(f"\n--- Rodada {run}/{args.runs} ---")
            
            # TCP
            log.info("[TCP] Iniciando...")
            dns_t, http_t, total_t = run_http_client("tcp", DOMAIN, PATH, DNS_HOST, DNS_PORT, HTTP_TCP_PORT)
            if total_t is not None:
                results_tcp.append(total_t)
            else:
                log.warning("[TCP] FALHOU")
            time.sleep(1)
            
            # R-UDP
            log.info("[R-UDP] Iniciando...")
            dns_t, http_t, total_t = run_http_client("rudp", DOMAIN, PATH, DNS_HOST, DNS_PORT, HTTP_RUDP_PORT)
            if total_t is not None:
                results_rudp.append(total_t)
            else:
                log.warning("[R-UDP] FALHOU")
            time.sleep(1)
        
        all_results[f"scenario_{sc_id}"] = {
            "label": sc["label"],
            "tcp": results_tcp,
            "rudp": results_rudp,
        }
        
        # Resumo parcial
        if results_tcp:
            import statistics
            log.info(f"TCP  → min={min(results_tcp)*1000:.2f}ms | " +
                    f"avg={statistics.mean(results_tcp)*1000:.2f}ms | " +
                    f"max={max(results_tcp)*1000:.2f}ms | " +
                    f"std={statistics.stdev(results_tcp)*1000 if len(results_tcp)>1 else 0:.2f}ms")
        
        if results_rudp:
            import statistics
            log.info(f"RUDP → min={min(results_rudp)*1000:.2f}ms | " +
                    f"avg={statistics.mean(results_rudp)*1000:.2f}ms | " +
                    f"max={max(results_rudp)*1000:.2f}ms | " +
                    f"std={statistics.stdev(results_rudp)*1000 if len(results_rudp)>1 else 0:.2f}ms")
    
    if not args.skip_tc:
        remove_tc(args.iface)
    
    # Salva consolidado
    out = os.path.join(LOG_DIR, "all_http_results.json")
    with open(out, "w") as f:
        json.dump(all_results, f, indent=2)
    log.info(f"\nResultados salvos em {out}")


if __name__ == "__main__":
    main()
