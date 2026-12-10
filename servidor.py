"""
OMNEA — servidor leve de sincronização de rolagens em tempo real.

Usa apenas biblioteca padrão do Python (sem dependências externas).

Como rodar:
    python servidor.py
    python servidor.py --host 0.0.0.0 --port 5050

Endpoints:
    GET    /health               -> {"ok": true}
    GET    /rolagens?desde=<id>  -> {"rolagens": [...], "ultimo_id": <int>}
    POST   /rolagens             -> cria e publica uma rolagem
    DELETE /rolagens             -> limpa o histórico do servidor
"""

import argparse
import json
import os
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PASTA_SERVIDOR = os.path.dirname(os.path.abspath(__file__))
PASTA_DADOS = os.environ.get("OMNEA_DADOS_DIR") or os.path.join(PASTA_SERVIDOR, "dados")
ARQUIVO_ROLAGENS = os.path.join(PASTA_DADOS, "rolagens.json")
LIMITE_SERVIDOR = 200

_lock = threading.Lock()
_rolagens = []
_proximo_id = 1


def _carregar_inicial():
    global _rolagens, _proximo_id
    try:
        with open(ARQUIVO_ROLAGENS, "r", encoding="utf-8") as f:
            dados = json.load(f)
        lista = dados.get("rolagens", []) if isinstance(dados, dict) else []
        if isinstance(lista, list):
            _rolagens = lista[-LIMITE_SERVIDOR:]
            maior = max((int(r.get("id", 0)) for r in _rolagens), default=0)
            _proximo_id = maior + 1
    except (FileNotFoundError, json.JSONDecodeError, OSError, ValueError):
        _rolagens = []
        _proximo_id = 1


def _salvar_disco():
    try:
        os.makedirs(PASTA_DADOS, exist_ok=True)
        tmp = ARQUIVO_ROLAGENS + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"rolagens": _rolagens}, f, ensure_ascii=False, indent=2)
        os.replace(tmp, ARQUIVO_ROLAGENS)
    except OSError:
        pass


class HandlerOMNEA(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # log enxuto no terminal
        print(f"[OMNEA] {self.address_string()} - {fmt % args}")

    def _enviar_json(self, status, payload):
        corpo = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._enviar_json(200, {"ok": True})
            return

        if parsed.path == "/rolagens":
            params = parse_qs(parsed.query)
            try:
                desde = int((params.get("desde") or ["0"])[0])
            except ValueError:
                desde = 0

            with _lock:
                novas = [r for r in _rolagens if int(r.get("id", 0)) > desde]
                ultimo_id = _rolagens[-1]["id"] if _rolagens else 0

            self._enviar_json(200, {"rolagens": novas, "ultimo_id": ultimo_id})
            return

        self._enviar_json(404, {"erro": "rota não encontrada"})

    def do_POST(self):
        global _proximo_id
        parsed = urlparse(self.path)
        if parsed.path != "/rolagens":
            self._enviar_json(404, {"erro": "rota não encontrada"})
            return

        try:
            tamanho = int(self.headers.get("Content-Length", "0"))
            bruto = self.rfile.read(tamanho) if tamanho > 0 else b"{}"
            dados = json.loads(bruto.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            self._enviar_json(400, {"erro": "JSON inválido"})
            return

        if not isinstance(dados, dict) or "expressao" not in dados or "total" not in dados:
            self._enviar_json(400, {"erro": "campos obrigatórios: expressao, total"})
            return

        with _lock:
            entrada = {
                "id": _proximo_id,
                "client_id": str(dados.get("client_id") or ""),
                "usuario": str(dados.get("usuario") or "desconhecido"),
                "expressao": str(dados.get("expressao") or ""),
                "rolagens": list(dados.get("rolagens") or []),
                "modificador": int(dados.get("modificador") or 0),
                "total": int(dados.get("total") or 0),
                "lados": int(dados.get("lados") or 0),
                "soma": int(dados.get("soma") or 0),
                "origem": str(dados.get("origem") or ""),
                "criado_em": datetime.now().strftime("%H:%M:%S"),
            }
            _proximo_id += 1
            _rolagens.append(entrada)
            if len(_rolagens) > LIMITE_SERVIDOR:
                del _rolagens[:-LIMITE_SERVIDOR]
            _salvar_disco()

        self._enviar_json(201, {"ok": True, "rolagem": entrada})

    def do_DELETE(self):
        parsed = urlparse(self.path)
        if parsed.path != "/rolagens":
            self._enviar_json(404, {"erro": "rota não encontrada"})
            return

        with _lock:
            _rolagens.clear()
            _salvar_disco()

        self._enviar_json(200, {"ok": True})


def main():
    parser = argparse.ArgumentParser(description="OMNEA — servidor de rolagens em tempo real")
    parser.add_argument(
        "--host",
        default=os.environ.get("OMNEA_HOST", "0.0.0.0"),
        help="endereço de escuta (padrão: 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("OMNEA_PORT", "5050")),
        help="porta HTTP (padrão: 5050)",
    )
    args = parser.parse_args()

    _carregar_inicial()
    servidor = ThreadingHTTPServer((args.host, args.port), HandlerOMNEA)
    print(f"[OMNEA] Servidor de rolagens ouvindo em http://{args.host}:{args.port}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\n[OMNEA] Servidor encerrado.")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
