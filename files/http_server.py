#!/usr/bin/env python3
"""
Servidor HTTP/1.1 Simplificado - TCP e R-UDP
Redes de Computadores II - UFPI 2026-1
Serve páginas HTML e arquivos estáticos via HTTP GET
Suporta transporte via TCP nativo e R-UDP (Stop-and-Wait)
"""

import socket
import os
import mimetypes
import struct
import json
import time
import logging
import threading
import zlib

# Configurações
HTTP_HOST = "0.0.0.0"
HTTP_TCP_PORT = 8000
HTTP_RUDP_PORT = 8001
DOCUMENT_ROOT = "/app/files"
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

# Matrícula e Nome (personalizar com seus dados)
MATRICULA = "20239042538"
NOME = "Antonio Lucas"

os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(DOCUMENT_ROOT, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [HTTP] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.path.join(LOG_DIR, "http_server.log")),
    ],
)
log = logging.getLogger("http")


# ── Utilitários R-UDP ──────────────────────────────────────────────────────────

X_CUSTOM_AUTH = f"{MATRICULA}|{NOME}"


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


# ── Servidor HTTP/TCP ─────────────────────────────────────────────────────────

class HTTPServerTCP:
    """Servidor HTTP via TCP"""
    
    def __init__(self, host=HTTP_HOST, port=HTTP_TCP_PORT):
        self.host = host
        self.port = port
        self.socket = None
    
    def start(self):
        """Inicia servidor HTTP/TCP"""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind((self.host, self.port))
        self.socket.listen(5)
        log.info(f"Servidor HTTP/TCP rodando em {self.host}:{self.port}")
        
        try:
            while True:
                client_socket, client_addr = self.socket.accept()
                log.info(f"Conexão TCP de {client_addr[0]}:{client_addr[1]}")
                try:
                    self._handle_client(client_socket, client_addr)
                except Exception as e:
                    log.error(f"Erro ao processar cliente TCP: {e}")
                finally:
                    client_socket.close()
        except KeyboardInterrupt:
            log.info("Servidor HTTP/TCP encerrado")
        finally:
            if self.socket:
                self.socket.close()
    
    def _handle_client(self, client_socket, client_addr):
        """Processa requisição HTTP do cliente"""
        request_data = client_socket.recv(4096).decode('utf-8', errors='ignore')
        
        if not request_data:
            return
        
        lines = request_data.split('\r\n')
        request_line = lines[0].split()
        
        if len(request_line) < 2:
            response = self._build_response(400, "Bad Request", b"")
            client_socket.sendall(response)
            return
        
        method = request_line[0]
        path = request_line[1]
        
        log.info(f"  {method} {path}")
        
        if method != "GET":
            response = self._build_response(405, "Method Not Allowed", b"")
            client_socket.sendall(response)
            return
        
        if path == "/":
            path = "/index.html"
        
        filepath = os.path.join(DOCUMENT_ROOT, path.lstrip('/'))
        
        real_path = os.path.realpath(filepath)
        real_root = os.path.realpath(DOCUMENT_ROOT)
        
        if not real_path.startswith(real_root):
            response = self._build_response(403, "Forbidden", b"")
            client_socket.sendall(response)
            return
        
        if os.path.isfile(filepath):
            with open(filepath, 'rb') as f:
                content = f.read()
            
            content_type = mimetypes.guess_type(filepath)[0] or "application/octet-stream"
            response = self._build_response(200, "OK", content, content_type)
            log.info(f" Ok 200 OK ({len(content)} bytes)")
        else:
            response = self._build_response(404, "Not Found", b"")
            log.info(f" X 404 Not Found")
        
        client_socket.sendall(response)
    
    def _build_response(self, status_code, status_text, body, content_type="text/html"):
        """Constrói resposta HTTP/1.1"""
        if isinstance(body, str):
            body = body.encode('utf-8')
        
        headers = [
            f"HTTP/1.1 {status_code} {status_text}",
            f"Content-Type: {content_type}",
            f"Content-Length: {len(body)}",
            f"X-Custom-Auth: {X_CUSTOM_AUTH}",
            "Connection: close",
            ""
        ]
        
        header_str = "\r\n".join(headers)
        return header_str.encode('utf-8') + b"\r\n" + body


# ── Servidor HTTP/R-UDP ───────────────────────────────────────────────────────

