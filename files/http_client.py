#!/usr/bin/env python3
"""
Cliente HTTP/1.1 Simplificado
Redes de Computadores II - UFPI 2026-1
Resolve domínios via DNS e faz requisições GET via TCP ou R-UDP
"""

import socket
import struct
import sys
import time
import json
import zlib
import logging
import os

# Configurações
LOG_DIR = "/app/logs"
CHUNK_SIZE = 1400
TIMEOUT = 2.0
MAX_RETRIES = 20
# R-UDP
HDR_FMT = "!IBI HH"
HDR_SIZE = struct.calcsize(HDR_FMT)
FLAG_DATA = 0x01
FLAG_ACK = 0x02
FLAG_SYN = 0x04
FLAG_FIN = 0x08

os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [HTTP-Client] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.path.join(LOG_DIR, "http_client.log")),
    ],
)
log = logging.getLogger("http_client")


# ── Cliente DNS ────────────────────────────────────────────────────────────────

class DNSClient:
    """Cliente DNS minimalista"""
    
    def __init__(self, server_host="localhost", server_port=53, timeout=5.0):
        self.server_host = server_host
        self.server_port = server_port
        self.timeout = timeout
        self.msg_id = 0
    
    def resolve(self, domain):
        """Resolve domínio para IP"""
        self.msg_id = (self.msg_id + 1) % 65536
        
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(self.timeout)
            
            query = f"{self.msg_id}|{domain}"
            start_time = time.time()
            log.info(f"Resolvendo '{domain}'...")
            
            sock.sendto(query.encode('utf-8'), (self.server_host, self.server_port))
            response, _ = sock.recvfrom(512)
            
            elapsed = time.time() - start_time
            
            parts = response.decode('utf-8', errors='ignore').split('|')
            
            if len(parts) >= 3 and parts[2] != "NXDOMAIN":
                ip = parts[2]
                log.info(f"✓ {domain} = {ip} ({elapsed*1000:.2f}ms)")
                sock.close()
                return ip, elapsed
            
            log.warning(f"✗ {domain} não encontrado")
            sock.close()
            return None, elapsed
            
        except socket.timeout:
            log.warning(f"Timeout ao resolver '{domain}'")
            return None, self.timeout
        except Exception as e:
            log.error(f"Erro ao resolver: {e}")
            return None, 0


# ── Utilitários R-UDP ──────────────────────────────────────────────────────────

X_CUSTOM_AUTH = "20239042538|Antonio Lucas"


def calc_checksum(data):
    """CRC-32"""
    return zlib.crc32(data) & 0xFFFFFFFF


def build_packet(seq, flags, payload=b""):
    """Constrói pacote R-UDP"""
    auth = X_CUSTOM_AUTH.encode()
    csum = calc_checksum(payload)
    header = struct.pack(HDR_FMT, seq, flags, csum, len(auth), len(payload))
    return header + auth + payload


def parse_packet(raw):
    """Desempacota pacote R-UDP"""
    if len(raw) < HDR_SIZE:
        return None
    seq, flags, csum, auth_len, data_len = struct.unpack_from(HDR_FMT, raw)
    offset = HDR_SIZE
    auth = raw[offset:offset + auth_len]
    offset += auth_len
    payload = raw[offset:offset + data_len]
    if calc_checksum(payload) != csum:
        return None
    return seq, flags, auth.decode(errors="replace"), payload


# ── Cliente HTTP/TCP ──────────────────────────────────────────────────────────

