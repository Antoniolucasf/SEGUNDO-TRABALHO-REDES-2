#!/usr/bin/env python3
"""
Servidor DNS Minimalista - UDP
Redes de Computadores II - UFPI 2026-1
Resolve domínios usando tabela local (hosts.txt)
"""

import socket
import os
import time
import logging

# Configurações
DNS_HOST = "0.0.0.0"
DNS_PORT = 53
HOSTS_FILE = "hosts.txt"
LOG_DIR = "/app/logs"

os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [DNS] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.path.join(LOG_DIR, "dns_server.log")),
    ],
)
log = logging.getLogger("dns")


class DNSServer:
    """
    Servidor DNS simplificado que responde a consultas A (IPv4).
    
    Formato de mensagem:
    - Request:  ID|DOMINIO
    - Response: ID|DOMINIO|IP
    
    Usa tabela estática em hosts.txt (formato: IP DOMINIO)
    """
    
    def __init__(self, host=DNS_HOST, port=DNS_PORT, hosts_file=HOSTS_FILE):
        self.host = host
        self.port = port
        self.hosts_file = hosts_file
        self.zones = self._load_zones()
        self.socket = None
        self.queries_count = 0
    
    def _load_zones(self):
        """Carrega tabela de domínios do arquivo hosts.txt"""
        zones = {}
        try:
            with open(self.hosts_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        parts = line.split()
                        if len(parts) >= 2:
                            ip = parts[0]
                            domain = parts[1]
                            zones[domain] = ip
            log.info(f"Zonas carregadas: {len(zones)} domínios")
            for domain, ip in zones.items():
                log.info(f"  - {domain} -> {ip}")
        except FileNotFoundError:
            log.warning(f"Arquivo {self.hosts_file} não encontrado. Criando padrão...")
            self._create_default_hosts()
            return self._load_zones()
        
        return zones
    
    def _create_default_hosts(self):
        """Cria arquivo hosts.txt padrão se não existir"""
        default_zones = [
            "192.168.1.10 servidor-web.local",
            "192.168.1.11 api.local",
            "8.8.8.8 google.com"
        ]
        with open(self.hosts_file, 'w') as f:
            f.write('\n'.join(default_zones))
        log.info(f"Arquivo padrão criado: {self.hosts_file}")
    
    def start(self):
        """Inicia o servidor DNS"""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind((self.host, self.port))
        log.info(f"Servidor DNS rodando em {self.host}:{self.port}")
        
        try:
            while True:
                data, addr = self.socket.recvfrom(512)
                self.queries_count += 1
                response = self._process_query(data)
                self.socket.sendto(response, addr)
        except KeyboardInterrupt:
            log.info("Servidor DNS encerrado")
        finally:
            self.socket.close()
    
    def _process_query(self, data):
        """
        Processa requisição DNS.
        
        Request format:  ID|DOMAIN
        Response format: ID|DOMAIN|IP ou ID|DOMAIN|NXDOMAIN
        """
        try:
            request_str = data.decode('utf-8', errors='ignore').strip()
            parts = request_str.split('|')
            
            if len(parts) < 2:
                return b"ERROR"
            
            msg_id = parts[0]
            domain = parts[1]
            
            # Busca domínio na tabela
            # ip = self.zones.get(domain, None)
            target = self.zones.get(domain, None)
            if target == "server":
                try:
                    ip = socket.gethostbyname("server")
                except:
                    ip = "127.0.0.1"
            else:
                ip = target
            
            if ip:
                response = f"{msg_id}|{domain}|{ip}"
                log.info(f"Query #{self.queries_count}: {domain} -> {ip}")
            else:
                response = f"{msg_id}|{domain}|NXDOMAIN"
                log.info(f"Query #{self.queries_count}: {domain} -> NOT FOUND")
            
            return response.encode('utf-8')
            
        except Exception as e:
            log.error(f"Erro ao processar query: {e}")
            return b"ERROR"


if __name__ == "__main__":
    dns = DNSServer(host=DNS_HOST, port=DNS_PORT, hosts_file=HOSTS_FILE)
    dns.start()
