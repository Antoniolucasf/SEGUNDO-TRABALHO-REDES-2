#!/bin/bash
# Funções auxiliares para trabalhar com o projeto

# Cores
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# ─────────────────────────────────────────────────────────────────────────────

echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}"
echo -e "${BLUE}  Helpers para Projeto HTTP/1.1 + R-UDP + DNS${NC}"
echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}"
echo ""

# Menu
show_menu() {
    echo -e "${YELLOW}Escolha uma opção:${NC}"
    echo "1) Build das imagens Docker"
    echo "2) Iniciar servidores (DNS + HTTP)"
    echo "3) Parar servidores"
    echo "4) Teste rápido (DNS + HTTP)"
    echo "5) Teste completo com traffic control"
    echo "6) Gerar gráficos"
    echo "7) Ver logs DNS"
    echo "8) Ver logs HTTP Server"
    echo "9) Ver logs HTTP Client"
    echo "10) Copiar resultados para host"
    echo "11) Limpar tudo (containers + volumes)"
    echo "0) Sair"
    echo ""
}

# Funções

build() {
    echo -e "${BLUE}→ Building Docker images...${NC}"
    docker-compose build
    echo -e "${GREEN}✓ Build concluído${NC}"
}

start() {
    echo -e "${BLUE}→ Iniciando DNS + HTTP Server...${NC}"
    docker-compose up -d dns server
    sleep 2
    docker-compose ps
    echo -e "${GREEN}✓ Servidores iniciados${NC}"
}

stop() {
    echo -e "${BLUE}→ Parando containers...${NC}"
    docker-compose stop
    docker-compose ps
    echo -e "${GREEN}✓ Containers parados${NC}"
}

quick_test() {
    echo -e "${BLUE}→ Executando testes rápidos...${NC}"
    echo ""
    
    echo -e "${YELLOW}[1/3] Teste DNS${NC}"
    docker-compose run --rm client python3 dns_client.py servidor-web.local dns 53
    echo ""
    
    echo -e "${YELLOW}[2/3] Teste HTTP/TCP${NC}"
    docker-compose run --rm client python3 http_client.py --mode tcp \
        --domain servidor-web.local --dns-host dns 2>/dev/null | tail -10
    echo ""
    
    echo -e "${YELLOW}[3/3] Teste HTTP/R-UDP${NC}"
    docker-compose run --rm client python3 http_client.py --mode rudp \
        --domain servidor-web.local --dns-host dns 2>/dev/null | tail -10
    echo ""
    
    echo -e "${GREEN}✓ Testes rápidos concluídos${NC}"
}

full_test() {
    echo -e "${BLUE}→ Executando testes completos (15-20 min)...${NC}"
    echo -e "${YELLOW}   Isso pode levar um tempo. Aproveita para tomar um café!${NC}"
    echo ""
    
    docker-compose run --rm client python3 run_tests_http.py
    
    echo ""
    echo -e "${GREEN}✓ Testes concluídos${NC}"
    echo -e "${YELLOW}Resultados em: all_http_results.json${NC}"
}

graphs() {
    echo -e "${BLUE}→ Gerando gráficos...${NC}"
    docker-compose run --rm client python3 generate_graphs_http.py
    echo ""
    echo -e "${GREEN}✓ Gráficos gerados${NC}"
}

logs_dns() {
    echo -e "${BLUE}→ Logs do DNS Server${NC}"
    docker-compose logs dns
}

logs_http_server() {
    echo -e "${BLUE}→ Logs do HTTP Server${NC}"
    docker-compose logs server
}

logs_http_client() {
    echo -e "${BLUE}→ Logs do HTTP Client${NC}"
    docker-compose logs client
}

copy_results() {
    echo -e "${BLUE}→ Copiando resultados para host...${NC}"
    
    mkdir -p ./resultados/logs
    mkdir -p ./resultados/graficos
    
    echo "   Copiando logs..."
    docker cp http-server:/app/logs/. ./resultados/logs/ 2>/dev/null || true
    
    echo "   Copiando gráficos..."
    docker cp http-client:/app/. ./resultados/graficos/ 2>/dev/null || true
    
    echo ""
    echo -e "${GREEN}✓ Resultados copiados para ./resultados/${NC}"
    ls -lah ./resultados/
}

cleanup() {
    echo -e "${RED}→ Limpando TUDO (containers + volumes)...${NC}"
    read -p "   Tem certeza? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        docker-compose down -v
        docker system prune -a --force
        echo -e "${GREEN}✓ Limpeza concluída${NC}"
    else
        echo "   Cancelado"
    fi
}

# ─────────────────────────────────────────────────────────────────────────────

# Menu interativo
while true; do
    show_menu
    read -p "Opção: " choice
    
    case $choice in
        1) build ;;
        2) start ;;
        3) stop ;;
        4) quick_test ;;
        5) full_test ;;
        6) graphs ;;
        7) logs_dns ;;
        8) logs_http_server ;;
        9) logs_http_client ;;
        10) copy_results ;;
        11) cleanup ;;
        0) echo -e "${GREEN}Até logo!${NC}"; exit 0 ;;
        *) echo -e "${RED}Opção inválida${NC}" ;;
    esac
    
    echo ""
    read -p "Pressione ENTER para continuar..."
    clear
done
