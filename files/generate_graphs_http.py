#!/usr/bin/env python3
"""
Análise Estatística e Geração de Gráficos HTTP
Redes de Computadores II - UFPI 2026-1
Compara tempo de resposta HTTP entre TCP e R-UDP em 3 cenários
"""

import json
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import sys

OUTPUT_DIR = "."

# Configurações Visuais
COLORS = {"tcp": "#2196F3", "rudp": "#FF5722"}
SCENARIOS = ["scenario_A", "scenario_B", "scenario_C"]

# CORREÇÃO: Chaves alinhadas perfeitamente com a lista SCENARIOS
SC_LABELS = {
    "scenario_A": "Cenário A\n0% perda / 10ms",
    "scenario_B": "Cenário B\n5% perda / 50ms",
    "scenario_C": "Cenário C\n10% perda / 100ms",
}


def load_results():
    """Carrega resultados do JSON"""
    paths = [
        "all_http_results.json", 
        "logs/all_http_results.json",
        "/app/logs/all_http_results.json"
    ]
    
    for path in paths:
        if os.path.exists(path):
            with open(path, "r") as f:
                return json.load(f)
    
    raise FileNotFoundError("Arquivo all_http_results.json não encontrado. Verifique se ele está na raiz do projeto.")


def compute_stats(values):
    """Calcula estatísticas básicas tratando arrays vazios devido a falhas/timeouts"""
    # Filtra apenas valores numéricos válidos (ignora strings de erro se houver)
    valid_values = [float(v) for v in values if isinstance(v, (int, float))]
    
    # CORREÇÃO: Se não houver dados (caso do R-UDP no cenário C), retorna valores zerados padrão
    if not valid_values:
        return {"min": 0.0, "max": 0.0, "mean": 0.0, "std": 0.0, "n": 0}
        
    arr = np.array(valid_values)
    
    # Se os valores no JSON já estiverem em milissegundos, remova o '* 1000'
    return {
        "min": float(arr.min()) * 1000,  
        "max": float(arr.max()) * 1000,
        "mean": float(arr.mean()) * 1000,
        "std": float(arr.std(ddof=1)) * 1000 if len(arr) > 1 else 0.0,
        "n": len(arr),
    }


# ── 1. Gráfico de Barras Comparativas ──────────────────────────────────────────

def plot_bar_comparison(results):
    print("→ Gerando Gráfico 1: Barras Comparativas...")
    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(len(SCENARIOS))
    width = 0.35

    tcp_means = [compute_stats(results[k]["tcp"])["mean"] for k in SCENARIOS]
    tcp_stds = [compute_stats(results[k]["tcp"])["std"] for k in SCENARIOS]
    rudp_means = [compute_stats(results[k]["rudp"])["mean"] for k in SCENARIOS]
    rudp_stds = [compute_stats(results[k]["rudp"])["std"] for k in SCENARIOS]

    bars_tcp = ax.bar(x - width/2, tcp_means, width, yerr=tcp_stds, label="TCP",
                      color=COLORS["tcp"], alpha=0.85, capsize=6)
    bars_rudp = ax.bar(x + width/2, rudp_means, width, yerr=rudp_stds, label="R-UDP",
                       color=COLORS["rudp"], alpha=0.85, capsize=6)

    for bar in list(bars_tcp) + list(bars_rudp):
        h = bar.get_height()
        # Se a barra for 0 (falha total crônica), exibe um aviso textual sobre a barra
        label_text = f"{h:.1f}ms" if h > 0 else "FALHOU"
        ax.text(bar.get_x() + bar.get_width() / 2, h + (h*0.05 if h > 0 else 5), label_text,
                ha="center", va="bottom", fontsize=9, fontweight="bold")

    ax.set_ylabel("Tempo de Resposta (ms)", fontsize=11)
    ax.set_title("Tempo Total (DNS + HTTP): TCP vs R-UDP\n(barras de erro = desvio padrão)",
                 fontsize=12, fontweight="bold", pad=15)
    ax.set_xticks(x)
    ax.set_xticklabels([SC_LABELS[s] for s in SCENARIOS], fontsize=9)
    ax.legend()
    ax.grid(True, axis='y', ls="--", alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "01_bar_comparison_http.png"), dpi=200)
    plt.close()


# ── 2. Boxplot ────────────────────────────────────────────────────────────────

def plot_boxplot(results):
    print("→ Gerando Gráfico 2: Boxplot...")
    fig, axes = plt.subplots(1, 3, figsize=(14, 6))
    fig.suptitle("Distribuição de Tempo de Resposta por Cenário: TCP vs R-UDP", 
                 fontsize=13, fontweight="bold")
    
    for i, sc in enumerate(SCENARIOS):
        ax = axes[i]
        tcp_data = [t * 1000 for t in results[sc]["tcp"] if isinstance(t, (int, float))]
        rudp_data = [t * 1000 for t in results[sc]["rudp"] if isinstance(t, (int, float))]
        
        # Se um dos datasets estiver vazio, cria uma lista com [0] para evitar quebra no boxplot
        plot_data_tcp = tcp_data if tcp_data else [0.0]
        plot_data_rudp = rudp_data if rudp_data else [0.0]
        
        bp = ax.boxplot([plot_data_tcp, plot_data_rudp], labels=["TCP", "R-UDP"],
                        patch_artist=True, medianprops={"color": "black", "linewidth": 2})
        bp["boxes"][0].set_facecolor(COLORS["tcp"])
        bp["boxes"][1].set_facecolor(COLORS["rudp"])
        
        ax.set_title(SC_LABELS[sc], fontsize=10, fontweight="bold")
        ax.set_ylabel("Tempo (ms)" if i == 0 else "")
        ax.grid(True, axis='y', ls="--", alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
    
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "02_boxplot_http.png"), dpi=200)
    plt.close()