def http_get_tcp(domain, ip, path="/", port=8000, dns_time=0):
    """
    Faz GET request via TCP
    
    Retorna:
        dict com status_code, headers, body, dns_time, http_time, total_time
    """
    result = {
        'success': False,
        'status_code': None,
        'headers': {},
        'body': b'',
        'dns_time': dns_time,
        'http_time': 0,
        'total_time': 0,
        'error': None
    }
    
    try:
        log.info(f"Conectando a {ip}:{port} (TCP)...")
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(10.0)
        
        http_start = time.time()
        sock.connect((ip, port))
        
        # Envia GET request
        # Envia GET request
        request = f"GET {path} HTTP/1.1\r\nHost: {domain}\r\n\r\n"
        log.info(f"{request.split(chr(13))[0]}")
        sock.sendall(request.encode('utf-8'))
        
        # Recebe resposta
        response_data = b''
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            response_data += chunk
        
        sock.close()
        http_time = time.time() - http_start
        
        # Parse resposta
        response_str = response_data.decode('utf-8', errors='ignore')
        parts = response_str.split('\r\n\r\n', 1)
        
        if len(parts) >= 1:
            headers_str = parts[0]
            body = parts[1].encode() if len(parts) > 1 else b''
            
            header_lines = headers_str.split('\r\n')
            status_line = header_lines[0]
            
            try:
                status_code = int(status_line.split()[1])
            except:
                status_code = 0
            
            result['status_code'] = status_code
            result['body'] = body
            result['http_time'] = http_time
            result['total_time'] = dns_time + http_time
            
            # Parse headers
            for line in header_lines[1:]:
                if ':' in line:
                    key, value = line.split(':', 1)
                    result['headers'][key.strip()] = value.strip()
            
            result['success'] = (status_code == 200)
            log.info(f"{status_line} | {len(body)} bytes | {http_time*1000:.2f}ms (HTTP)")
        
        return result
        
    except Exception as e:
        result['error'] = str(e)
        log.error(f"Erro TCP: {e}")
        return result


# ── Cliente HTTP/R-UDP ────────────────────────────────────────────────────────