class HTTPServerRUDP:
    """Servidor HTTP via R-UDP"""
    
    def __init__(self, host=HTTP_HOST, port=HTTP_RUDP_PORT):
        self.host = host
        self.port = port
        # CORREÇÃO: Criando e associando o socket UDP base que estava faltando
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind((self.host, self.port))
    
    def start(self):
        """Loop principal do servidor R-UDP (Apenas escuta handshakes)"""
        log.info(f"Servidor HTTP/R-UDP rodando em {self.host}:{self.port}")
        
        self.socket.settimeout(None)
        
        while True:
            try:
                raw, addr = self.socket.recvfrom(65535)
                self._handle_client(raw, addr)
            except Exception as e:
                log.error(f"❌ Erro no loop principal R-UDP: {e}")
                continue
    
    def _handle_client(self, raw, addr):
        """Processa a requisição R-UDP criando um canal dedicado"""
        dedicated_sock = None
        try:
            parsed = parse_packet(raw)
            if not parsed or not (parsed[1] & FLAG_SYN):
                return
                
            dedicated_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            dedicated_sock.settimeout(TIMEOUT)
            
            ack_pkt = build_packet(0, FLAG_ACK)
            dedicated_sock.sendto(ack_pkt, addr)
            
            payload = parsed[3].decode('utf-8', errors='ignore')
            
            # --- PROCESSAMENTO DINÂMICO HTTP VIA R-UDP ---
            lines = payload.split('\r\n')
            if not lines or len(lines[0].split()) < 2:
                response_bytes = self._build_http_response(400, "Bad Request", b"")
            else:
                request_line = lines[0].split()
                method = request_line[0]
                path = request_line[1]
                
                log.info(f"  [R-UDP] {method} {path}")
                
                if method != "GET":
                    response_bytes = self._build_http_response(405, "Method Not Allowed", b"")
                else:
                    if path == "/" or not path.startswith('/'):
                        # Trata casos onde a barra inicial some ou requisição vai na raiz
                        path = "/index.html" if path in ["/", ""] else f"/{path}"
                    
                    filepath = os.path.join(DOCUMENT_ROOT, path.lstrip('/'))
                    real_path = os.path.realpath(filepath)
                    real_root = os.path.realpath(DOCUMENT_ROOT)
                    
                    if not real_path.startswith(real_root):
                        response_bytes = self._build_http_response(403, "Forbidden", b"")
                    elif os.path.isfile(filepath):
                        with open(filepath, 'rb') as f:
                            content = f.read()
                        content_type = mimetypes.guess_type(filepath)[0] or "application/octet-stream"
                        response_bytes = self._build_http_response(200, "OK", content, content_type)
                        log.info(f"  ✓ [R-UDP] 200 OK ({len(content)} bytes)")
                    else:
                        response_bytes = self._build_http_response(404, "Not Found", b"")
                        log.info(f"  ✗ [R-UDP] 404 Not Found")
            # ----------------------------------------------
            
            self._send_rudp_dedicated(dedicated_sock, addr, response_bytes)
            
        except Exception as e:
            log.error(f"Erro ao tratar cliente R-UDP: {e}")
        finally:
            if dedicated_sock:
                try:
                    dedicated_sock.close()
                except:
                    pass
    
    def _build_http_response(self, status_code, status_text, body, content_type="text/html"):
        """Constrói resposta HTTP/1.1"""
        if isinstance(body, str):
            body = body.encode('utf-8')
        
        headers = [
            f"HTTP/1.1 {status_code} {status_text}",
            f"Content-Type: {content_type}",
            f"Content-Length: {len(body)}",
            f"X-Custom-Auth: {X_CUSTOM_AUTH}",
            "Connection: close",
            ""
        ]
        
        header_str = "\r\n".join(headers)
        return header_str.encode('utf-8') + b"\r\n" + body
    
    def _send_rudp_dedicated(self, sock, addr, http_response):
        """Envia resposta HTTP via R-UDP Stop-and-Wait usando o socket dedicado"""
        seq = 1
        offset = 0
        
        while offset < len(http_response):
            chunk = http_response[offset:offset + CHUNK_SIZE]
            pkt = build_packet(seq, FLAG_DATA, chunk)
            
            for attempt in range(MAX_RETRIES):
                sock.sendto(pkt, addr)
                try:
                    raw, addr2 = sock.recvfrom(65535)
                    parsed = parse_packet(raw)
                    if parsed and (parsed[1] & FLAG_ACK) and parsed[0] == seq:
                        break
                except socket.timeout:
                    pass
            
            offset += len(chunk)
            seq += 1
        
        fin_pkt = build_packet(seq, FLAG_FIN)
        for _ in range(MAX_RETRIES):
            sock.sendto(fin_pkt, addr)
            try:
                raw, _ = sock.recvfrom(65535)
                parsed = parse_packet(raw)
                if parsed and (parsed[1] & FLAG_ACK) and parsed[0] == seq:
                    break
            except socket.timeout:
                pass


# ── Main ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    t_tcp = threading.Thread(
        target=lambda: HTTPServerTCP(HTTP_HOST, HTTP_TCP_PORT).start(),
        daemon=True
    )
    t_rudp = threading.Thread(
        target=lambda: HTTPServerRUDP(HTTP_HOST, HTTP_RUDP_PORT).start(),
        daemon=True
    )
    
    log.info("Iniciando servidores HTTP (TCP + R-UDP) em paralelo...")
    t_tcp.start()
    t_rudp.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log.info("Encerrando...")