# ── 3. Linha de Tempo por Rodada ──────────────────────────────────────────────

def plot_runs_line(results):
    print("→ Gerando Gráfico 3: Linha por Rodada...")
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle("Tempo de Resposta por Rodada: TCP vs R-UDP", fontsize=13, fontweight="bold")
    
    for i, sc in enumerate(SCENARIOS):
        ax = axes[i]
        tcp_data = [t * 1000 for t in results[sc]["tcp"] if isinstance(t, (int, float))]
        rudp_data = [t * 1000 for t in results[sc]["rudp"] if isinstance(t, (int, float))]
        
        if tcp_data:
            ax.plot(range(1, len(tcp_data) + 1), tcp_data, color=COLORS["tcp"],
                    marker="o", linewidth=1.5, label="TCP")
        if rudp_data:
            ax.plot(range(1, len(rudp_data) + 1), rudp_data, color=COLORS["rudp"],
                    marker="s", linewidth=1.5, label="R-UDP")
        
        ax.set_title(SC_LABELS[sc], fontsize=10, fontweight="bold")
        ax.set_xlabel("Rodada")
        ax.set_ylabel("Tempo (ms)" if i == 0 else "")
        ax.legend(fontsize=9)
        ax.grid(True, ls="--", alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
    
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "03_runs_line_http.png"), dpi=200)
    plt.close()


# ── 4. Tabela Estatística ─────────────────────────────────────────────────────

def plot_stats_table(results):
    print("→ Gerando Gráfico 4: Tabela Estatística...")
    rows = []
    
    for sc in SCENARIOS:
        for proto in ["tcp", "rudp"]:
            s = compute_stats(results[sc][proto])
            rows.append({
                "Cenário": SC_LABELS[sc].replace("\n", " "),
                "Protocolo": "TCP" if proto == "tcp" else "R-UDP",
                "N": s["n"],
                "Mín (ms)": f"{s['min']:.2f}" if s["n"] > 0 else "N/A",
                "Méd (ms)": f"{s['mean']:.2f}" if s["n"] > 0 else "FALHA",
                "Máx (ms)": f"{s['max']:.2f}" if s["n"] > 0 else "N/A",
                "DP (ms)": f"{s['std']:.2f}" if s["n"] > 0 else "N/A",
            })
    
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUTPUT_DIR, "stats_http.csv"), index=False)
    
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.axis("off")
    tbl = ax.table(cellText=df.values, colLabels=df.columns, cellLoc="center", loc="center")
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(9)
    tbl.scale(1, 1.4)
    
    for j in range(len(df.columns)):
        tbl[0, j].set_facecolor("#37474F")
        tbl[0, j].set_text_props(color="white", fontweight="bold")
    
    for i in range(1, len(df) + 1):
        color = "#E3F2FD" if df.iloc[i-1]["Protocolo"] == "TCP" else "#FBE9E7"
        for j in range(len(df.columns)):
            tbl[i, j].set_facecolor(color)
    
    ax.set_title("Estatísticas de Tempo de Resposta – TCP vs R-UDP",
                fontsize=12, fontweight="bold", pad=15)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "04_stats_table_http.png"), dpi=200, bbox_inches="tight")
    plt.close()


# ── 5. Curva de Degradação ────────────────────────────────────────────────────

def plot_degradation(results):
    print("→ Gerando Gráfico 5: Curva de Degradação...")
    fig, ax = plt.subplots(figsize=(9, 5))
    
    for proto, label in [("tcp", "TCP"), ("rudp", "R-UDP")]:
        means = [compute_stats(results[s][proto])["mean"] for s in SCENARIOS]
        ax.plot(["A", "B", "C"], means, marker="o", linewidth=2.5, markersize=8,
                color=COLORS[proto], label=label)
        
        for i, sc in enumerate(["A", "B", "C"]):
            # Só plota o rótulo numérico se houver média válida maior que zero
            if means[i] > 0:
                ax.annotate(f"{means[i]:.1f}ms", (sc, means[i]), textcoords="offset points",
                            xytext=(5, 5), fontsize=9, color=COLORS[proto], fontweight='bold')
            else:
                ax.annotate("FALHA", (sc, means[i]), textcoords="offset points",
                            xytext=(5, 5), fontsize=9, color="#D32F2F", fontweight='bold')
    
    ax.set_xlabel("Cenário", fontsize=11)
    ax.set_ylabel("Tempo Médio (ms)", fontsize=11)
    ax.set_title("Degradação do Tempo de Resposta por Cenário de Rede",
                 fontsize=12, fontweight="bold", pad=15)
    ax.set_xticks(["A", "B", "C"])
    ax.set_xticklabels(["Cenário A", "Cenário B", "Cenário C"])
    ax.legend()
    ax.grid(True, ls="--", alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "05_degradation_http.png"), dpi=200)
    plt.close()


# ── Execução Principal ────────────────────────────────────────────────────────

def main():
    try:
        results = load_results()
        print("✓ Resultados carregados com sucesso!")
        print("Iniciando geração de gráficos...\n")
        
        plot_bar_comparison(results)
        plot_boxplot(results)
        plot_runs_line(results)
        plot_stats_table(results)
        plot_degradation(results)
        
        print("\n✓ SUCESSO! Todos os 5 gráficos foram salvos!")
        print("  - 01_bar_comparison_http.png")
        print("  - 02_boxplot_http.png")
        print("  - 03_runs_line_http.png")
        print("  - 04_stats_table_http.png")
        print("  - 05_degradation_http.png")
        print("  - stats_http.csv")
        
    except Exception as e:
        print(f"\nErro ao executar: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()