def http_get_rudp(domain, ip, path="/", port=8001, dns_time=0):
    result = {
        'success': False, 'status_code': None, 'headers': {}, 'body': b'',
        'dns_time': dns_time, 'http_time': 0, 'total_time': 0, 'error': None
    }
    
    try:
        log.info(f"Conectando a {ip}:{port} (R-UDP)...")
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(TIMEOUT)
        addr = (ip, port)
        
        http_start = time.time()
        
        # Envia SYN com GET request (seq=0)
        request = f"GET {path} HTTP/1.1\r\n\r\n"
        syn_pkt = build_packet(0, FLAG_SYN, request.encode('utf-8'))
        
        log.info(f"{request}")
        
        # Envia SYN com retransmissão
        # Envia SYN com retransmissão
        # === BLOCO CORRIGIDO DO SYN-ACK ===
        syn_ack_received = False
        for attempt in range(MAX_RETRIES):
            sock.sendto(syn_pkt, addr)
            try:
                raw, server_addr = sock.recvfrom(65535)
                
                # CORREÇÃO CRÍTICA: Compara apenas o IP (server_addr[0]), 
                # pois a porta muda no canal dedicado do servidor!
                if server_addr[0] != addr[0]:
                    continue
                    
                parsed = parse_packet(raw)
                # Garante que é um ACK e que responde à sequência 0
                if parsed and (parsed[1] & FLAG_ACK) and parsed[0] == 0:
                    log.info(f"✓ SYN-ACK recebido! Nova porta do canal: {server_addr[1]}")
                    
                    #ATUALIZA O ENDEREÇO COM A NOVA PORTA DEDICADA DO SERVIDOR
                    addr = server_addr
                    syn_ack_received = True
                    break
            except socket.timeout:
                pass
                
        if not syn_ack_received:
            result['error'] = "Sem resposta ao SYN"
            return result
        
        # Recebe dados Stop-and-Wait
        expected_seq = 1
        response_data = b''
        
        while True:
            try:
                sock.settimeout(TIMEOUT)
                raw, server_addr = sock.recvfrom(65535)
                
                # ✨ SEGURANÇA: Garante que os dados vêm estritamente do servidor ativo
                if server_addr != addr:
                    continue
                    
                parsed = parse_packet(raw)
                if not parsed:
                    continue
                
                seq, flags, auth, payload = parsed
                
                if flags & FLAG_FIN:
                    ack_pkt = build_packet(seq, FLAG_ACK)
                    sock.sendto(ack_pkt, addr)
                    log.info("✓ FIN recebido")
                    break
                
                if flags & FLAG_DATA:
                    if seq == expected_seq:
                        response_data += payload
                        expected_seq += 1
                        ack_pkt = build_packet(seq, FLAG_ACK)
                        sock.sendto(ack_pkt, addr)
                    elif seq < expected_seq:
                        # Se o servidor retransmitir pacote antigo, reenvia o ACK para destravá-lo
                        ack_pkt = build_packet(seq, FLAG_ACK)
                        sock.sendto(ack_pkt, addr)
                        
            except socket.timeout:
                log.warning("⏱ Timeout aguardando dados")
                break
                
        http_time = time.time() - http_start
        sock.close()
        
        # Parse da resposta HTTP
        response_str = response_data.decode('utf-8', errors='ignore')
        parts = response_str.split('\r\n\r\n', 1)
        
        if len(parts) >= 1:
            headers_str = parts[0]
            body = parts[1].encode() if len(parts) > 1 else b''
            header_lines = headers_str.split('\r\n')
            status_line = header_lines[0]
            
            try:
                status_code = int(status_line.split()[1])
            except:
                status_code = 0
            
            result['status_code'] = status_code
            result['body'] = body
            result['http_time'] = http_time
            result['total_time'] = dns_time + http_time
            
            for line in header_lines[1:]:
                if ':' in line:
                    key, value = line.split(':', 1)
                    result['headers'][key.strip()] = value.strip()
            
            result['success'] = (status_code == 200 or status_code == 404) # Aceita 404 como sucesso de protocolo
            log.info(f"✓ {status_line} | {len(body)} bytes | {http_time*1000:.2f}ms (HTTP)")
        
        return result
        
    except Exception as e:
        result['error'] = str(e)
        log.error(f"Erro R-UDP: {e}")
        return result


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Cliente HTTP com resolução DNS")
    parser.add_argument("--mode", choices=["tcp", "rudp"], required=True, help="Protocolo de transporte")
    parser.add_argument("--domain", default="servidor-web.local", help="Domínio a acessar")
    parser.add_argument("--path", default="/", help="Caminho do recurso")
    parser.add_argument("--dns-host", default="localhost", help="Host do servidor DNS")
    parser.add_argument("--dns-port", type=int, default=53, help="Porta do servidor DNS")
    parser.add_argument("--http-port", type=int, default=None, help="Porta HTTP (padrão: 8000 TCP, 8001 R-UDP)")
    
    args = parser.parse_args()
    
    # Resolve domínio
    dns_client = DNSClient(server_host=args.dns_host, server_port=args.dns_port)
    ip, dns_time = dns_client.resolve(args.domain)
    
    if not ip:
        log.error("Não foi possível resolver o domínio")
        sys.exit(1)
    
    # Faz requisição HTTP
    if args.mode == "tcp":
        http_port = args.http_port or 8000
        result = http_get_tcp(args.domain, ip, args.path, http_port, dns_time)
    else:  # rudp
        http_port = args.http_port or 8001
        result = http_get_rudp(args.domain, ip, args.path, http_port, dns_time)
    
    # Log resultado
    _write_log(args.mode, result)
    
    # Output final
    print(f"\n{'='*60}")
    print(f"Protocolo: {args.mode.upper()}")
    print(f"Status: {result['status_code']}")
    print(f"DNS Time: {result['dns_time']*1000:.2f}ms")
    print(f"HTTP Time: {result['http_time']*1000:.2f}ms")
    print(f"Total Time: {result['total_time']*1000:.2f}ms")
    print(f"Body Size: {len(result['body'])} bytes")
    print(f"Success: {'' if result['success'] else 'Erro'}")
    print(f"{'='*60}\n")
    
    if result['error']:
        log.error(f"Erro: {result['error']}")
        sys.exit(1)


def _write_log(mode, result):
    """Escreve resultado em JSONL"""
    path = os.path.join(LOG_DIR, f"http_{mode}_results.jsonl")
    with open(path, "a") as f:
        f.write(json.dumps({
            "timestamp": time.time(),
            "protocol": mode,
            "status_code": result['status_code'],
            "dns_time": round(result['dns_time'], 6),
            "http_time": round(result['http_time'], 6),
            "total_time": round(result['total_time'], 6),
            "body_size": len(result['body']),
            "success": result['success'],
        }) + "\n")


if __name__ == "__main__":
    main()
