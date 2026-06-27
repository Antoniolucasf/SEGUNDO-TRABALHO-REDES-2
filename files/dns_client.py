#!/usr/bin/env python3
"""
Cliente DNS Minimalista
Redes de Computadores II - UFPI 2026-1
Resolve domínios consultando servidor DNS via UDP
"""

import socket
import time
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [DNS-Client] %(message)s",
)
log = logging.getLogger("dns_client")


class DNSClient:
    """
    Cliente DNS que resolve domínios.
    
    Formato:
    - Query:    ID|DOMAIN
    - Response: ID|DOMAIN|IP
    
    Implementa timeout na camada de aplicação (UDP não faz retransmissão automática).
    """
    
    def __init__(self, server_host="localhost", server_port=53, timeout=5.0):
        self.server_host = server_host
        self.server_port = server_port
        self.timeout = timeout
        self.msg_id = 0
    
    def resolve(self, domain):
        """
        Resolve um domínio para IP.
        
        Args:
            domain (str): Domínio a resolver (ex: "servidor-web.local")
        
        Returns:
            str: Endereço IP do domínio, ou None se não encontrado/erro
        """
        self.msg_id = (self.msg_id + 1) % 65536
        
        try:
            # Cria socket UDP
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(self.timeout)
            
            # Monta query: ID|DOMINIO
            query = f"{self.msg_id}|{domain}"
            
            start_time = time.time()
            log.debug(f"Resolvendo '{domain}'...")
            
            # Envia query
            sock.sendto(query.encode('utf-8'), (self.server_host, self.server_port))
            
            # Aguarda resposta
            response, _ = sock.recvfrom(512)
            
            elapsed = time.time() - start_time
            
            # Parse resposta: ID|DOMINIO|IP ou ID|DOMINIO|NXDOMAIN
            parts = response.decode('utf-8', errors='ignore').split('|')
            
            if len(parts) >= 3:
                returned_id, returned_domain, ip = parts[0], parts[1], parts[2]
                
                if ip != "NXDOMAIN":
                    log.info(f"✓ {domain} = {ip} ({elapsed*1000:.2f}ms)")
                    sock.close()
                    return ip
                else:
                    log.warning(f"✗ Domínio '{domain}' não encontrado (NXDOMAIN)")
                    sock.close()
                    return None
            
            sock.close()
            return None
            
        except socket.timeout:
            log.warning(f"⏱ Timeout ao resolver '{domain}' (>{self.timeout}s)")
            return None
        except Exception as e:
            log.error(f"Erro ao resolver '{domain}': {e}")
            return None


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Uso: python3 dns_client.py <dominio> [servidor] [porta]")
        print("Exemplos:")
        print("  python3 dns_client.py servidor-web.local")
        print("  python3 dns_client.py servidor-web.local localhost 53")
        sys.exit(1)
    
    domain = sys.argv[1]
    server = sys.argv[2] if len(sys.argv) > 2 else "localhost"
    port = int(sys.argv[3]) if len(sys.argv) > 3 else 53
    
    client = DNSClient(server_host=server, server_port=port, timeout=5.0)
    ip = client.resolve(domain)
    
    if ip:
        print(f"{ip}")
    else:
        print("FAILED")
