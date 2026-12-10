import argparse
import ctypes
import getpass
import hashlib
import json
import os
import queue
import random
import secrets
import subprocess
import sys
import threading
import tkinter as tk
import urllib.error
import urllib.request
import uuid
from ctypes import wintypes
from tkinter import font as tkfont

from PIL import Image, ImageTk

# =============================================================================
# IDENTIDADE
# =============================================================================

NOME_APP = "19XX.cmd"
NOME_APP_MESTRE = "term_cia"
SUBTITULO_APP = "terminal session — local host"
NOME_SISTEMA = "terminal"

# Contas ficam só no OMNEA (nunca no ENTROPIA / sara.py).
# Em .exe (--onefile), recursos embutidos ficam em sys._MEIPASS e dados graváveis ao lado do .exe.
if getattr(sys, "frozen", False):
    PASTA_RECURSOS = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    PASTA_APP = os.path.dirname(sys.executable)
else:
    PASTA_APP = os.path.dirname(os.path.abspath(__file__))
    PASTA_RECURSOS = PASTA_APP

PASTA_DADOS = os.path.join(PASTA_APP, "dados")
ARQUIVO_USUARIOS = os.path.join(PASTA_DADOS, "usuarios.json")
ARQUIVO_USUARIOS_EMBUTIDO = os.path.join(PASTA_RECURSOS, "dados", "usuarios.json")
ARQUIVO_PERSONAGENS = os.path.join(PASTA_DADOS, "personagens.json")
PASTA_FOTOS = os.path.join(PASTA_DADOS, "fotos")
ARQUIVO_LOGO_CIA = os.path.join(PASTA_RECURSOS, "cia_white.png")
ARQUIVO_LOGO_EYE = os.path.join(PASTA_RECURSOS, "eye_white.png")
ARQUIVO_SOM_GLITCH = os.path.join(PASTA_RECURSOS, "Glitch - Sound Effect (HD).mp3")
ARQUIVO_CONFIG = os.path.join(PASTA_DADOS, "config.json")
ARQUIVO_CONFIG_EMBUTIDO = os.path.join(PASTA_RECURSOS, "dados", "config.json")
SERVIDOR_PADRAO = "http://212.85.19.190:5050"
INTERVALO_POLL_ROLAGENS_MS = 1000

TAMANHO_FOTO_DIALOG = (120, 120)
TAMANHO_FOTO_CARD = (72, 72)
EXTENSOES_FOTO = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")

# Quarto fator secreto (só na criação de conta; NÃO entra no login).
# Mestre → term_cia (verde). Ordinario → (usuario).acc (branco).
ROLES_VALIDOS = ("Mestre", "Ordinario")

ABAS_MENU = (
    "Fichas",
    "Rolagem de Dados",
)

# Tamanho do histórico da aba Rolagem de Dados (mesmo limite do ENTROPIA).
LIMITE_HISTORICO_ROLAGENS = 50


def obter_url_servidor():
    """URL do servidor de rolagens (env OMNEA_SERVIDOR > dados/config.json > padrão)."""
    url = os.environ.get("OMNEA_SERVIDOR", "").strip()
    if not url:
        for caminho in (ARQUIVO_CONFIG, ARQUIVO_CONFIG_EMBUTIDO):
            try:
                with open(caminho, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                if isinstance(cfg, dict) and str(cfg.get("servidor_url", "")).strip():
                    url = str(cfg.get("servidor_url", "")).strip()
                    break
            except (FileNotFoundError, json.JSONDecodeError, OSError):
                pass
    return (url or SERVIDOR_PADRAO).rstrip("/")


_proc_som_glitch = None


def _tocar_som_glitch(hwnd=None):
    """Toca o áudio do glitch sem abrir janela de vídeo (suporta MP3 e MP4)."""
    global _proc_som_glitch
    _ = hwnd
    if sys.platform != "win32" or not os.path.isfile(ARQUIVO_SOM_GLITCH):
        return
    _parar_som_glitch()
    try:
        caminho = ARQUIVO_SOM_GLITCH.replace("'", "''")
        script = (
            "Add-Type -AssemblyName PresentationCore; "
            "$p = New-Object System.Windows.Media.MediaPlayer; "
            f"$p.Open([Uri]::new('{caminho}')); "
            "$p.Play(); "
            "Start-Sleep -Seconds 30"
        )
        _proc_som_glitch = subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except Exception:
        _proc_som_glitch = None


def _parar_som_glitch():
    """Para imediatamente o áudio do glitch."""
    global _proc_som_glitch
    proc = _proc_som_glitch
    _proc_som_glitch = None
    if proc is not None:
        try:
            proc.terminate()
        except Exception:
            pass


# =============================================================================
# CONTAS (inspirado no login do ENTROPIA: usuario + senha + palavra-chave + role)
# =============================================================================


class ErroAutenticacao(Exception):
    def __init__(self, motivo, campo=None):
        super().__init__(motivo)
        self.motivo = motivo
        self.campo = campo


def _garantir_pasta_dados():
    os.makedirs(PASTA_DADOS, exist_ok=True)


def _hash_segredo(texto, salt_hex=None):
    """PBKDF2-SHA256 — stdlib, sem dependência externa."""
    if salt_hex is None:
        salt_hex = secrets.token_hex(16)
    salt = bytes.fromhex(salt_hex)
    digest = hashlib.pbkdf2_hmac("sha256", texto.encode("utf-8"), salt, 120_000)
    return salt_hex, digest.hex()


def _verificar_segredo(texto, salt_hex, hash_hex):
    _, candidato = _hash_segredo(texto, salt_hex)
    return secrets.compare_digest(candidato, hash_hex)


def carregar_usuarios():
    _garantir_pasta_dados()
    caminho = ARQUIVO_USUARIOS if os.path.exists(ARQUIVO_USUARIOS) else ARQUIVO_USUARIOS_EMBUTIDO
    if not os.path.exists(caminho):
        return {"usuarios": []}
    try:
        with open(caminho, "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except (OSError, json.JSONDecodeError):
        return {"usuarios": []}
    if not isinstance(dados, dict) or "usuarios" not in dados:
        return {"usuarios": []}
    return dados


def salvar_usuarios(dados):
    _garantir_pasta_dados()
    temporario = ARQUIVO_USUARIOS + ".tmp"
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)
    os.replace(temporario, ARQUIVO_USUARIOS)


def _encontrar_usuario(usuario):
    usuario_norm = " ".join(usuario.split())
    for entrada in carregar_usuarios().get("usuarios", []):
        if entrada.get("usuario", "").casefold() == usuario_norm.casefold():
            return entrada.get("usuario"), entrada
    return None, None


def _normalizar_role(role):
    """Aceita qualquer capitalização; devolve o nome canônico ou None."""
    if not role:
        return None
    chave = role.strip().casefold()
    # "Ordinário" (com acento) e "Ordinario" caem no mesmo canônico
    if chave in {"ordinário", "ordinario"}:
        return "Ordinario"
    for nome in ROLES_VALIDOS:
        if nome.casefold() == chave:
            return nome
    return None


def autenticar(usuario, senha, palavra_chave):
    """Valida só usuario + senha + palavra-chave. Role não entra no login.

    Devolve (usuario_canonico, role) — role fica disponível para telas futuras.
    """
    canonico, dados = _encontrar_usuario(usuario)
    if dados is None:
        raise ErroAutenticacao("User not found.", campo="usuario")
    if not _verificar_segredo(senha, dados["senha_salt"], dados["senha_hash"]):
        raise ErroAutenticacao("Password incorrect.", campo="senha")
    if not _verificar_segredo(
        palavra_chave, dados["palavra_salt"], dados["palavra_hash"]
    ):
        raise ErroAutenticacao("Keyword incorrect.", campo="palavra_chave")
    role = _normalizar_role(dados.get("role")) or "Ordinario"
    return canonico, role


def criar_conta(usuario, senha, palavra_chave, role):
    """Cria conta local. Role é fator secreto (só quem cria a conta define)."""
    usuario_norm = " ".join(usuario.split())
    if not usuario_norm:
        raise ValueError("Usuario vazio.")
    if not senha:
        raise ValueError("Senha vazia.")
    if not palavra_chave.strip():
        raise ValueError("Palavra-chave vazia.")

    role_ok = _normalizar_role(role)
    if role_ok is None:
        raise ValueError(f"Role invalida. Use: {', '.join(ROLES_VALIDOS)}")

    if _encontrar_usuario(usuario_norm)[0] is not None:
        raise ValueError("Usuario ja existe.")

    senha_salt, senha_hash = _hash_segredo(senha)
    palavra_salt, palavra_hash = _hash_segredo(palavra_chave.strip())

    dados = carregar_usuarios()
    dados["usuarios"].append(
        {
            "usuario": usuario_norm,
            "senha_salt": senha_salt,
            "senha_hash": senha_hash,
            "palavra_salt": palavra_salt,
            "palavra_hash": palavra_hash,
            "role": role_ok,
        }
    )
    salvar_usuarios(dados)
    return usuario_norm, role_ok


def _ler_segredo(prompt):
    """getpass no terminal interativo; input simples se stdin for pipe."""
    if sys.stdin.isatty():
        return getpass.getpass(prompt)
    return input(prompt)


def _cli_criar_conta():
    """Wizard no terminal — usuario, senha, palavra-chave e role secreta."""
    print()
    print("=== OMNEA / 19XX.cmd — criar conta ===")
    print(f"arquivo: {ARQUIVO_USUARIOS}")
    print("(nao usa o cadastro do ENTROPIA)")
    print()

    try:
        usuario = input("usuario: ").strip()
        senha = _ler_segredo("senha: ")
        senha2 = _ler_segredo("confirmar senha: ")
        if senha != senha2:
            print("erro: senhas nao conferem.")
            return 1
        palavra = _ler_segredo("palavra-chave: ")
        # Role: fator secreto — digitação oculta; não aparece na tela de login
        role = _ler_segredo("role: ")
        canonico, role_ok = criar_conta(usuario, senha, palavra, role)
    except (EOFError, KeyboardInterrupt):
        print("\ncancelado.")
        return 1
    except ValueError as erro:
        print(f"erro: {erro}")
        return 1

    print()
    print(f"ok — conta criada: {canonico}")
    print("rode: python OMNEA.py")
    return 0


def _cli_listar_contas():
    """Lista só nomes (role omitida de propósito — é secreta)."""
    dados = carregar_usuarios().get("usuarios", [])
    print()
    print("=== OMNEA — contas locais ===")
    if not dados:
        print("(nenhuma conta — python OMNEA.py --criar-conta)")
        return 0
    for entrada in dados:
        print(f"  - {entrada.get('usuario')}")
    print()
    return 0


def carregar_personagens():
    _garantir_pasta_dados()
    if not os.path.exists(ARQUIVO_PERSONAGENS):
        return []
    try:
        with open(ARQUIVO_PERSONAGENS, "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(dados, list):
        return dados
    return dados.get("personagens", []) if isinstance(dados, dict) else []


def salvar_personagens(lista):
    _garantir_pasta_dados()
    temporario = ARQUIVO_PERSONAGENS + ".tmp"
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump({"personagens": lista}, arquivo, ensure_ascii=False, indent=2)
    os.replace(temporario, ARQUIVO_PERSONAGENS)


def _garantir_pasta_fotos():
    os.makedirs(PASTA_FOTOS, exist_ok=True)


def _copiar_foto_personagem(caminho_origem, personagem_id):
    """Copia a imagem escolhida para dados/fotos/<id>.ext e devolve o caminho relativo."""
    if not caminho_origem:
        return ""
    if not os.path.isfile(caminho_origem):
        raise ValueError("Arquivo de imagem não encontrado.")
    extensao = os.path.splitext(caminho_origem)[1].lower()
    if extensao not in EXTENSOES_FOTO:
        raise ValueError("Formato de imagem não suportado.")
    _garantir_pasta_fotos()
    destino = os.path.join(PASTA_FOTOS, f"{personagem_id}{extensao}")
    with open(caminho_origem, "rb") as origem, open(destino, "wb") as saida:
        saida.write(origem.read())
    return os.path.join("fotos", f"{personagem_id}{extensao}").replace("\\", "/")


def caminho_absoluto_foto(foto_relativa):
    if not foto_relativa:
        return ""
    if os.path.isabs(foto_relativa):
        return foto_relativa
    return os.path.join(PASTA_DADOS, foto_relativa.replace("/", os.sep))


def carregar_foto_tk(caminho, tamanho, holder):
    """Carrega e redimensiona foto; guarda PhotoImage em holder._fotos_refs."""
    if not caminho or not os.path.isfile(caminho):
        return None
    try:
        imagem = Image.open(caminho).convert("RGBA")
        imagem = imagem.resize(tamanho, Image.Resampling.LANCZOS)
        foto = ImageTk.PhotoImage(imagem)
    except Exception:
        return None
    if not hasattr(holder, "_fotos_refs"):
        holder._fotos_refs = []
    holder._fotos_refs.append(foto)
    return foto


def criar_personagem(nome, criado_por, idade="", nascimento="", caminho_foto=""):
    nome = " ".join((nome or "").split())
    if not nome:
        raise ValueError("Nome vazio.")
    idade = " ".join((idade or "").split())
    nascimento = " ".join((nascimento or "").split())
    personagem_id = secrets.token_hex(8)
    foto_rel = _copiar_foto_personagem(caminho_foto, personagem_id) if caminho_foto else ""
    lista = carregar_personagens()
    personagem = {
        "id": personagem_id,
        "nome": nome,
        "idade": idade,
        "nascimento": nascimento,
        "foto": foto_rel,
        "criado_por": criado_por,
    }
    lista.append(personagem)
    salvar_personagens(lista)
    return personagem


def remover_personagem(personagem_id):
    """Remove a ficha do JSON e apaga a foto local, se existir."""
    if not personagem_id:
        return False
    lista = carregar_personagens()
    alvo = None
    restantes = []
    for personagem in lista:
        if personagem.get("id") == personagem_id:
            alvo = personagem
        else:
            restantes.append(personagem)
    if alvo is None:
        return False
    salvar_personagens(restantes)
    for chave in ("foto", "imagem"):
        caminho = caminho_absoluto_foto(alvo.get(chave) or "")
        if caminho and os.path.isfile(caminho):
            try:
                os.remove(caminho)
            except OSError:
                pass
            break
    return True


# =============================================================================
# DESIGN TOKENS (mesma linguagem visual do login do ENTROPIA)
# =============================================================================

COR_FUNDO = "#000000"
COR_FUNDO_CAMPO = "#030803"
COR_BORDA = "#1a3a1a"
COR_TEXTO = "#33ff66"          # fósforo terminal
COR_TEXTO_SUAVE = "#1f9a3f"    # verde médio
COR_TEXTO_FRACO = "#145228"    # verde apagado / “transparente”
COR_TEXTO_GHOST = "#0f3d1c"    # hint do comando

# Tema Ordinario (preto / branco)
COR_TEXTO_BRANCO = "#e8e8e8"
COR_TEXTO_BRANCO_SUAVE = "#aaaaaa"
COR_TEXTO_BRANCO_FRACO = "#666666"

COR_DESTAQUE = "#1d681a"
COR_DESTAQUE_HOVER = "#1b942b"
COR_DESTAQUE_PRESSED = "#053a0c"
COR_ACENTO = "#39ff14"         # neon underline / caret
COR_ERRO = "#ff5c5c"
COR_OK = "#5cd6a0"

COMANDO_START = "apt start"

ESP_XS = 4
ESP_SM = 8
ESP_MD = 12
ESP_LG = 16
ESP_XL = 24
ESP_2XL = 32
ESP_3XL = 48

CAMPO_LINHA = {
    "bg": COR_FUNDO,
    "fg": COR_TEXTO,
    "insertbackground": COR_ACENTO,
    "relief": "flat",
    "bd": 0,
    "highlightthickness": 0,
}

ESCALA_FONTE = {
    "xs": 8,
    "sm": 9,
    "md": 10,
    "lg": 11,
    "xl": 13,
    "3xl": 16,
}

# Fontes monoespaçadas mais finas (estilo CRT / terminal).
_CANDIDATAS_PIXEL = (
    "Cascadia Mono",
    "Cascadia Code",
    "Consolas",
    "Lucida Console",
    "Courier New",
    "Terminal",
    "Fixedsys",
    "TkFixedFont",
)

_familias_instaladas = None
_familia_pixel_resolvida = None

LARGURA_JANELA = 480
ALTURA_JANELA = 560
ALTURA_BARRA = 36
COR_BARRA = "#000000"
COR_BARRA_HOVER = "#1a1a1a"
COR_FECHAR_HOVER = "#c42b1c"
COR_MENU_BORDA = "#5a5a5a"       # contorno acinzentado do menu lateral
COR_MENU_FUNDO = "#050505"
LARGURA_MENU_FRACAO = 0.2        # um quinto da tela
DURACAO_GLITCH = random.randint(1600, 2800)

CORES_GLITCH = [COR_ACENTO, COR_DESTAQUE_HOVER, COR_ERRO, COR_OK, COR_TEXTO]

MENSAGENS_BOOT = [
    f"{NOME_SISTEMA} KERNEL BOOTING...",
    "MEMORY ACCESS FAILURE",
    "ERROR: DATA CORRUPTION DETECTED",
    "REBUILDING INTERFACE...",
    "RELOADING DATA STRUCTURE...",
    "INITIALIZING SECURITY PROTOCOL...",
    "SYSTEM FAILED",
    "FAILURE CAUSED BY A̶N̶O̶M̶A̶L̶Y̶",
    "SYSTEM OVERRIDE",
    "RECOVERING...",
    "WARNING: UNKNOWN PROCESS DETECTED",
    "CANNOT READ MEMORY.",
]


def _familias_instaladas_lazy():
    global _familias_instaladas
    if _familias_instaladas is None:
        try:
            _familias_instaladas = {f.casefold() for f in tkfont.families()}
        except Exception:
            _familias_instaladas = set()
    return _familias_instaladas

# Quando eu escrevi isso, apenas Deus e eu sabiamos o que isso era.
# Apenas Deus sabe o que isso é agora.
def _resolver_familia(candidatas):
    instaladas = _familias_instaladas_lazy()
    for nome in candidatas:
        if nome.casefold() in instaladas:
            return nome
    return candidatas[-1]


def fonte(escala="md", titulo=False):
    global _familia_pixel_resolvida
    _ = titulo

    tamanho = ESCALA_FONTE[escala]
    if _familia_pixel_resolvida is None:
        _familia_pixel_resolvida = _resolver_familia(_CANDIDATAS_PIXEL)
    return (_familia_pixel_resolvida, tamanho)


def _texto_underline(comprimento=42):
    """Linha feita de underlines com pequenos buracos — estilo terminal, não régua."""
    partes = []
    restantes = comprimento
    while restantes > 0:
        bloco = min(restantes, random.randint(2, 7))
        partes.append("_" * bloco)
        restantes -= bloco
        if restantes > 1 and random.random() < 0.4:
            partes.append(" ")
            restantes -= 1
    return "".join(partes)


def _pontos_arredondados(x1, y1, x2, y2, raio):
    return [
        x1 + raio, y1,
        x2 - raio, y1,
        x2, y1,
        x2, y1 + raio,
        x2, y2 - raio,
        x2, y2,
        x2 - raio, y2,
        x1 + raio, y2,
        x1, y2,
        x1, y2 - raio,
        x1, y1 + raio,
        x1, y1,
    ]


class Botao(tk.Canvas):
    def __init__(
        self,
        parent,
        texto,
        comando=None,
        padx=ESP_MD,
        pady=ESP_SM,
        raio=0,
        cores=None,
    ):
        self._comando = comando
        self._raio = raio
        self._habilitado = True
        self._sob_mouse = False
        self._pressionado = False
        # cores da role: fundo / hover / pressed / texto / anel
        self._cores = cores or {
            "fundo": COR_DESTAQUE,
            "hover": COR_DESTAQUE_HOVER,
            "pressed": COR_DESTAQUE_PRESSED,
            "texto": COR_TEXTO,
            "anel": COR_ACENTO,
        }

        fonte_botao = fonte("sm")
        metrica = tkfont.Font(font=fonte_botao)
        largura = metrica.measure(texto) + padx * 2
        altura = metrica.metrics("linespace") + pady * 2

        super().__init__(
            parent,
            width=largura,
            height=altura,
            bg=parent.cget("bg"),
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            takefocus=True,
        )

        self._anel = self.create_polygon(
            _pontos_arredondados(1, 1, largura - 1, altura - 1, raio + 1),
            smooth=True,
            fill="",
            outline=self._cores["anel"],
            width=1,
            state="hidden",
        )
        self._corpo = self.create_polygon(
            _pontos_arredondados(2, 2, largura - 2, altura - 2, raio),
            smooth=True,
            fill=self._cores["fundo"],
            outline="",
            width=1,
        )
        self._rotulo = self.create_text(
            largura // 2,
            altura // 2,
            text=texto,
            font=fonte_botao,
            fill=self._cores["texto"],
        )
        self._largura = largura
        self._centro_y = altura // 2

        self.bind("<Configure>", self._ao_redimensionar)
        self.bind("<Enter>", self._ao_entrar)
        self.bind("<Leave>", self._ao_sair)
        self.bind("<ButtonPress-1>", self._ao_pressionar)
        self.bind("<ButtonRelease-1>", self._ao_soltar)
        self.bind("<FocusIn>", lambda e: self.itemconfigure(self._anel, state="normal"))
        self.bind("<FocusOut>", lambda e: self.itemconfigure(self._anel, state="hidden"))
        self.bind("<Return>", self._ao_teclar)
        self.bind("<space>", self._ao_teclar)

    def _ao_redimensionar(self, evento):
        largura, altura = evento.width, evento.height
        if largura <= 1 or altura <= 1:
            return
        self._largura = largura
        self._centro_y = altura // 2
        self.coords(
            self._anel,
            *_pontos_arredondados(1, 1, largura - 1, altura - 1, self._raio + 1),
        )
        self.coords(
            self._corpo,
            *_pontos_arredondados(2, 2, largura - 2, altura - 2, self._raio),
        )
        self._aplicar_estado()

    def _aplicar_estado(self):
        if self._pressionado and self._sob_mouse:
            fundo = self._cores["pressed"]
        elif self._sob_mouse:
            fundo = self._cores["hover"]
        else:
            fundo = self._cores["fundo"]

        self.itemconfigure(self._corpo, fill=fundo)
        deslocamento = 1 if (self._pressionado and self._sob_mouse) else 0
        self.coords(self._rotulo, self._largura // 2, self._centro_y + deslocamento)

    def _ao_entrar(self, _evento):
        self._sob_mouse = True
        self._aplicar_estado()

    def _ao_sair(self, _evento):
        self._sob_mouse = False
        self._aplicar_estado()

    def _ao_pressionar(self, _evento):
        self._pressionado = True
        self.focus_set()
        self._aplicar_estado()

    def _ao_soltar(self, _evento):
        disparar = self._pressionado and self._sob_mouse
        self._pressionado = False
        self._aplicar_estado()
        if disparar and self._comando is not None:
            self._comando()

    def _ao_teclar(self, _evento):
        if self._comando is not None:
            self._comando()
        return "break"


class BotaoBarra(tk.Label):
    def __init__(self, parent, texto, comando, hover=None, hover_fg=None):
        super().__init__(
            parent,
            text=texto,
            width=4,
            bg=COR_BARRA,
            fg=COR_TEXTO_SUAVE,
            font=fonte("sm"),
            cursor="hand2",
        )
        self._comando = comando
        self._hover = hover or COR_BARRA_HOVER
        self._hover_fg = hover_fg or COR_TEXTO
        self._fg = COR_TEXTO_SUAVE

        self.bind("<Enter>", self._ao_entrar)
        self.bind("<Leave>", self._ao_sair)
        self.bind("<Button-1>", self._ao_clicar)

    def _ao_entrar(self, _evento):
        self.configure(bg=self._hover, fg=self._hover_fg)

    def _ao_sair(self, _evento):
        self.configure(bg=COR_BARRA, fg=self._fg)

    def _ao_clicar(self, _evento):
        self._comando()
        return "break"


class BarraTitulo(tk.Frame):
    def __init__(
        self,
        parent,
        janela,
        titulo=None,
        mostrar_logo=False,
        caminho_logo=None,
        cor_titulo=None,
    ):
        super().__init__(parent, bg=COR_BARRA, height=ALTURA_BARRA)
        self.pack_propagate(False)
        self._janela = janela
        self._arrasto_x = 0
        self._arrasto_y = 0
        self._logo_photo = None

        lado_esquerdo = tk.Frame(self, bg=COR_BARRA)
        lado_esquerdo.pack(side="left", fill="y", padx=(ESP_SM, 0))

        arrastaveis = [self, lado_esquerdo]
        logo_path = caminho_logo or ARQUIVO_LOGO_CIA

        if mostrar_logo and os.path.exists(logo_path):
            try:
                logo = Image.open(logo_path).convert("RGBA")
                logo = logo.resize((20, 20), Image.Resampling.LANCZOS)
                self._logo_photo = ImageTk.PhotoImage(logo)
                label_logo = tk.Label(
                    lado_esquerdo,
                    image=self._logo_photo,
                    bg=COR_BARRA,
                    bd=0,
                )
                label_logo.pack(side="left", padx=(0, ESP_SM))
                arrastaveis.append(label_logo)
            except Exception:
                pass

        titulo_lbl = tk.Label(
            lado_esquerdo,
            text=titulo or NOME_APP,
            bg=COR_BARRA,
            fg=cor_titulo or COR_TEXTO_SUAVE,
            font=fonte("xs"),
            anchor="w",
        )
        titulo_lbl.pack(side="left")
        arrastaveis.append(titulo_lbl)

        # Nome da aba atual — centralizado na barra
        self._lbl_aba = tk.Label(
            self,
            text="",
            bg=COR_BARRA,
            fg=cor_titulo or COR_TEXTO_SUAVE,
            font=fonte("xs"),
        )
        self._lbl_aba.place(relx=0.5, rely=0.5, anchor="center")
        arrastaveis.append(self._lbl_aba)

        botoes = tk.Frame(self, bg=COR_BARRA)
        botoes.pack(side="right")

        self._botao_max = BotaoBarra(botoes, "□", janela._alternar_maximizar)
        BotaoBarra(botoes, "×", janela.destroy, hover=COR_FECHAR_HOVER, hover_fg="#ffffff").pack(side="right", fill="y")
        self._botao_max.pack(side="right", fill="y")
        BotaoBarra(botoes, "–", janela._minimizar).pack(side="right", fill="y")

        for widget in arrastaveis:
            widget.bind("<ButtonPress-1>", self._iniciar_arrasto)
            widget.bind("<B1-Motion>", self._arrastar)
            widget.bind("<Double-Button-1>", lambda e: janela._alternar_maximizar())

    def definir_aba(self, nome_aba):
        self._lbl_aba.configure(text=nome_aba or "")

    def definir_restaurar(self, maximizada):
        self._botao_max.configure(text="❐" if maximizada else "□")

    def _iniciar_arrasto(self, evento):
        if self._janela._maximizada:
            self._janela._restaurar()
        self._arrasto_x = evento.x_root - self._janela.winfo_x()
        self._arrasto_y = evento.y_root - self._janela.winfo_y()

    def _arrastar(self, evento):
        if self._janela._maximizada:
            return
        x = evento.x_root - self._arrasto_x
        y = evento.y_root - self._arrasto_y
        self._janela.geometry(f"+{x}+{y}")


def _area_util():
    rect = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)
    return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top


def _mostrar_na_barra_tarefas(janela):
    """overrideredirect esconde o app da barra; este ajuste devolve o ícone."""
    GWL_EXSTYLE = -20
    WS_EX_APPWINDOW = 0x00040000
    WS_EX_TOOLWINDOW = 0x00000080
    hwnd = ctypes.windll.user32.GetParent(janela.winfo_id())
    estilo = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    estilo = (estilo | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW
    ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, estilo)
    janela.wm_withdraw()
    janela.after(10, janela.wm_deiconify)


class TelaLogin(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(NOME_APP)
        self.configure(bg=COR_FUNDO)
        self.geometry(f"{LARGURA_JANELA}x{ALTURA_JANELA}")
        self.overrideredirect(True)
        self.attributes("-alpha", 0.0)

        self._inicio_glitch = int(self.tk.call("clock", "milliseconds"))
        self._login_montado = False
        self._em_transicao = False
        self._maximizada = False
        self._geometria_normal = None

        self._centralizar()
        self.after(20, lambda: _mostrar_na_barra_tarefas(self))

        self.barra = BarraTitulo(self, self)
        self.barra.pack(fill="x", side="top")

        self.corpo = tk.Frame(self, bg=COR_FUNDO)
        self.corpo.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(
            self.corpo,
            width=LARGURA_JANELA,
            height=ALTURA_JANELA - ALTURA_BARRA,
            bg=COR_FUNDO,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)

        self.after(80, self._fade_in)
        _tocar_som_glitch(self.winfo_id())
        self.after(16, self._quadro_glitch)

    def destroy(self):
        _parar_som_glitch()
        super().destroy()

    def _minimizar(self):
        self.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
        ctypes.windll.user32.ShowWindow(hwnd, 6)

    def _alternar_maximizar(self):
        if self._maximizada:
            self._restaurar()
        else:
            self._maximizar()

    def _maximizar(self):
        self._geometria_normal = self.geometry()
        x, y, largura, altura = _area_util()
        self.geometry(f"{largura}x{altura}+{x}+{y}")
        self._maximizada = True
        self.barra.definir_restaurar(True)

    def _restaurar(self):
        if self._geometria_normal:
            self.geometry(self._geometria_normal)
        else:
            self._centralizar()
        self._maximizada = False
        self.barra.definir_restaurar(False)

    def _fade_in(self, alpha=0.0, passo=0.04, intervalo=16):
        if not self.winfo_exists():
            return
        alpha = min(1.0, alpha + passo)
        self.attributes("-alpha", alpha)
        if alpha < 1.0:
            self.after(intervalo, lambda: self._fade_in(alpha, passo, intervalo))

    def _centralizar(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (LARGURA_JANELA // 2)
        y = (self.winfo_screenheight() // 2) - (ALTURA_JANELA // 2)
        self.geometry(f"{LARGURA_JANELA}x{ALTURA_JANELA}+{x}+{y}")

    def _agora(self):
        return int(self.tk.call("clock", "milliseconds"))

    def _intensidade_glitch(self, decorrido):
        """1.0 no pico; cai no fim como se o sistema estivesse se descorrompendo."""
        progresso = min(1.0, decorrido / DURACAO_GLITCH)
        if progresso < 0.55:
            return 1.0
        # últimos ~45%: cai suavemente até quase zero
        t = (progresso - 0.55) / 0.45
        return max(0.05, (1.0 - t) ** 1.6)

    def _quadro_glitch(self):
        if not self.winfo_exists() or self._em_transicao:
            return

        decorrido = self._agora() - self._inicio_glitch
        if decorrido >= DURACAO_GLITCH:
            self._iniciar_transicao_login()
            return

        intensidade = self._intensidade_glitch(decorrido)
        self.canvas.delete("all")
        self.canvas.configure(bg=COR_FUNDO)
        largura = max(self.canvas.winfo_width(), LARGURA_JANELA)
        altura_canvas = max(self.canvas.winfo_height(), ALTURA_JANELA - ALTURA_BARRA)

        # scanlines ficam mais espaçadas conforme a intensidade cai
        passo_scan = 3 if intensidade > 0.5 else (5 if intensidade > 0.2 else 8)
        for y in range(0, altura_canvas, passo_scan):
            self.canvas.create_line(
                0, y, largura, y,
                fill="#050505",
            )

        n_faixas = max(0, int(random.randint(8, 18) * intensidade))
        for _ in range(n_faixas):
            y = random.randint(0, altura_canvas)
            altura = random.randint(1, 4)
            self.canvas.create_rectangle(
                0,
                y,
                largura,
                y + altura,
                fill=random.choice(CORES_GLITCH),
                outline="",
                stipple="gray50",
            )

        n_textos = max(0, int(random.randint(4, 9) * intensidade))
        for _ in range(n_textos):
            x = random.randint(-40, largura - 80)
            y = random.randint(40, max(41, altura_canvas - 40))
            mensagem = random.choice(MENSAGENS_BOOT)
            deslocamento = max(1, int(random.randint(1, 4) * intensidade))
            self.canvas.create_text(
                x + deslocamento,
                y,
                text=mensagem,
                fill=COR_ERRO,
                font=("Consolas", random.randint(9, 13)),
                anchor="w",
            )
            self.canvas.create_text(
                x - deslocamento,
                y,
                text=mensagem,
                fill=COR_ACENTO,
                font=("Consolas", random.randint(9, 13)),
                anchor="w",
            )

        n_blocos = max(0, int(random.randint(3, 7) * intensidade))
        for _ in range(n_blocos):
            x = random.randint(0, max(1, largura - 80))
            y = random.randint(0, max(1, altura_canvas - 8))
            self.canvas.create_rectangle(
                x,
                y,
                min(x + random.randint(24, 160), largura),
                y + random.randint(2, 10),
                fill=random.choice(CORES_GLITCH),
                outline="",
            )

        progresso = min(1.0, decorrido / DURACAO_GLITCH)
        self.canvas.create_rectangle(
            0,
            altura_canvas - 3,
            int(largura * progresso),
            altura_canvas,
            fill=COR_ACENTO,
            outline="",
        )

        # véu preto crescente no fim do boot
        if intensidade < 0.45:
            veu = "gray75" if intensidade > 0.25 else ("gray50" if intensidade > 0.12 else "gray25")
            self.canvas.create_rectangle(
                0, 0, largura, altura_canvas,
                fill=COR_FUNDO,
                outline="",
                stipple=veu,
            )

        intervalo = int(28 + (1.0 - intensidade) * 40)
        self.after(intervalo, self._quadro_glitch)

    def _iniciar_transicao_login(self):
        if self._em_transicao or self._login_montado:
            return
        self._em_transicao = True
        # sem fade de janela: o glitch some no canvas até o preto, login entra seco
        self._escurecer_glitch(passo=0)

    def _escurecer_glitch(self, passo=0, total=14):
        """Glitch rareando + tela escurecendo até preto puro; login aparece de uma vez."""
        if not self.winfo_exists() or not self.canvas.winfo_exists():
            return

        progresso = passo / max(1, total - 1)
        intensidade = max(0.0, 1.0 - progresso) ** 1.4

        self.canvas.delete("all")
        self.canvas.configure(bg=COR_FUNDO)
        largura = max(self.canvas.winfo_width(), LARGURA_JANELA)
        altura_canvas = max(self.canvas.winfo_height(), ALTURA_JANELA - ALTURA_BARRA)

        if intensidade > 0.02:
            for y in range(0, altura_canvas, 4 + int(progresso * 8)):
                self.canvas.create_line(0, y, largura, y, fill="#050505")

            for _ in range(max(0, int(10 * intensidade))):
                y = random.randint(0, altura_canvas)
                self.canvas.create_rectangle(
                    0, y, largura, y + random.randint(1, 3),
                    fill=random.choice(CORES_GLITCH),
                    outline="",
                    stipple="gray50",
                )

            for _ in range(max(0, int(5 * intensidade))):
                x = random.randint(-40, largura - 80)
                y = random.randint(40, max(41, altura_canvas - 40))
                msg = random.choice(MENSAGENS_BOOT)
                self.canvas.create_text(
                    x, y, text=msg, fill=COR_ACENTO,
                    font=("Consolas", 10), anchor="w",
                )

            for _ in range(max(0, int(4 * intensidade))):
                x = random.randint(0, max(1, largura - 80))
                y = random.randint(0, max(1, altura_canvas - 8))
                self.canvas.create_rectangle(
                    x, y,
                    min(x + random.randint(20, 120), largura),
                    y + random.randint(2, 8),
                    fill=random.choice(CORES_GLITCH),
                    outline="",
                )

        # escurecimento progressivo (stipple mais denso → preto sólido)
        if progresso < 0.35:
            stipple = "gray75"
        elif progresso < 0.6:
            stipple = "gray50"
        elif progresso < 0.85:
            stipple = "gray25"
        else:
            stipple = None

        if stipple:
            self.canvas.create_rectangle(
                0, 0, largura, altura_canvas,
                fill=COR_FUNDO, outline="", stipple=stipple,
            )
        else:
            self.canvas.create_rectangle(
                0, 0, largura, altura_canvas,
                fill=COR_FUNDO, outline="",
            )

        if passo + 1 < total:
            self.after(45, lambda: self._escurecer_glitch(passo + 1, total))
            return

        # preto limpo um instante, depois textos do login de uma vez
        _parar_som_glitch()
        self.canvas.delete("all")
        self.canvas.configure(bg=COR_FUNDO)
        self.after(120, self._montar_login)

    def _montar_login(self):
        if self._login_montado:
            return
        self._login_montado = True

        if self.canvas.winfo_exists():
            self.canvas.pack_forget()
            self.canvas.destroy()

        container = tk.Frame(self.corpo, bg=COR_FUNDO)
        container.pack(expand=True, fill="both", padx=ESP_3XL, pady=ESP_2XL)

        tk.Label(
            container,
            text=NOME_APP,
            font=fonte("3xl", titulo=True),
            bg=COR_FUNDO,
            fg=COR_TEXTO,
            anchor="w",
        ).pack(fill="x", pady=(ESP_XL, ESP_XS))

        tk.Label(
            container,
            text=SUBTITULO_APP,
            font=fonte("sm", titulo=True),
            bg=COR_FUNDO,
            fg=COR_TEXTO_SUAVE,
            anchor="w",
        ).pack(fill="x", pady=(0, ESP_XS))

        tk.Label(
            container,
            text=NOME_SISTEMA,
            font=fonte("xs"),
            bg=COR_FUNDO,
            fg=COR_TEXTO_FRACO,
            anchor="w",
        ).pack(fill="x", pady=(0, ESP_2XL))

        self.campo_usuario = self._criar_campo(container, "Username")
        self.campo_senha = self._criar_campo(container, "Password", ocultar=True)
        self.campo_palavra = self._criar_campo(container, "Keyword", ocultar=True)

        self._montar_comando(container)

        self.mensagem = tk.Label(
            container,
            text="",
            font=fonte("xs"),
            bg=COR_FUNDO,
            fg=COR_ERRO,
            anchor="w",
        )
        self.mensagem.pack(fill="x", pady=(ESP_MD, 0))

        self.bind("<Return>", lambda e: self._tentar_login())
        self.campo_usuario.focus_set()

    def _criar_campo(self, parent, nome_campo, ocultar=False):
        tk.Label(
            parent,
            text=nome_campo.lower(),
            font=fonte("xs"),
            bg=COR_FUNDO,
            fg=COR_TEXTO_SUAVE,
            anchor="w",
        ).pack(fill="x", pady=(ESP_MD, 2))

        entrada = tk.Entry(
            parent,
            font=fonte("md"),
            show="*" if ocultar else "",
            **CAMPO_LINHA,
        )
        entrada.pack(fill="x", pady=(0, 0))

        underline = tk.Label(
            parent,
            text=_texto_underline(44),
            font=fonte("sm"),
            bg=COR_FUNDO,
            fg=COR_TEXTO_FRACO,
            anchor="w",
        )
        underline.pack(fill="x")

        entrada.bind("<FocusIn>", lambda e: underline.configure(fg=COR_ACENTO))
        entrada.bind("<FocusOut>", lambda e: underline.configure(fg=COR_TEXTO_FRACO))

        return entrada

    def _montar_comando(self, parent):
        """Prompt de terminal à esquerda: usuário digita 'apt start'."""
        bloco = tk.Frame(parent, bg=COR_FUNDO)
        bloco.pack(anchor="w", fill="x", pady=(ESP_2XL, 0))

        linha_cmd = tk.Frame(bloco, bg=COR_FUNDO)
        linha_cmd.pack(anchor="w")

        tk.Label(
            linha_cmd,
            text=">",
            font=fonte("md"),
            bg=COR_FUNDO,
            fg=COR_TEXTO,
        ).pack(side="left", padx=(0, ESP_SM))

        self.campo_comando = tk.Entry(
            linha_cmd,
            font=fonte("md"),
            width=16,
            **CAMPO_LINHA,
        )
        self.campo_comando.pack(side="left")

        underline = tk.Label(
            bloco,
            text=_texto_underline(22),
            font=fonte("sm"),
            bg=COR_FUNDO,
            fg=COR_TEXTO_FRACO,
            anchor="w",
        )
        underline.pack(anchor="w")

        self.hint_comando = tk.Label(
            bloco,
            text=COMANDO_START,
            font=fonte("sm"),
            bg=COR_FUNDO,
            fg=COR_TEXTO_GHOST,
            anchor="w",
        )
        self.hint_comando.pack(anchor="w", padx=(ESP_LG + ESP_XS, 0))

        self.campo_comando.bind("<FocusIn>", lambda e: underline.configure(fg=COR_ACENTO))
        self.campo_comando.bind("<FocusOut>", lambda e: underline.configure(fg=COR_TEXTO_FRACO))
        self.campo_comando.bind("<KeyRelease>", self._ao_digitar_comando)

    def _ao_digitar_comando(self, _evento=None):
        digitado = self.campo_comando.get().strip().lower()
        if digitado == COMANDO_START:
            self.hint_comando.configure(fg=COR_TEXTO_SUAVE)
        else:
            self.hint_comando.configure(fg=COR_TEXTO_GHOST)

    def _tentar_login(self):
        usuario = " ".join(self.campo_usuario.get().split())
        senha = self.campo_senha.get()
        palavra = self.campo_palavra.get().strip()
        comando = self.campo_comando.get().strip().lower()

        if not usuario or not senha or not palavra:
            self._mostrar_mensagem("> fill all fields.", COR_ERRO)
            return

        if comando != COMANDO_START:
            self._mostrar_mensagem(f'> type "{COMANDO_START}"', COR_ERRO)
            self.campo_comando.focus_set()
            return

        try:
            canonico, role = autenticar(usuario, senha, palavra)
        except ErroAutenticacao as erro:
            self._mostrar_mensagem(f"> {erro.motivo}", COR_ERRO)
            return

        self._usuario_logado = canonico
        self._role_logado = role  # secreto; não mostrado na UI
        self._iniciar_boas_vindas(canonico)

    def _mostrar_mensagem(self, texto, cor):
        self.mensagem.configure(text=texto, fg=cor)
        self.after(
            3000,
            lambda: self.mensagem.winfo_exists() and self.mensagem.configure(text=""),
        )

    def _iniciar_boas_vindas(self, nome_canonico):
        """Trava 1–3s no preto, vai pra tela cheia e mostra Bem-Vindo + nome."""
        if getattr(self, "_em_boas_vindas", False):
            return
        self._em_boas_vindas = True

        # trava interação nos campos
        for campo in (
            getattr(self, "campo_usuario", None),
            getattr(self, "campo_senha", None),
            getattr(self, "campo_palavra", None),
            getattr(self, "campo_comando", None),
        ):
            if campo is not None:
                campo.configure(state="disabled")
        self.unbind("<Return>")

        # limpa a UI e deixa só preto (incluindo a barra)
        for filho in self.winfo_children():
            filho.pack_forget()
            filho.destroy()
        self.configure(bg=COR_FUNDO)
        self.update_idletasks()

        espera_ms = random.randint(1000, 3000)
        self.after(espera_ms, lambda: self._mostrar_tela_bem_vindo(nome_canonico))

    def _entrar_tela_cheia(self):
        self._geometria_normal = self.geometry()
        self._maximizada = True
        try:
            self.attributes("-fullscreen", True)
        except tk.TclError:
            # fallback: cobre a tela inteira
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            self.geometry(f"{sw}x{sh}+0+0")

    def _mostrar_tela_bem_vindo(self, nome_canonico):
        if not self.winfo_exists():
            return

        self._entrar_tela_cheia()
        self.configure(bg=COR_FUNDO)

        centro = tk.Frame(self, bg=COR_FUNDO)
        centro.place(relx=0.5, rely=0.5, anchor="center")

        familia = fonte("3xl")[0]
        self._lbl_bem_vindo = tk.Label(
            centro,
            text="",
            font=(familia, 28),
            bg=COR_FUNDO,
            fg=COR_TEXTO,
        )
        self._lbl_bem_vindo.pack()

        self._lbl_nome_bem_vindo = tk.Label(
            centro,
            text="",
            font=(familia, 14),
            bg=COR_FUNDO,
            fg=COR_TEXTO_SUAVE,
        )
        self._lbl_nome_bem_vindo.pack(pady=(ESP_MD, 0))

        # Digita "Bem-Vindo" + nome em ~3s no total
        texto_titulo = "Bem-Vindo"
        sequencia = [("titulo", c) for c in texto_titulo] + [
            ("nome", c) for c in nome_canonico
        ]
        total = max(1, len(sequencia))
        intervalo = max(20, 3000 // total)
        self._digitar_boas_vindas(sequencia, 0, intervalo)

    def _digitar_boas_vindas(self, sequencia, indice, intervalo):
        if not self.winfo_exists():
            return
        if indice >= len(sequencia):
            self.after(600, self._abrir_tela_por_role)
            return

        alvo, caractere = sequencia[indice]
        if alvo == "titulo":
            self._lbl_bem_vindo.configure(text=self._lbl_bem_vindo.cget("text") + caractere)
        else:
            self._lbl_nome_bem_vindo.configure(
                text=self._lbl_nome_bem_vindo.cget("text") + caractere
            )

        self.after(
            intervalo,
            lambda: self._digitar_boas_vindas(sequencia, indice + 1, intervalo),
        )

    def _sair_tela_cheia(self):
        try:
            self.attributes("-fullscreen", False)
        except tk.TclError:
            pass

    def _abrir_tela_por_role(self):
        if not self.winfo_exists():
            return
        role = getattr(self, "_role_logado", None)
        usuario = getattr(self, "_usuario_logado", "user")

        if role == "Mestre":
            # Mestre: term_cia (verde + logo CIA)
            self._cores_botao = {
                "fundo": COR_DESTAQUE,
                "hover": COR_DESTAQUE_HOVER,
                "pressed": COR_DESTAQUE_PRESSED,
                "texto": COR_TEXTO,
                "anel": COR_ACENTO,
            }
            self._cor_texto_ui = COR_TEXTO
            self._cor_texto_suave_ui = COR_TEXTO_SUAVE
            self._cor_texto_fraco_ui = COR_TEXTO_FRACO
            self._abrir_tela_pos_login(
                titulo=NOME_APP_MESTRE,
                caminho_logo=ARQUIVO_LOGO_CIA,
                cor_titulo=COR_TEXTO_SUAVE,
                cor_menu_texto=COR_TEXTO_FRACO,
            )
        else:
            # Ordinario (padrão): (usuario).acc, preto/branco, logo eye
            self._cores_botao = {
                "fundo": "#e8e8e8",
                "hover": "#ffffff",
                "pressed": "#b0b0b0",
                "texto": "#000000",
                "anel": "#ffffff",
            }
            self._cor_texto_ui = COR_TEXTO_BRANCO
            self._cor_texto_suave_ui = COR_TEXTO_BRANCO_SUAVE
            self._cor_texto_fraco_ui = COR_TEXTO_BRANCO_FRACO
            self._abrir_tela_pos_login(
                titulo=f"{usuario}.acc",
                caminho_logo=ARQUIVO_LOGO_EYE,
                cor_titulo=COR_TEXTO_BRANCO_SUAVE,
                cor_menu_texto=COR_TEXTO_BRANCO_FRACO,
            )

    def _limpar_conteudo(self):
        for filho in self.winfo_children():
            filho.destroy()

    def _abrir_tela_pos_login(
        self,
        titulo,
        caminho_logo,
        cor_titulo,
        cor_menu_texto,
    ):
        """Tela maximizada pós-login (menu lateral) — compartilhada entre roles."""
        self._sair_tela_cheia()
        self._limpar_conteudo()
        self.title(titulo)
        self.configure(bg=COR_FUNDO)

        self.barra = BarraTitulo(
            self,
            self,
            titulo=titulo,
            mostrar_logo=bool(caminho_logo),
            caminho_logo=caminho_logo,
            cor_titulo=cor_titulo,
        )
        self.barra.pack(fill="x", side="top")

        self.corpo = tk.Frame(self, bg=COR_FUNDO)
        self.corpo.pack(fill="both", expand=True)
        self.corpo.bind("<Configure>", self._ao_redimensionar_corpo_menu)

        # Área da aba selecionada (fundo preto; conteúdo vazio por enquanto)
        self._area_aba = tk.Frame(self.corpo, bg=COR_FUNDO)
        self._area_aba.place(x=0, y=0, relwidth=1, relheight=1)

        self._menu_aberto = False
        self._aba_atual = None
        # histórico de rolagens da sessão (sincronizado em tempo real com o servidor)
        self._historico_rolagens = []
        self._ultimo_id_rolagem = 0
        self._ids_rolagens_vistos = set()
        self._servidor_online = None
        self._poll_em_andamento = False
        self._fila_rede = queue.Queue()
        self._cor_menu_texto = cor_menu_texto

        self._btn_menu = tk.Canvas(
            self.corpo,
            width=40,
            height=36,
            bg=COR_FUNDO,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._btn_menu.place(x=ESP_SM, y=ESP_SM)
        self._desenhar_hamburger()
        self._btn_menu.bind("<Button-1>", lambda e: self._abrir_menu_lateral())

        self._painel_menu = tk.Frame(
            self.corpo,
            bg=COR_MENU_FUNDO,
            highlightthickness=1,
            highlightbackground=COR_MENU_BORDA,
            highlightcolor=COR_MENU_BORDA,
        )

        topo_menu = tk.Frame(self._painel_menu, bg=COR_MENU_FUNDO)
        topo_menu.pack(fill="x", padx=ESP_SM, pady=ESP_SM)

        self._btn_fechar_menu = tk.Label(
            topo_menu,
            text="←",
            font=("Segoe UI", 16),
            bg=COR_MENU_FUNDO,
            fg="#ffffff",
            cursor="hand2",
        )
        self._btn_fechar_menu.pack(side="left")
        self._btn_fechar_menu.bind("<Button-1>", lambda e: self._fechar_menu_lateral())

        for nome_aba in ABAS_MENU:
            item = tk.Label(
                self._painel_menu,
                text=nome_aba,
                font=fonte("sm"),
                bg=COR_MENU_FUNDO,
                fg=cor_menu_texto,
                anchor="w",
                cursor="hand2",
                padx=ESP_MD,
                pady=ESP_SM,
            )
            item.pack(fill="x", anchor="w")
            item.bind("<Button-1>", lambda e, n=nome_aba: self._selecionar_aba(n))

        self._maximizar()
        self.barra.definir_restaurar(True)
        # Canvas.lift = tag_raise; usar Misc.lift para empilhar o widget
        self.after(80, lambda: tk.Misc.lift(self._btn_menu))
        self.after(200, self._iniciar_poll_rolagens)

    def _desenhar_hamburger(self):
        c = self._btn_menu
        c.delete("all")
        for y in (10, 17, 24):
            c.create_line(10, y, 30, y, fill="#ffffff", width=2)

    def _ao_redimensionar_corpo_menu(self, _evento=None):
        if not getattr(self, "_menu_aberto", False):
            return
        if not hasattr(self, "_painel_menu") or not self._painel_menu.winfo_exists():
            return
        self._painel_menu.place(
            x=0, y=0, relwidth=LARGURA_MENU_FRACAO, relheight=1.0
        )
        tk.Misc.lift(self._painel_menu)

    def _abrir_menu_lateral(self):
        if self._menu_aberto:
            return
        self.corpo.update_idletasks()
        self._btn_menu.place_forget()
        self._menu_aberto = True
        self._painel_menu.place(
            x=0, y=0, relwidth=LARGURA_MENU_FRACAO, relheight=1.0
        )
        tk.Misc.lift(self._painel_menu)

    def _fechar_menu_lateral(self):
        if not self._menu_aberto:
            return
        self._menu_aberto = False
        self._painel_menu.place_forget()
        self._btn_menu.place(x=ESP_SM, y=ESP_SM)
        tk.Misc.lift(self._btn_menu)

    def _selecionar_aba(self, nome_aba):
        """Fecha o menu e troca o fundo para a aba escolhida."""
        self._aba_atual = nome_aba
        self.barra.definir_aba(nome_aba)
        self._fechar_menu_lateral()

        for filho in self._area_aba.winfo_children():
            filho.destroy()
        self._area_aba.configure(bg=COR_FUNDO)

        if nome_aba == "Fichas":
            self._montar_aba_fichas()
        elif nome_aba == "Rolagem de Dados":
            self._montar_aba_rolagem()

        tk.Misc.lift(self._area_aba)
        tk.Misc.lift(self._btn_menu)

    def _personagens_visiveis(self):
        """Mestre vê todos; demais roles só os próprios."""
        todos = carregar_personagens()
        role = getattr(self, "_role_logado", "")
        usuario = getattr(self, "_usuario_logado", "")
        if role == "Mestre":
            return list(todos)
        alvo = usuario.casefold()
        return [
            p for p in todos
            if str(p.get("criado_por", "")).casefold() == alvo
        ]

    def _montar_aba_fichas(self):
        """Aba Fichas — inspirada no menu Personagens do ENTROPIA."""
        self._fotos_refs = []
        container = tk.Frame(self._area_aba, bg=COR_FUNDO)
        # Empurra um pouco para baixo/direita — o hamburger fica no canto superior esquerdo
        container.pack(
            fill="both",
            expand=True,
            padx=(ESP_3XL + ESP_SM, ESP_2XL),
            pady=(ESP_3XL + ESP_SM, ESP_2XL),
        )

        personagens = self._personagens_visiveis()

        if not personagens:
            # Sem ficha: botão centralizado com cores da role
            container.grid_rowconfigure(0, weight=1)
            container.grid_columnconfigure(0, weight=1)
            centro = tk.Frame(container, bg=COR_FUNDO)
            centro.grid(row=0, column=0)
            Botao(
                centro,
                "Criar Personagem",
                self._abrir_criacao_personagem,
                padx=ESP_XL,
                pady=ESP_MD,
                cores=getattr(self, "_cores_botao", None),
            ).pack()
            return

        # Com fichas: cabeçalho + grade (estilo ENTROPIA)
        cabecalho = tk.Frame(container, bg=COR_FUNDO)
        cabecalho.pack(fill="x", pady=(0, ESP_LG))

        role = getattr(self, "_role_logado", "")
        if role == "Mestre":
            texto_contagem = f"Personagens (visão do Mestre): {len(personagens)}"
        else:
            texto_contagem = f"Personagens: {len(personagens)}"

        tk.Label(
            cabecalho,
            text=texto_contagem,
            font=fonte("xl", titulo=True),
            bg=COR_FUNDO,
            fg=getattr(self, "_cor_texto_ui", COR_TEXTO),
        ).pack(side="left")

        Botao(
            cabecalho,
            "Novo Personagem",
            self._abrir_criacao_personagem,
            padx=ESP_LG,
            cores=getattr(self, "_cores_botao", None),
        ).pack(side="right")

        grade = tk.Frame(container, bg=COR_FUNDO)
        grade.pack(fill="both", expand=True)

        for idx, personagem in enumerate(personagens):
            card = self._criar_card_ficha(grade, personagem)
            card.grid(
                row=idx // 3,
                column=idx % 3,
                sticky="nsew",
                padx=ESP_SM,
                pady=ESP_SM,
            )
        for col in range(3):
            grade.grid_columnconfigure(col, weight=1, uniform="ficha")

    def _criar_card_ficha(self, parent, personagem):
        card = tk.Frame(
            parent,
            bg="#0a0a0a",
            highlightthickness=1,
            highlightbackground=COR_MENU_BORDA,
        )
        inner = tk.Frame(card, bg="#0a0a0a")
        inner.pack(fill="both", expand=True, padx=ESP_MD, pady=ESP_MD)

        topo = tk.Frame(inner, bg="#0a0a0a")
        topo.pack(fill="x")

        btn_x = tk.Label(
            topo,
            text="×",
            font=fonte("md"),
            bg="#0a0a0a",
            fg=getattr(self, "_cor_texto_fraco_ui", COR_TEXTO_FRACO),
            cursor="hand2",
            padx=ESP_XS,
        )
        btn_x.pack(side="right", anchor="n")
        btn_x.bind(
            "<Enter>",
            lambda e: btn_x.configure(fg=COR_ERRO),
        )
        btn_x.bind(
            "<Leave>",
            lambda e: btn_x.configure(
                fg=getattr(self, "_cor_texto_fraco_ui", COR_TEXTO_FRACO)
            ),
        )
        btn_x.bind(
            "<Button-1>",
            lambda e, p=personagem: self._pedir_exclusao_ficha(p),
        )

        foto_frame = tk.Frame(
            topo,
            bg="#111111",
            width=TAMANHO_FOTO_CARD[0],
            height=TAMANHO_FOTO_CARD[1],
            highlightthickness=1,
            highlightbackground=COR_MENU_BORDA,
        )
        foto_frame.pack(side="left")
        foto_frame.pack_propagate(False)

        foto_lbl = tk.Label(foto_frame, bg="#111111", text="")
        foto_lbl.pack(fill="both", expand=True)

        foto_tk = carregar_foto_tk(
            caminho_absoluto_foto(
                personagem.get("foto") or personagem.get("imagem") or ""
            ),
            TAMANHO_FOTO_CARD,
            self,
        )
        if foto_tk is not None:
            foto_lbl.configure(image=foto_tk)
        else:
            foto_lbl.configure(
                text="?",
                font=fonte("lg"),
                fg=getattr(self, "_cor_texto_fraco_ui", COR_TEXTO_FRACO),
            )

        infos = tk.Frame(topo, bg="#0a0a0a")
        infos.pack(side="left", fill="both", expand=True, padx=(ESP_MD, 0))

        tk.Label(
            infos,
            text=personagem.get("nome", "—"),
            font=fonte("lg"),
            bg="#0a0a0a",
            fg=getattr(self, "_cor_texto_ui", COR_TEXTO),
            anchor="w",
        ).pack(fill="x")

        idade = personagem.get("idade") or "—"
        nascimento = personagem.get("nascimento") or "—"
        tk.Label(
            infos,
            text=f"idade {idade}  ·  nasc. {nascimento}",
            font=fonte("xs"),
            bg="#0a0a0a",
            fg=getattr(self, "_cor_texto_suave_ui", COR_TEXTO_SUAVE),
            anchor="w",
        ).pack(fill="x", pady=(ESP_XS, 0))

        tk.Label(
            infos,
            text=f"por {personagem.get('criado_por', '?')}",
            font=fonte("xs"),
            bg="#0a0a0a",
            fg=getattr(self, "_cor_texto_fraco_ui", COR_TEXTO_FRACO),
            anchor="w",
        ).pack(fill="x", pady=(ESP_XS, 0))

        rodape = tk.Frame(inner, bg="#0a0a0a")
        rodape.pack(fill="x", pady=(ESP_MD, 0))
        Botao(
            rodape,
            "Abrir Ficha",
            lambda p=personagem: self._abrir_criacao_personagem(p),
            padx=ESP_MD,
            pady=ESP_XS,
            cores=getattr(self, "_cores_botao", None),
        ).pack(anchor="e")

        return card

    def _pedir_exclusao_ficha(self, personagem):
        """Confirma e apaga a ficha selecionada."""
        from ficha_criacao import dialogo_confirmar

        nome = personagem.get("nome") or "esta ficha"
        if not dialogo_confirmar(
            self,
            "Apagar ficha",
            f"Apagar '{nome}'?\n\nEsta ação não pode ser desfeita.",
            texto_confirmar="Apagar",
        ):
            return
        remover_personagem(personagem.get("id"))
        if self._aba_atual == "Fichas":
            self._selecionar_aba("Fichas")

    def _abrir_criacao_personagem(self, personagem_existente=None):
        """Abre a ficha completa no formato do ENTROPIA (sem Habilidades/Maestrias)."""
        from ficha_criacao import TelaCriacaoPersonagem

        def ao_salvar():
            if self._aba_atual == "Fichas":
                self._selecionar_aba("Fichas")

        TelaCriacaoPersonagem(
            self,
            criado_por=getattr(self, "_usuario_logado", "desconhecido"),
            personagem_existente=personagem_existente,
            on_salvo=ao_salvar,
        )



    # ----- aba Rolagem de Dados (layout do ROLADOR do ENTROPIA) -----

    def _paleta_rolagem(self):
        """Cores da aba Rolagem: estrutura do ENTROPIA, tema da role logada."""
        mestre = getattr(self, "_role_logado", None) == "Mestre"
        return {
            "fundo_painel": "#0a0a0a",
            "fundo_campo": COR_FUNDO_CAMPO if mestre else "#111111",
            "borda": COR_BORDA if mestre else "#2a2a2a",
            "acento": COR_ACENTO if mestre else "#ffffff",
            "texto": getattr(self, "_cor_texto_ui", COR_TEXTO),
            "texto_suave": getattr(self, "_cor_texto_suave_ui", COR_TEXTO_SUAVE),
            "texto_fraco": getattr(self, "_cor_texto_fraco_ui", COR_TEXTO_FRACO),
            "botao": getattr(self, "_cores_botao", None),
            "perigo": {
                "fundo": "#3a0c0c",
                "hover": "#5a1212",
                "pressed": "#2a0808",
                "texto": COR_ERRO,
                "anel": COR_ERRO,
            },
        }

    def _montar_aba_rolagem(self):
        from ficha_criacao import AreaRolavel

        cores = self._paleta_rolagem()
        campo = {
            "bg": cores["fundo_campo"],
            "fg": cores["texto"],
            "insertbackground": cores["acento"],
            "relief": "flat",
            "bd": 0,
            "highlightthickness": 1,
            "highlightbackground": cores["borda"],
            "highlightcolor": cores["acento"],
        }

        conteudo = tk.Frame(self._area_aba, bg=COR_FUNDO)
        # mesmo recuo da aba Fichas: o hambúrguer fica no canto superior esquerdo
        conteudo.pack(
            fill="both",
            expand=True,
            padx=(ESP_3XL + ESP_SM, ESP_2XL),
            pady=(ESP_3XL + ESP_SM, ESP_2XL),
        )

        cab_rol = tk.Frame(conteudo, bg=COR_FUNDO)
        cab_rol.pack(fill="x", pady=(0, ESP_MD))

        tk.Label(
            cab_rol,
            text="ROLAGEM DE DADOS",
            font=fonte("xl", titulo=True),
            bg=COR_FUNDO,
            fg=cores["texto"],
            anchor="w",
        ).pack(side="left")

        self._lbl_status_servidor = tk.Label(
            cab_rol,
            text="",
            font=fonte("xs"),
            bg=COR_FUNDO,
            fg=cores["texto_fraco"],
        )
        self._lbl_status_servidor.pack(side="right", anchor="e")
        self._atualizar_status_servidor()

        # linha de configuração: qtd d lados modificador [Rolar]
        config = tk.Frame(conteudo, bg=COR_FUNDO)
        config.pack(fill="x", pady=(0, ESP_MD))

        tk.Label(
            config, text="qtd", font=fonte("xs"),
            bg=COR_FUNDO, fg=cores["texto_suave"],
        ).pack(side="left", padx=(0, ESP_XS))

        self._ent_qtd_rolagem = tk.Entry(
            config, font=fonte("md"), width=5, justify="center", **campo,
        )
        self._ent_qtd_rolagem.insert(0, "1")
        self._ent_qtd_rolagem.pack(side="left", padx=(0, ESP_SM))

        tk.Label(
            config, text="d", font=fonte("lg"),
            bg=COR_FUNDO, fg=cores["texto_suave"],
        ).pack(side="left", padx=(0, ESP_XS))

        self._ent_lados_rolagem = tk.Entry(
            config, font=fonte("md"), width=5, justify="center", **campo,
        )
        self._ent_lados_rolagem.insert(0, "6")
        self._ent_lados_rolagem.pack(side="left", padx=(0, ESP_LG))

        tk.Label(
            config, text="modificador", font=fonte("xs"),
            bg=COR_FUNDO, fg=cores["texto_suave"],
        ).pack(side="left", padx=(0, ESP_XS))

        self._ent_mod_rolagem = tk.Entry(
            config, font=fonte("md"), width=5, justify="center", **campo,
        )
        self._ent_mod_rolagem.insert(0, "0")
        self._ent_mod_rolagem.pack(side="left", padx=(0, ESP_LG))

        Botao(
            config,
            "Rolar",
            self._rolar_dados_rolagem,
            padx=ESP_XL,
            cores=cores["botao"],
        ).pack(side="left")

        self._lbl_erro_rolagem = tk.Label(
            config, text="", font=fonte("xs"),
            bg=COR_FUNDO, fg=COR_ERRO,
        )
        self._lbl_erro_rolagem.pack(side="left", padx=(ESP_LG, 0))

        for entrada in (self._ent_qtd_rolagem, self._ent_lados_rolagem, self._ent_mod_rolagem):
            entrada.bind("<Return>", lambda e: self._rolar_dados_rolagem())

        # última rolagem em destaque
        painel = tk.Frame(
            conteudo, bg=cores["fundo_painel"],
            highlightthickness=1, highlightbackground=cores["borda"],
        )
        painel.pack(fill="x", pady=(0, ESP_LG))

        tk.Label(
            painel, text="última rolagem", font=fonte("xs"),
            bg=cores["fundo_painel"], fg=cores["texto_fraco"],
        ).pack(anchor="w", padx=ESP_LG, pady=(ESP_MD, 0))

        self._lbl_ultima_rolagem = tk.Label(
            painel, text="", font=fonte("3xl", titulo=True),
            bg=cores["fundo_painel"], fg=cores["texto"],
            anchor="w", justify="left",
        )
        self._lbl_ultima_rolagem.pack(fill="x", padx=ESP_LG, pady=(ESP_XS, ESP_XS))

        self._lbl_detalhe_rolagem = tk.Label(
            painel, text="", font=fonte("xs"),
            bg=cores["fundo_painel"], fg=cores["texto_suave"],
            anchor="w", justify="left",
        )
        self._lbl_detalhe_rolagem.pack(fill="x", padx=ESP_LG, pady=(0, ESP_MD))

        # histórico da sessão
        cab_hist = tk.Frame(conteudo, bg=COR_FUNDO)
        cab_hist.pack(fill="x", pady=(0, ESP_XS))

        tk.Label(
            cab_hist, text="HISTÓRICO (sessão atual)",
            font=fonte("xl", titulo=True),
            bg=COR_FUNDO, fg=cores["texto"],
        ).pack(side="left")

        Botao(
            cab_hist,
            "Limpar",
            self._limpar_historico_rolagens,
            padx=ESP_MD,
            cores=cores["perigo"],
        ).pack(side="right")

        # linhas próprias (e não Listbox) para destacar o total e marcar crítico
        self._area_historico = AreaRolavel(conteudo, bg=cores["fundo_painel"])
        self._area_historico.pack(fill="both", expand=True)

        self._renderizar_rolagem()

    def _rolar_dados_rolagem(self):
        from ficha_criacao import LADOS_MIN, QTD_DADOS_MAX, rolar

        try:
            qtd = int(self._ent_qtd_rolagem.get())
            lados = int(self._ent_lados_rolagem.get())
            mod = int(self._ent_mod_rolagem.get().strip() or "0")
        except ValueError:
            self._mostrar_erro_rolagem("digite números válidos")
            return

        if not (1 <= qtd <= QTD_DADOS_MAX):
            self._mostrar_erro_rolagem(f"qtd deve estar entre 1 e {QTD_DADOS_MAX}")
            return
        if lados < LADOS_MIN:
            self._mostrar_erro_rolagem(
                f"o dado precisa ter ao menos {LADOS_MIN} lados"
            )
            return

        self.registrar_rolagem(rolar(qtd, lados, mod))

    def _atualizar_status_servidor(self):
        rotulo = getattr(self, "_lbl_status_servidor", None)
        if rotulo is None or not rotulo.winfo_exists():
            return
        if self._servidor_online is True:
            rotulo.configure(text="● servidor online", fg=COR_OK)
        elif self._servidor_online is False:
            rotulo.configure(text="● offline (local)", fg=COR_ERRO)
        else:
            rotulo.configure(text="● conectando...", fg=self._paleta_rolagem()["texto_fraco"])

    def _iniciar_poll_rolagens(self):
        """Agenda a sincronização em tempo real com o servidor de rolagens."""
        if not self.winfo_exists():
            return
        self._drenar_fila_rede()
        if not getattr(self, "_poll_em_andamento", False):
            self._poll_em_andamento = True
            desde = getattr(self, "_ultimo_id_rolagem", 0)
            threading.Thread(
                target=self._poll_rolagens_worker,
                args=(desde,),
                daemon=True,
            ).start()
        self.after(INTERVALO_POLL_ROLAGENS_MS, self._iniciar_poll_rolagens)

    def _drenar_fila_rede(self):
        """Processa na thread principal do Tk os eventos vindos das threads HTTP."""
        fila = getattr(self, "_fila_rede", None)
        if fila is None:
            return
        while True:
            try:
                evento = fila.get_nowait()
            except queue.Empty:
                break
            tipo = evento[0]
            if tipo == "poll":
                _, novas, ultimo_id, online = evento
                self._aplicar_rolagens_servidor(novas, ultimo_id, online)
            elif tipo == "envio_ok":
                self._marcar_envio_ok(evento[1])
            elif tipo == "offline":
                self._definir_servidor_offline()

    def _poll_rolagens_worker(self, desde):
        url = f"{obter_url_servidor()}/rolagens?desde={desde}"
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                dados = json.loads(resp.read().decode("utf-8"))
            novas = dados.get("rolagens", []) if isinstance(dados, dict) else []
            ultimo_id = int(dados.get("ultimo_id", desde)) if isinstance(dados, dict) else desde
            online = True
        except Exception:
            novas = []
            ultimo_id = desde
            online = False

        self._fila_rede.put(("poll", novas, ultimo_id, online))

    def _aplicar_rolagens_servidor(self, novas, ultimo_id, online):
        self._poll_em_andamento = False
        if not self.winfo_exists():
            return

        mudou_status = self._servidor_online != online
        self._servidor_online = online
        if mudou_status:
            self._atualizar_status_servidor()

        if not online:
            return

        if ultimo_id > self._ultimo_id_rolagem:
            self._ultimo_id_rolagem = ultimo_id

        mudou_lista = False
        for item in novas:
            srv_id = item.get("id")
            cid = item.get("client_id") or ""
            chave_srv = f"srv:{srv_id}" if srv_id is not None else ""
            chave_cid = f"cid:{cid}" if cid else ""

            if (chave_srv and chave_srv in self._ids_rolagens_vistos) or (
                chave_cid and chave_cid in self._ids_rolagens_vistos
            ):
                if chave_srv:
                    self._ids_rolagens_vistos.add(chave_srv)
                continue

            if chave_srv:
                self._ids_rolagens_vistos.add(chave_srv)
            if chave_cid:
                self._ids_rolagens_vistos.add(chave_cid)

            self._historico_rolagens.insert(0, item)
            mudou_lista = True

        if mudou_lista:
            del self._historico_rolagens[LIMITE_HISTORICO_ROLAGENS:]
            self._renderizar_rolagem()

    def _enviar_rolagem_servidor(self, entrada):
        url = f"{obter_url_servidor()}/rolagens"
        corpo = json.dumps(entrada, ensure_ascii=False).encode("utf-8")
        try:
            req = urllib.request.Request(
                url,
                data=corpo,
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                dados = json.loads(resp.read().decode("utf-8"))
            rol_srv = dados.get("rolagem") if isinstance(dados, dict) else None
            if isinstance(rol_srv, dict) and rol_srv.get("id") is not None:
                self._fila_rede.put(("envio_ok", int(rol_srv["id"])))
        except Exception:
            self._fila_rede.put(("offline",))

    def _marcar_envio_ok(self, srv_id):
        if not self.winfo_exists():
            return
        self._ids_rolagens_vistos.add(f"srv:{srv_id}")
        if srv_id > self._ultimo_id_rolagem:
            self._ultimo_id_rolagem = srv_id
        if self._servidor_online is not True:
            self._servidor_online = True
            self._atualizar_status_servidor()

    def _definir_servidor_offline(self):
        if not self.winfo_exists():
            return
        if self._servidor_online is not False:
            self._servidor_online = False
            self._atualizar_status_servidor()

    def registrar_rolagem(self, entrada, origem=None):
        """Guarda uma rolagem no histórico, atualiza a aba e envia ao servidor.

        Público de propósito: a ficha de personagem chama isto ao rolar o dano
        de uma arma, para que a rolagem apareça aqui com o nome do usuário e da arma.
        """
        registro = dict(entrada)
        registro["usuario"] = getattr(self, "_usuario_logado", "desconhecido")
        registro["client_id"] = uuid.uuid4().hex
        if origem:
            registro["origem"] = origem

        self._ids_rolagens_vistos.add(f"cid:{registro['client_id']}")
        self._historico_rolagens.insert(0, registro)
        del self._historico_rolagens[LIMITE_HISTORICO_ROLAGENS:]

        self._renderizar_rolagem()

        threading.Thread(
            target=self._enviar_rolagem_servidor,
            args=(registro,),
            daemon=True,
        ).start()
        return registro

    def _mostrar_erro_rolagem(self, texto):
        rotulo = self._lbl_erro_rolagem
        rotulo.configure(text=texto)
        self.after(
            3000,
            lambda: rotulo.winfo_exists() and rotulo.configure(text=""),
        )

    def _renderizar_rolagem(self):
        """Repinta o painel e o histórico a partir de self._historico_rolagens."""
        if self._aba_atual != "Rolagem de Dados":
            return
        cores = self._paleta_rolagem()

        if self._historico_rolagens:
            ultima = self._historico_rolagens[0]
            partes = []
            usuario = ultima.get("usuario")
            if usuario:
                partes.append(usuario)
            origem = ultima.get("origem")
            if origem:
                partes.append(origem)
            prefixo = ("  ·  ".join(partes) + "  ·  ") if partes else ""
            self._lbl_ultima_rolagem.configure(
                text=f"{prefixo}{ultima['expressao']}  =  {ultima['total']}"
            )
            detalhes = f"rolagens: {ultima['rolagens']}  |  soma: {ultima.get('soma')}"
            if ultima.get("modificador"):
                detalhes += f"  |  modificador: {ultima['modificador']:+d}"
            self._lbl_detalhe_rolagem.configure(text=detalhes)
        else:
            self._lbl_ultima_rolagem.configure(text="(nenhuma rolagem ainda)")
            self._lbl_detalhe_rolagem.configure(text="")

        conteudo = self._area_historico.conteudo
        for filho in conteudo.winfo_children():
            filho.destroy()

        if not self._historico_rolagens:
            tk.Label(
                conteudo, text="(nenhuma rolagem nesta sessão)",
                font=fonte("xs"), bg=cores["fundo_painel"], fg=cores["texto_fraco"],
                anchor="w",
            ).pack(fill="x", padx=ESP_MD, pady=ESP_MD)
            return

        for entrada in self._historico_rolagens:
            self._linha_historico_rolagem(conteudo, entrada, cores)

    def _linha_historico_rolagem(self, parent, entrada, cores):
        linha = tk.Frame(parent, bg=cores["fundo_painel"])
        linha.pack(fill="x", padx=ESP_MD, pady=1)

        usuario = entrada.get("usuario") or "—"
        tk.Label(
            linha, text=usuario, font=fonte("xs"),
            bg=cores["fundo_painel"], fg=cores["acento"], width=16, anchor="w",
        ).pack(side="left", padx=(0, ESP_SM))

        tk.Label(
            linha, text=entrada["expressao"], font=fonte("xs"),
            bg=cores["fundo_painel"], fg=cores["texto"], width=12, anchor="w",
        ).pack(side="left")

        # rolagens vindas da ficha trazem de quem/de que arma foram
        origem = entrada.get("origem")
        if origem:
            tk.Label(
                linha, text=origem, font=fonte("xs"),
                bg=cores["fundo_painel"], fg=cores["texto_suave"], anchor="w",
            ).pack(side="left", padx=(0, ESP_SM))

        rolagens = entrada.get("rolagens") or []
        tk.Label(
            linha, text=", ".join(str(v) for v in rolagens), font=fonte("xs"),
            bg=cores["fundo_painel"], fg=cores["texto_fraco"], anchor="w",
        ).pack(side="left", fill="x", expand=True)

        # todos os dados no máximo: vale destacar
        lados = entrada.get("lados")
        critico = bool(rolagens) and bool(lados) and all(v == lados for v in rolagens)

        tk.Label(
            linha, text=str(entrada["total"]), font=fonte("md"),
            bg=cores["fundo_painel"],
            fg=cores["acento"] if critico else cores["texto"],
            width=6, anchor="e",
        ).pack(side="right")

    def _limpar_historico_rolagens(self):
        self._historico_rolagens.clear()
        self._renderizar_rolagem()


def main(argv=None):
    parser = argparse.ArgumentParser(description="OMNEA / 19XX.cmd")
    parser.add_argument(
        "--criar-conta",
        action="store_true",
        help="cria conta pelo terminal (usuario, senha, palavra-chave)",
    )
    parser.add_argument(
        "--listar-contas",
        action="store_true",
        help="lista contas locais em dados/usuarios.json",
    )
    args = parser.parse_args(argv)

    if args.criar_conta:
        return _cli_criar_conta()
    if args.listar_contas:
        return _cli_listar_contas()

    TelaLogin().mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
