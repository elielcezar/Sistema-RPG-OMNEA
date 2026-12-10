# -*- coding: utf-8 -*-
"""Tela de criacao/edicao de ficha — formato do ENTROPIA (sem Habilidades/Maestrias)."""
import json
import os
import random
import re
import uuid
from datetime import datetime

import tkinter as tk
from tkinter import filedialog, font as tkfont

from PIL import Image, ImageTk

COR_FUNDO = "#000000"
COR_FUNDO_PAINEL = "#0a0a0a"
COR_FUNDO_CAMPO = "#111111"
COR_FUNDO_ELEVADO = "#161616"
COR_BORDA = "#2a2a2a"
COR_BORDA_FORTE = "#3d3d3d"
COR_TEXTO = "#e8e8e8"
COR_TEXTO_SUAVE = "#888888"
COR_TEXTO_FRACO = "#555555"

COR_DESTAQUE = "#1d681a"
COR_DESTAQUE_HOVER = "#1b942b"
COR_DESTAQUE_PRESSED = "#053a0c"
COR_ACENTO = "#39ff14"
COR_ERRO = "#ff5c5c"
COR_AVISO = "#ffb454"
COR_OK = "#5cd6a0"

COR_VIDA = "#8b0000"
COR_VIDA_FUNDO = "#1a0303"
COR_ENERGIA = "#1e5fbf"
COR_ENERGIA_FUNDO = "#061022"
COR_MEDO = "#6b2aa8"
COR_MEDO_FUNDO = "#140520"
COR_MEDO_ALTO = "#e8e4ef"  # tom esbranquiçado a partir de 75%

# Chrome das janelas flutuantes (ficha / confirmação) — sem barra nativa branca
ALTURA_BARRA_DIALOGO = 32
COR_BARRA_DIALOGO = "#000000"
COR_BARRA_DIALOGO_HOVER = "#1a1a1a"
COR_FECHAR_HOVER = "#c42b1c"
COR_BORDA_JANELA = "#000000"

ESP_XS = 4
ESP_SM = 8
ESP_MD = 12
ESP_LG = 16
ESP_XL = 24
ESP_2XL = 32
ESP_3XL = 48

CAMPO_CAIXA = {
    "bg": COR_FUNDO_CAMPO,
    "fg": COR_TEXTO,
    "insertbackground": COR_ACENTO,
    "relief": "flat",
    "bd": 0,
    "highlightthickness": 1,
    "highlightbackground": COR_BORDA,
    "highlightcolor": COR_ACENTO,
}

CAMPO_LINHA = {
    "bg": COR_FUNDO,
    "fg": COR_TEXTO,
    "insertbackground": COR_ACENTO,
    "relief": "flat",
    "bd": 0,
    "highlightthickness": 0,
}

ESCALA_FONTE = {
    "xs": 9, "sm": 10, "md": 11, "lg": 13, "xl": 16, "2xl": 22, "3xl": 30,
}
_CANDIDATAS_TEXTO = ("Segoe UI", "Inter", "Helvetica Neue", "DejaVu Sans", "Arial")
_CANDIDATAS_TITULO = (
    "Segoe UI Light", "Segoe UI Semilight", "Inter Light",
    "Helvetica Neue UltraLight", "DejaVu Sans", "Arial",
)
_familias_instaladas = None
_familia_texto_resolvida = None
_familia_titulo_resolvida = None

LV_MIN = 1
LV_MAX = 8

VIDA_BASE = 10
VIDA_POR_LV = 5
ENERGIA_BASE = 15
ENERGIA_POR_LV = 10
MEDO_BASE = 10
MEDO_POR_LV = 5

BONUS_VITALIDADE = 10
BONUS_AGILIDADE = 5
BONUS_INTELIGENCIA_EMOCIONAL = 10

MEDO_MAX = MEDO_BASE
MEDO_INICIAL = 0
LIMITE_MEDO_ALTO = 0.75  # barra fica esbranquiçada a partir daqui

ATRIBUTOS_NOMES = [
    "AGILIDADE", "DESTREZA", "FORCA", "INTELIGENCIA",
    "PRESENCA", "VITALIDADE", "SOBREVIVENCIA", "INTELIGENCIA_EMOCIONAL",
]

TIPOS_ARMA = ["Pistola", "Rifle", "Faca", "Granada", "Outro"]
TIPOS_COM_MUNICAO = {"Pistola", "Rifle"}
TIPO_ARMA_PADRAO = "Pistola"
DICA_DANO = "ex: 1d6, 2d6+3 (N dados de M lados)"
TIPOS_ITEM = ["Municao", "Cura", "Consumivel", "Equipamento", "Outro"]
TIPO_ITEM_PADRAO = "Outro"

ROTULOS = {
    "FORCA": "FORÇA",
    "INTELIGENCIA": "INTELIGÊNCIA",
    "PRESENCA": "PRESENÇA",
    "SOBREVIVENCIA": "SOBREVIVÊNCIA",
    "INTELIGENCIA_EMOCIONAL": "INTELIGÊNCIA EMOCIONAL",
    "Granada": "Granada",
    "Municao": "Munição",
    "Consumivel": "Consumível",
}
_CHAVES_POR_ROTULO = {v: k for k, v in ROTULOS.items()}

QTD_DADOS_MAX = 100
LADOS_MIN = 2
_PADRAO_NOTACAO = re.compile(
    r"""^\s*
        (\d*)
        \s*[dD]\s*
        (\d+)
        \s*
        (?:([+-])\s*(\d+))?
        \s*$""",
    re.VERBOSE,
)
_cache_miniaturas = {}


def _familias_instaladas_lazy():
    global _familias_instaladas
    if _familias_instaladas is None:
        try:
            _familias_instaladas = {f.casefold() for f in tkfont.families()}
        except Exception:
            _familias_instaladas = set()
    return _familias_instaladas


def _resolver_familia(candidatas):
    instaladas = _familias_instaladas_lazy()
    for nome in candidatas:
        if nome.casefold() in instaladas:
            return nome
    return candidatas[-1]


def fonte(escala="md", titulo=False):
    global _familia_texto_resolvida, _familia_titulo_resolvida
    tamanho = ESCALA_FONTE[escala]
    if titulo:
        if _familia_titulo_resolvida is None:
            _familia_titulo_resolvida = _resolver_familia(_CANDIDATAS_TITULO)
        return (_familia_titulo_resolvida, tamanho)
    if _familia_texto_resolvida is None:
        _familia_texto_resolvida = _resolver_familia(_CANDIDATAS_TEXTO)
    return (_familia_texto_resolvida, tamanho)


def _pontos_arredondados(x1, y1, x2, y2, raio):
    return [
        x1 + raio, y1, x2 - raio, y1, x2, y1, x2, y1 + raio,
        x2, y2 - raio, x2, y2, x2 - raio, y2, x1 + raio, y2,
        x1, y2, x1, y2 - raio, x1, y1 + raio, x1, y1,
    ]


import sys
PASTA_APP = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)
PASTA_DADOS = os.path.join(PASTA_APP, "dados")
PASTA_FOTOS = os.path.join(PASTA_DADOS, "fotos")
ARQUIVO_PERSONAGENS = os.path.join(PASTA_DADOS, "personagens.json")
EXTENSOES_FOTO = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")


def _garantir_pasta_dados():
    os.makedirs(PASTA_DADOS, exist_ok=True)


def _garantir_pasta_fotos():
    os.makedirs(PASTA_FOTOS, exist_ok=True)


def carregar_personagens_local():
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


def salvar_personagens_local(lista):
    _garantir_pasta_dados()
    temporario = ARQUIVO_PERSONAGENS + ".tmp"
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump({"personagens": lista}, arquivo, ensure_ascii=False, indent=2)
    os.replace(temporario, ARQUIVO_PERSONAGENS)


def copiar_foto_omnea(caminho_origem):
    import secrets

    if not caminho_origem or not os.path.isfile(caminho_origem):
        raise ValueError("Arquivo de imagem não encontrado.")
    extensao = os.path.splitext(caminho_origem)[1].lower()
    if extensao not in EXTENSOES_FOTO:
        raise ValueError("Formato de imagem não suportado.")
    _garantir_pasta_fotos()
    personagem_id = secrets.token_hex(8)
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


def salvar_personagem_omnea(personagem):
    if personagem.get("imagem") and not personagem.get("foto"):
        personagem["foto"] = personagem["imagem"]
    lista = carregar_personagens_local()
    lista.append(personagem)
    salvar_personagens_local(lista)
    return personagem


def atualizar_personagem_omnea(personagem):
    if personagem.get("imagem") and not personagem.get("foto"):
        personagem["foto"] = personagem["imagem"]
    lista = carregar_personagens_local()
    pid = personagem.get("id")
    for i, p in enumerate(lista):
        if p.get("id") == pid:
            lista[i] = personagem
            salvar_personagens_local(lista)
            return True
    return False


def encurtar(texto, limite):
    """Corta o texto com reticencias quando passa de `limite` caracteres.

    tk.Label nao recorta sozinho: ele pede a largura inteira do texto. Num card
    dentro de uma grade de colunas uniformes, um nome longo esticaria a coluna
    — e, como as colunas sao uniformes, todas as outras junto.
    """
    texto = texto or ""
    if len(texto) <= limite:
        return texto
    return texto[: limite - 1].rstrip() + "…"


def botao_icone(parent, texto, comando, variante="perigo", bg_pai=None):
    """Botao quadrado e compacto para icones de uma letra (o x de excluir)."""
    return Botao(
        parent, texto, comando,
        variante=variante, escala="md", raio=4,
        padx=ESP_XS, pady=ESP_XS // 2, largura_min=24, bg_pai=bg_pai,
    )


def botao_stepper(parent, texto, comando, bg_pai=None):
    """Botao de incremento/decremento (- e +) dos atributos e maestrias."""
    return Botao(
        parent, texto, comando,
        variante="secundario", escala="md", raio=4,
        padx=ESP_SM, pady=ESP_XS // 2, largura_min=30, bg_pai=bg_pai,
    )


def botao_seta(parent, direcao, comando, bg_pai=None):
    """Seta de ajuste fino usada nas barras de vida/energia e na municao.

    `direcao` e "esquerda" ou "direita". Na v1.0 estas setas eram Labels com
    cursor de mao mas sem nenhuma reacao visual — pareciam decoracao.
    """
    return Botao(
        parent, "◀" if direcao == "esquerda" else "▶", comando,
        variante="fantasma", escala="md", raio=4,
        padx=ESP_XS, pady=ESP_XS // 2, largura_min=22, bg_pai=bg_pai,
    )


def _abrir_dialogo(parent, titulo, mensagem, tipo, confirmacao=False, **kwargs):
    dialogo = DialogoMensagem(
        parent, titulo, mensagem, tipo=tipo, confirmacao=confirmacao, **kwargs
    )
    parent.wait_window(dialogo)
    return dialogo.resposta


def dialogo_info(parent, titulo, mensagem):
    return _abrir_dialogo(parent, titulo, mensagem, "info")


def dialogo_aviso(parent, titulo, mensagem):
    return _abrir_dialogo(parent, titulo, mensagem, "aviso")


def dialogo_erro(parent, titulo, mensagem):
    return _abrir_dialogo(parent, titulo, mensagem, "erro")


def dialogo_confirmar(parent, titulo, mensagem, texto_confirmar="Confirmar"):
    """Pergunta sim/nao. Devolve True so no confirmar explicito — fechar no X
    ou apertar Esc conta como nao, que e o padrao seguro para exclusoes."""
    return _abrir_dialogo(
        parent, titulo, mensagem, "aviso",
        confirmacao=True, texto_confirmar=texto_confirmar,
    )


def toast(parent, mensagem, cor=COR_OK):
    """Avisa sem interromper. Falha em silencio: um toast que nao aparece nunca
    pode impedir a acao que ele estava anunciando."""
    try:
        Toast(parent, mensagem, cor=cor)
    except tk.TclError:
        pass


def criar_dropdown(parent, chave_atual, chaves, ao_mudar, bg_pai=None, largura=12):
    """Dropdown do tema que exibe rotulos acentuados e devolve a CHAVE.

    O tk.OptionMenu guarda na StringVar exatamente o texto que o usuario viu.
    Sem a volta por chave_de_rotulo(), escolher "Grimório" gravaria essa string
    acentuada no personagens.json e quebraria a leitura das fichas antigas (e o
    conjunto TIPOS_COM_MUNICAO, que casa por chave).

    Devolve um Frame: o indicador nativo do OptionMenu e um bevel cinza que
    destoa do tema, entao ele e desligado e trocado por um "▾" proprio.
    """
    fundo = bg_pai or parent.cget("bg")
    caixa = tk.Frame(parent, bg=fundo)

    variavel = tk.StringVar(value=rotulo(chave_atual))
    menu = tk.OptionMenu(
        caixa, variavel, *[rotulo(c) for c in chaves],
        command=lambda texto: ao_mudar(chave_de_rotulo(texto)),
    )
    menu.configure(
        bg=COR_FUNDO_CAMPO, fg=COR_TEXTO,
        activebackground=COR_DESTAQUE, activeforeground=COR_TEXTO,
        relief="flat", bd=0, font=fonte("xs"),
        highlightthickness=0, indicatoron=False,
        width=largura, anchor="w", padx=ESP_SM, pady=ESP_XS // 2,
    )
    menu["menu"].configure(
        bg=COR_FUNDO_CAMPO, fg=COR_TEXTO,
        activebackground=COR_DESTAQUE, activeforeground=COR_TEXTO,
        bd=0, relief="flat", font=fonte("xs"),
    )
    menu.pack(side="left")

    seta = tk.Label(
        caixa, text="▾", font=fonte("xs"),
        bg=COR_FUNDO_CAMPO, fg=COR_TEXTO_SUAVE,
        padx=ESP_SM, cursor="hand2",
    )
    seta.pack(side="left", fill="y")
    # clicar na seta tem que abrir o menu, senao ela vira decoracao enganosa
    seta.bind("<Button-1>", lambda e: menu.event_generate("<Button-1>"))

    return caixa


def miniatura(caminho, lado):
    """PIL.Image reduzida para caber num quadrado de `lado`, com cache.

    A cada re-render de lista o codigo antigo reabria e redecodificava todo
    JPEG do disco. Com uma dezena de fichas isso travava a troca de abas de
    forma visivel. A chave inclui o mtime, entao trocar a foto invalida sozinho.

    Devolve None (em vez de estourar) quando o arquivo sumiu ou nao e imagem —
    quem chama trata como "sem foto", que ja era o comportamento.
    """
    if not caminho:
        return None
    try:
        chave = (caminho, os.path.getmtime(caminho), lado)
    except OSError:
        return None

    if chave in _cache_miniaturas:
        return _cache_miniaturas[chave]

    try:
        with Image.open(caminho) as imagem:
            imagem.load()
            reduzida = imagem.copy()
        reduzida.thumbnail((lado, lado), Image.LANCZOS)
    except Exception:
        return None

    _cache_miniaturas[chave] = reduzida
    return reduzida


def rotulo(chave):
    """Texto acentuado para exibir. Chaves sem acento passam direto."""
    return ROTULOS.get(chave, chave)


def chave_de_rotulo(texto):
    """Inverso de rotulo(): converte o texto exibido de volta para a chave
    que vai pro JSON. Usado ao ler a selecao de um dropdown."""
    return _CHAVES_POR_ROTULO.get(texto, texto)


# =============================================================================
# MOTOR DE ROLAGEM
# -----------------------------------------------------------------------------
# Vive fora das telas porque duas partes do app rolam dados: a aba Rolador e o
# botao de dano de cada arma na ficha. Antes a logica morava dentro do handler
# do Rolador, entao o `2d6+3` da ficha era texto morto.
# =============================================================================

QTD_DADOS_MAX = 100
LADOS_MIN = 2

_PADRAO_NOTACAO = re.compile(
    r"""^\s*
        (\d*)          # quantidade — vazio significa 1 (ex: "d20")
        \s*[dD]\s*
        (\d+)          # lados
        \s*
        (?:([+-])\s*(\d+))?   # modificador opcional
        \s*$""",
    re.VERBOSE,
)


def interpretar_notacao(texto):
    """"2d6+3" -> (2, 6, 3). Devolve None se a notacao nao for valida."""
    if not texto:
        return None
    casamento = _PADRAO_NOTACAO.match(str(texto))
    if not casamento:
        return None
    qtd_txt, lados_txt, sinal, mod_txt = casamento.groups()
    qtd = int(qtd_txt) if qtd_txt else 1
    lados = int(lados_txt)
    modificador = int(mod_txt) if mod_txt else 0
    if sinal == "-":
        modificador = -modificador
    if not (1 <= qtd <= QTD_DADOS_MAX) or lados < LADOS_MIN:
        return None
    return qtd, lados, modificador


def rolar(qtd, lados, modificador=0):
    """Sorteia os dados e devolve o registro usado pelo historico da sessao."""
    rolagens = [random.randint(1, lados) for _ in range(qtd)]
    soma = sum(rolagens)
    sufixo = f"{modificador:+d}" if modificador else ""
    return {
        "expressao": f"{qtd}d{lados}{sufixo}",
        "rolagens": rolagens,
        "modificador": modificador,
        "total": soma + modificador,
        "lados": lados,
        "soma": soma,
    }


def rolar_notacao(texto):
    """Rola direto de "2d6+3". Devolve None se a notacao for invalida."""
    interpretado = interpretar_notacao(texto)
    if interpretado is None:
        return None
    return rolar(*interpretado)


def calcular_vida_maxima(nivel_lv, vitalidade):
    nivel = LV_MIN if nivel_lv is None else max(LV_MIN, int(nivel_lv))
    return VIDA_BASE + (nivel - LV_MIN) * VIDA_POR_LV + vitalidade * BONUS_VITALIDADE


def calcular_energia_maxima(nivel_lv, agilidade):
    nivel = LV_MIN if nivel_lv is None else max(LV_MIN, int(nivel_lv))
    return ENERGIA_BASE + (nivel - LV_MIN) * ENERGIA_POR_LV + agilidade * BONUS_AGILIDADE


def calcular_medo_maximo(nivel_lv, inteligencia_emocional):
    nivel = LV_MIN if nivel_lv is None else max(LV_MIN, int(nivel_lv))
    return (
        MEDO_BASE
        + (nivel - LV_MIN) * MEDO_POR_LV
        + inteligencia_emocional * BONUS_INTELIGENCIA_EMOCIONAL
    )


# =============================================================================
# COMPONENTES
# =============================================================================


ARQUIVO_ICONE = "logo.ico"

_cache_miniaturas = {}


class Botao(tk.Canvas):
    """Botao arredondado desenhado em Canvas.

    Substitui o padrao da v1.0 — um tk.Label roxo com bind manual de
    <Button-1> e <Enter>/<Leave>, copiado ~20 vezes pelo arquivo. O que se
    ganha ao trocar por um componente de verdade:

      - feedback de clique: o fundo escurece e o texto afunda 1px;
      - foco de teclado: entra na navegacao por Tab e responde a Enter/Espaco.
        Um tk.Label nunca recebeu foco, o que deixava a ficha inteira
        inoperavel sem mouse;
      - estado desabilitado;
      - cantos arredondados, impossiveis num tk.Frame.

    O Canvas herda o bg do pai para que os cantos se dissolvam no fundo em vez
    de deixarem quadradinhos escuros nas quinas.
    """

    _PALETA_ATIVO = {
        "fundo": COR_DESTAQUE,
        "fundo_hover": COR_DESTAQUE_HOVER,
        "fundo_press": COR_DESTAQUE_PRESSED,
        "texto": COR_TEXTO,
        "texto_hover": COR_TEXTO,
        "borda": "",
    }

    VARIANTES = {
        # acao principal: Salvar, Rolar, Novo Personagem, + Adicionar
        "primario": _PALETA_ATIVO,
        # acao secundaria com corpo visivel: steppers, abas inativas
        "secundario": {
            "fundo": COR_FUNDO_CAMPO,
            "fundo_hover": COR_FUNDO_ELEVADO,
            "fundo_press": COR_FUNDO_CAMPO,
            "texto": COR_TEXTO,
            "texto_hover": COR_TEXTO,
            "borda": COR_BORDA,
        },
        # sem corpo ate o hover: Cancelar, Limpar
        "fantasma": {
            "fundo": "",
            "fundo_hover": COR_FUNDO_CAMPO,
            "fundo_press": COR_FUNDO_CAMPO,
            "texto": COR_TEXTO_SUAVE,
            "texto_hover": COR_TEXTO,
            "borda": "",
        },
        # destrutivo: o x de excluir. Fica cinza e acende vermelho no hover.
        "perigo": {
            "fundo": "",
            "fundo_hover": "#2a0b0b",
            "fundo_press": "#1a0303",
            "texto": COR_TEXTO_SUAVE,
            "texto_hover": COR_ERRO,
            "borda": "",
        },
    }

    def __init__(
        self,
        parent,
        texto,
        comando=None,
        variante="primario",
        escala="sm",
        raio=6,
        padx=ESP_MD,
        pady=ESP_SM,
        largura_min=0,
        bg_pai=None,
    ):
        self._paleta_base = self.VARIANTES[variante]
        self._comando = comando
        self._texto = texto
        self._raio = raio

        self._habilitado = True
        self._ativo = False
        self._sob_mouse = False
        self._pressionado = False

        fonte_botao = fonte(escala)
        metrica = tkfont.Font(font=fonte_botao)
        largura = max(largura_min, metrica.measure(texto) + padx * 2)
        altura = metrica.metrics("linespace") + pady * 2

        fundo_pai = bg_pai or parent.cget("bg")
        super().__init__(
            parent,
            width=largura,
            height=altura,
            bg=fundo_pai,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            takefocus=True,
        )

        # o anel de foco fica 1px por fora do corpo e so aparece no Tab
        self._anel = self.create_polygon(
            _pontos_arredondados(1, 1, largura - 1, altura - 1, raio + 1),
            smooth=True, fill="", outline=COR_ACENTO, width=1, state="hidden",
        )
        self._corpo = self.create_polygon(
            _pontos_arredondados(2, 2, largura - 2, altura - 2, raio),
            smooth=True, fill="", outline="", width=1,
        )
        self._rotulo = self.create_text(
            largura // 2, altura // 2,
            text=texto, font=fonte_botao, fill=COR_TEXTO,
        )
        self._largura = largura
        self._centro_y = altura // 2

        self.bind("<Configure>", self._ao_redimensionar)
        self.bind("<Enter>", self._ao_entrar)
        self.bind("<Leave>", self._ao_sair)
        self.bind("<ButtonPress-1>", self._ao_pressionar)
        self.bind("<ButtonRelease-1>", self._ao_soltar)
        self.bind("<FocusIn>", lambda e: self._mostrar_anel(True))
        self.bind("<FocusOut>", lambda e: self._mostrar_anel(False))
        self.bind("<Return>", self._ao_teclar)
        self.bind("<space>", self._ao_teclar)

        self._aplicar_estado()

    # ----- API publica -----

    def definir_ativo(self, ativo):
        """Liga o visual de selecao — usado pelas abas."""
        self._ativo = bool(ativo)
        self._aplicar_estado()

    def definir_habilitado(self, habilitado):
        self._habilitado = bool(habilitado)
        self.configure(cursor="hand2" if self._habilitado else "arrow")
        self._aplicar_estado()

    def definir_texto(self, texto):
        self._texto = texto
        self.itemconfigure(self._rotulo, text=texto)

    # ----- estado visual -----

    @property
    def _paleta(self):
        return self._PALETA_ATIVO if self._ativo else self._paleta_base

    def _ao_redimensionar(self, evento):
        """Redesenha a forma quando o botao e esticado — sem isso, um
        pack(fill="x") alargaria o Canvas e deixaria o corpo arredondado
        pequeno no canto (caso do botao ENTRAR, que ocupa a largura toda)."""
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
        paleta = self._paleta

        if not self._habilitado:
            self.itemconfigure(self._corpo, fill=COR_FUNDO_CAMPO, outline="")
            self.itemconfigure(self._rotulo, fill=COR_TEXTO_FRACO)
            self.coords(self._rotulo, self._largura // 2, self._centro_y)
            return

        if self._pressionado and self._sob_mouse:
            fundo = paleta["fundo_press"]
        elif self._sob_mouse:
            fundo = paleta["fundo_hover"]
        else:
            fundo = paleta["fundo"]

        cor_texto = paleta["texto_hover"] if self._sob_mouse else paleta["texto"]

        self.itemconfigure(self._corpo, fill=fundo, outline=paleta["borda"])
        self.itemconfigure(self._rotulo, fill=cor_texto)

        # afunda 1px no clique — o feedback que faltava na v1.0
        deslocamento = 1 if (self._pressionado and self._sob_mouse) else 0
        self.coords(self._rotulo, self._largura // 2, self._centro_y + deslocamento)

    def _mostrar_anel(self, visivel):
        self.itemconfigure(
            self._anel, state="normal" if visivel and self._habilitado else "hidden"
        )

    # ----- eventos -----

    def _ao_entrar(self, _evento):
        self._sob_mouse = True
        self._aplicar_estado()

    def _ao_sair(self, _evento):
        self._sob_mouse = False
        self._aplicar_estado()

    def _ao_pressionar(self, _evento):
        if not self._habilitado:
            return
        self._pressionado = True
        self.focus_set()
        self._aplicar_estado()

    def _ao_soltar(self, _evento):
        disparar = self._pressionado and self._sob_mouse and self._habilitado
        self._pressionado = False
        self._aplicar_estado()
        if disparar and self._comando is not None:
            self._comando()

    def _ao_teclar(self, _evento):
        if self._habilitado and self._comando is not None:
            self._comando()
        return "break"


def encurtar(texto, limite):
    """Corta o texto com reticencias quando passa de `limite` caracteres.

    tk.Label nao recorta sozinho: ele pede a largura inteira do texto. Num card
    dentro de uma grade de colunas uniformes, um nome longo esticaria a coluna
    — e, como as colunas sao uniformes, todas as outras junto.
    """
    texto = texto or ""
    if len(texto) <= limite:
        return texto
    return texto[: limite - 1].rstrip() + "…"


def botao_icone(parent, texto, comando, variante="perigo", bg_pai=None):
    """Botao quadrado e compacto para icones de uma letra (o x de excluir)."""
    return Botao(
        parent, texto, comando,
        variante=variante, escala="md", raio=4,
        padx=ESP_XS, pady=ESP_XS // 2, largura_min=24, bg_pai=bg_pai,
    )


def botao_stepper(parent, texto, comando, bg_pai=None):
    """Botao de incremento/decremento (- e +) dos atributos e maestrias."""
    return Botao(
        parent, texto, comando,
        variante="secundario", escala="md", raio=4,
        padx=ESP_SM, pady=ESP_XS // 2, largura_min=30, bg_pai=bg_pai,
    )


def botao_seta(parent, direcao, comando, bg_pai=None):
    """Seta de ajuste fino usada nas barras de vida/energia e na municao.

    `direcao` e "esquerda" ou "direita". Na v1.0 estas setas eram Labels com
    cursor de mao mas sem nenhuma reacao visual — pareciam decoracao.
    """
    return Botao(
        parent, "◀" if direcao == "esquerda" else "▶", comando,
        variante="fantasma", escala="md", raio=4,
        padx=ESP_XS, pady=ESP_XS // 2, largura_min=22, bg_pai=bg_pai,
    )


class BarraRolagem(tk.Canvas):
    """Scrollbar vertical fina, desenhada em Canvas.

    tk.Scrollbar usa o tema nativo do Windows e aparecia cinza-claro dentro da
    UI preta — era o elemento mais destoante do app, e em 5 telas ao mesmo
    tempo. ttk.Scrollbar aceitaria cor, mas continua herdando as metricas do
    sistema; desenhar da controle total sobre largura, raio e comportamento.

    Implementa o protocolo que o Canvas espera em `yscrollcommand`: um metodo
    set(inicio, fim) com as fracoes visiveis.
    """

    LARGURA = 10
    _ESPESSURA_POLEGAR = 6
    _POLEGAR_MIN = 28

    def __init__(self, parent, comando_yview, bg_pai=None):
        super().__init__(
            parent,
            width=self.LARGURA,
            highlightthickness=0,
            bd=0,
            bg=bg_pai or parent.cget("bg"),
        )
        self._yview = comando_yview
        self._inicio = 0.0
        self._fim = 1.0
        self._sob_mouse = False
        self._arrastando = False
        self._delta_arraste = 0

        self._polegar = self.create_polygon(
            _pontos_arredondados(0, 0, self._ESPESSURA_POLEGAR, self._POLEGAR_MIN, 3),
            smooth=True, fill=COR_BORDA, outline="",
        )

        self.bind("<Configure>", lambda e: self._redesenhar())
        self.bind("<Enter>", self._ao_entrar)
        self.bind("<Leave>", self._ao_sair)
        self.bind("<ButtonPress-1>", self._ao_pressionar)
        self.bind("<B1-Motion>", self._ao_arrastar)
        self.bind("<ButtonRelease-1>", self._ao_soltar)

    # chamado pelo Canvas rolado
    def set(self, inicio, fim):
        try:
            self._inicio, self._fim = float(inicio), float(fim)
        except (TypeError, ValueError):
            return
        self._redesenhar()

    def _visivel(self):
        """Some quando tudo cabe na tela — scrollbar fantasma incomoda."""
        return not (self._inicio <= 0.0 and self._fim >= 1.0)

    def _geometria_polegar(self):
        altura = self.winfo_height()
        fracao = max(0.0, min(1.0, self._fim - self._inicio))
        alt_polegar = max(self._POLEGAR_MIN, altura * fracao)
        alt_polegar = min(alt_polegar, altura)
        livre = altura - alt_polegar
        topo = livre * (self._inicio / (1.0 - fracao)) if fracao < 1.0 else 0
        return topo, topo + alt_polegar

    def _redesenhar(self):
        if not self._visivel():
            self.itemconfigure(self._polegar, state="hidden")
            return
        self.itemconfigure(self._polegar, state="normal")
        topo, base = self._geometria_polegar()
        x1 = (self.LARGURA - self._ESPESSURA_POLEGAR) // 2
        x2 = x1 + self._ESPESSURA_POLEGAR
        self.coords(
            self._polegar,
            *_pontos_arredondados(x1, topo, x2, base, self._ESPESSURA_POLEGAR // 2),
        )
        realcado = self._sob_mouse or self._arrastando
        self.itemconfigure(
            self._polegar, fill=COR_ACENTO if realcado else COR_BORDA_FORTE
        )

    def _ao_entrar(self, _evento):
        self._sob_mouse = True
        self._redesenhar()

    def _ao_sair(self, _evento):
        self._sob_mouse = False
        self._redesenhar()

    def _mover_para(self, y):
        altura = self.winfo_height()
        fracao_visivel = max(0.0, min(1.0, self._fim - self._inicio))
        alt_polegar = max(self._POLEGAR_MIN, altura * fracao_visivel)
        livre = max(1, altura - alt_polegar)
        self._yview("moveto", max(0.0, min(1.0, y / livre)) * (1.0 - fracao_visivel))

    def _ao_pressionar(self, evento):
        if not self._visivel():
            return
        topo, base = self._geometria_polegar()
        if topo <= evento.y <= base:
            self._arrastando = True
            self._delta_arraste = evento.y - topo
        else:
            # clique na calha: centraliza o polegar no ponto clicado
            self._arrastando = True
            self._delta_arraste = (base - topo) / 2
            self._mover_para(evento.y - self._delta_arraste)
        self._redesenhar()

    def _ao_arrastar(self, evento):
        if self._arrastando:
            self._mover_para(evento.y - self._delta_arraste)

    def _ao_soltar(self, _evento):
        self._arrastando = False
        self._redesenhar()


class AreaRolavel(tk.Frame):
    """Frame com rolagem vertical: Canvas + BarraRolagem + frame interno.

    Encapsula o padrao que estava copiado 5 vezes no arquivo (bestiario,
    inventario, habilidades, maestrias e a aba Personagem da ficha) — canvas,
    scrollbar, ajuste de largura do frame interno e bind da roda do mouse.

    Adicione os widgets em `.conteudo`, nao no proprio AreaRolavel.
    """

    def __init__(self, parent, bg=COR_FUNDO, com_moldura=True):
        super().__init__(
            parent,
            bg=bg,
            highlightthickness=1 if com_moldura else 0,
            highlightbackground=COR_BORDA,
        )
        self._canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self._barra = BarraRolagem(self, self._canvas.yview, bg_pai=bg)
        self._canvas.configure(yscrollcommand=self._barra.set)

        self._barra.pack(side="right", fill="y", padx=(0, ESP_XS // 2), pady=ESP_XS // 2)
        self._canvas.pack(side="left", fill="both", expand=True)

        self.conteudo = tk.Frame(self._canvas, bg=bg)
        self._janela = self._canvas.create_window(
            (0, 0), window=self.conteudo, anchor="nw",
        )

        self._canvas.bind(
            "<Configure>",
            lambda e: self._canvas.itemconfigure(self._janela, width=e.width),
        )
        self.conteudo.bind(
            "<Configure>",
            lambda e: self._canvas.configure(scrollregion=self._canvas.bbox("all")),
        )
        # a roda so vale enquanto o ponteiro esta sobre esta area, senao duas
        # areas rolaveis na mesma tela disputariam o evento
        self._canvas.bind("<Enter>", lambda e: self._canvas.bind_all("<MouseWheel>", self._ao_rolar))
        self._canvas.bind("<Leave>", lambda e: self._canvas.unbind_all("<MouseWheel>"))

    def _ao_rolar(self, evento):
        self._canvas.yview_scroll(int(-1 * (evento.delta / 120)), "units")

    def rolar_para_topo(self):
        self._canvas.yview_moveto(0)


# =============================================================================
# CHROME DE JANELAS (sem barra nativa branca)
# =============================================================================


class BotaoBarraDialogo(tk.Label):
    def __init__(self, parent, texto, comando, hover=None, hover_fg=None):
        super().__init__(
            parent,
            text=texto,
            width=4,
            bg=COR_BARRA_DIALOGO,
            fg=COR_TEXTO_SUAVE,
            font=fonte("sm"),
            cursor="hand2",
        )
        self._comando = comando
        self._hover = hover or COR_BARRA_DIALOGO_HOVER
        self._hover_fg = hover_fg or COR_TEXTO
        self._fg = COR_TEXTO_SUAVE
        self.bind("<Enter>", lambda e: self.configure(bg=self._hover, fg=self._hover_fg))
        self.bind("<Leave>", lambda e: self.configure(bg=COR_BARRA_DIALOGO, fg=self._fg))
        self.bind("<Button-1>", lambda e: self._comando())


class BarraTituloDialogo(tk.Frame):
    """Barra preta arrastável com fechar — substitui a titlebar do Windows."""

    def __init__(self, parent, janela, titulo=""):
        super().__init__(parent, bg=COR_BARRA_DIALOGO, height=ALTURA_BARRA_DIALOGO)
        self.pack_propagate(False)
        self._janela = janela
        self._arrasto_x = 0
        self._arrasto_y = 0

        titulo_lbl = tk.Label(
            self,
            text=titulo,
            bg=COR_BARRA_DIALOGO,
            fg=COR_TEXTO_SUAVE,
            font=fonte("xs"),
            anchor="w",
        )
        titulo_lbl.pack(side="left", padx=ESP_SM)

        BotaoBarraDialogo(
            self, "×", janela.destroy,
            hover=COR_FECHAR_HOVER, hover_fg="#ffffff",
        ).pack(side="right", fill="y")

        for widget in (self, titulo_lbl):
            widget.bind("<ButtonPress-1>", self._iniciar_arrasto)
            widget.bind("<B1-Motion>", self._arrastar)

    def _iniciar_arrasto(self, evento):
        self._arrasto_x = evento.x_root - self._janela.winfo_x()
        self._arrasto_y = evento.y_root - self._janela.winfo_y()

    def _arrastar(self, evento):
        x = evento.x_root - self._arrasto_x
        y = evento.y_root - self._arrasto_y
        self._janela.geometry(f"+{x}+{y}")


def preparar_janela_frameless(janela, titulo):
    """Remove a barra nativa e devolve o frame interno (borda preta de 1px).

    O OMNEA principal também é overrideredirect: no Windows a filha frameless
    some atrás do pai se não for retirada/remapeada com cuidado.
    """
    janela.withdraw()
    janela.overrideredirect(True)
    janela.configure(bg=COR_BORDA_JANELA)

    casca = tk.Frame(janela, bg=COR_FUNDO)
    casca.pack(fill="both", expand=True, padx=1, pady=1)

    barra = BarraTituloDialogo(casca, janela, titulo=titulo)
    barra.pack(fill="x", side="top")

    corpo = tk.Frame(casca, bg=COR_FUNDO)
    corpo.pack(fill="both", expand=True)
    return corpo, barra


def exibir_modal_frameless(janela):
    """Traz a janela frameless para frente do app e captura o input.

    O pai (OMNEA) também é overrideredirect/maximizado: sem -topmost a filha
    fica atrás, o grab trava o pai e a UI parece morta.
    """
    janela.update_idletasks()
    janela.deiconify()
    try:
        janela.attributes("-topmost", True)
    except tk.TclError:
        pass
    janela.lift()
    janela.focus_force()
    janela.grab_set()


class DialogoMensagem(tk.Toplevel):
    """Aviso / confirmacao no tema do app (chrome preto, sem titlebar branca)."""

    LARGURA = 460

    ESTILOS = {
        "info": (COR_ACENTO, "OK"),
        "ok": (COR_OK, "OK"),
        "aviso": (COR_AVISO, "OK"),
        "erro": (COR_ERRO, "OK"),
    }

    def __init__(self, master, titulo, mensagem, tipo="info", confirmacao=False,
                 texto_confirmar="Confirmar", texto_cancelar="Cancelar"):
        super().__init__(master)
        self.resposta = False

        cor, texto_ok = self.ESTILOS.get(tipo, self.ESTILOS["info"])

        self.title(titulo)
        self.resizable(False, False)

        raiz, _barra = preparar_janela_frameless(self, titulo)

        moldura = tk.Frame(
            raiz, bg=COR_FUNDO,
            highlightthickness=1, highlightbackground=cor,
        )
        moldura.pack(fill="both", expand=True, padx=ESP_MD, pady=ESP_MD)

        corpo = tk.Frame(moldura, bg=COR_FUNDO)
        corpo.pack(fill="both", expand=True, padx=ESP_XL, pady=ESP_XL)

        tk.Label(
            corpo, text=titulo, font=fonte("xl", titulo=True),
            bg=COR_FUNDO, fg=cor, anchor="w", justify="left",
            wraplength=self.LARGURA - ESP_XL * 2 - ESP_MD * 2,
        ).pack(fill="x")

        tk.Label(
            corpo, text=mensagem, font=fonte("sm"),
            bg=COR_FUNDO, fg=COR_TEXTO, anchor="w", justify="left",
            wraplength=self.LARGURA - ESP_XL * 2 - ESP_MD * 2,
        ).pack(fill="x", pady=(ESP_MD, ESP_XL))

        rodape = tk.Frame(corpo, bg=COR_FUNDO)
        rodape.pack(fill="x")

        if confirmacao:
            Botao(
                rodape, texto_cancelar, self._cancelar, variante="fantasma",
            ).pack(side="right", padx=(0, ESP_SM))
            botao_ok = Botao(
                rodape, texto_confirmar, self._confirmar,
                variante="primario", padx=ESP_XL,
            )
        else:
            botao_ok = Botao(
                rodape, texto_ok, self._confirmar,
                variante="primario", padx=ESP_XL,
            )
        botao_ok.pack(side="right")

        self.bind("<Return>", lambda e: self._confirmar())
        self.bind("<Escape>", lambda e: self._cancelar())
        self.protocol("WM_DELETE_WINDOW", self._cancelar)

        self._centralizar_em(master)
        exibir_modal_frameless(self)
        botao_ok.focus_set()

    def _centralizar_em(self, master):
        self.update_idletasks()
        largura = self.LARGURA
        altura = self.winfo_reqheight()
        self.geometry(f"{largura}x{altura}")
        try:
            x = master.winfo_rootx() + (master.winfo_width() // 2) - largura // 2
            y = master.winfo_rooty() + (master.winfo_height() // 2) - altura // 2
        except tk.TclError:
            x = (self.winfo_screenwidth() - largura) // 2
            y = (self.winfo_screenheight() - altura) // 2
        self.geometry(f"{largura}x{altura}+{max(0, x)}+{max(0, y)}")

    def _confirmar(self):
        self.resposta = True
        self.destroy()

    def _cancelar(self):
        self.resposta = False
        self.destroy()


def _abrir_dialogo(parent, titulo, mensagem, tipo, confirmacao=False, **kwargs):
    dialogo = DialogoMensagem(
        parent, titulo, mensagem, tipo=tipo, confirmacao=confirmacao, **kwargs
    )
    parent.wait_window(dialogo)
    return dialogo.resposta


def dialogo_info(parent, titulo, mensagem):
    return _abrir_dialogo(parent, titulo, mensagem, "info")


def dialogo_aviso(parent, titulo, mensagem):
    return _abrir_dialogo(parent, titulo, mensagem, "aviso")


def dialogo_erro(parent, titulo, mensagem):
    return _abrir_dialogo(parent, titulo, mensagem, "erro")


def dialogo_confirmar(parent, titulo, mensagem, texto_confirmar="Confirmar"):
    """Pergunta sim/nao. Devolve True so no confirmar explicito — fechar no X
    ou apertar Esc conta como nao, que e o padrao seguro para exclusoes."""
    return _abrir_dialogo(
        parent, titulo, mensagem, "aviso",
        confirmacao=True, texto_confirmar=texto_confirmar,
    )


class Toast(tk.Toplevel):
    """Confirmacao passageira no canto inferior direito da janela.

    Para o caso "Personagem salvo": um messagebox ali obriga o jogador a parar
    o que esta fazendo e clicar OK so pra saber que deu certo. O toast informa
    e sai sozinho.
    """

    DURACAO_MS = 2200
    PASSOS_SAIDA = 12

    def __init__(self, master, mensagem, cor=COR_OK):
        super().__init__(master)
        self.overrideredirect(True)  # sem barra de titulo
        self.configure(bg=COR_BORDA_JANELA)
        try:
            self.attributes("-alpha", 0.0)
        except tk.TclError:
            pass

        casca = tk.Frame(self, bg=cor)
        casca.pack(fill="both", expand=True, padx=1, pady=1)
        corpo = tk.Frame(casca, bg=COR_FUNDO_PAINEL)
        # 2px de borda colorida a esquerda, no lugar de um icone
        corpo.pack(fill="both", expand=True, padx=(3, 1), pady=1)

        tk.Label(
            corpo, text=mensagem, font=fonte("sm"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO,
            padx=ESP_LG, pady=ESP_MD,
        ).pack()

        self.update_idletasks()
        self._posicionar(master)
        self._surgir()
        self.after(self.DURACAO_MS, self._sumir)

    def _posicionar(self, master):
        largura = self.winfo_reqwidth()
        altura = self.winfo_reqheight()
        try:
            x = master.winfo_rootx() + master.winfo_width() - largura - ESP_XL
            y = master.winfo_rooty() + master.winfo_height() - altura - ESP_XL
        except tk.TclError:
            x = self.winfo_screenwidth() - largura - ESP_XL
            y = self.winfo_screenheight() - altura - ESP_3XL
        self.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _surgir(self, alpha=0.0):
        if not self.winfo_exists():
            return
        alpha = min(1.0, alpha + 0.15)
        try:
            self.attributes("-alpha", alpha)
        except tk.TclError:
            return
        if alpha < 1.0:
            self.after(16, lambda: self._surgir(alpha))

    def _sumir(self, passo=0):
        if not self.winfo_exists():
            return
        passo += 1
        try:
            self.attributes("-alpha", max(0.0, 1.0 - passo / self.PASSOS_SAIDA))
        except tk.TclError:
            return
        if passo < self.PASSOS_SAIDA:
            self.after(16, lambda: self._sumir(passo))
        else:
            self.destroy()


def toast(parent, mensagem, cor=COR_OK):
    """Avisa sem interromper. Falha em silencio: um toast que nao aparece nunca
    pode impedir a acao que ele estava anunciando."""
    try:
        Toast(parent, mensagem, cor=cor)
    except tk.TclError:
        pass


def criar_dropdown(parent, chave_atual, chaves, ao_mudar, bg_pai=None, largura=12):
    """Dropdown do tema que exibe rotulos acentuados e devolve a CHAVE.

    O tk.OptionMenu guarda na StringVar exatamente o texto que o usuario viu.
    Sem a volta por chave_de_rotulo(), escolher "Grimório" gravaria essa string
    acentuada no personagens.json e quebraria a leitura das fichas antigas (e o
    conjunto TIPOS_COM_MUNICAO, que casa por chave).

    Devolve um Frame: o indicador nativo do OptionMenu e um bevel cinza que
    destoa do tema, entao ele e desligado e trocado por um "▾" proprio.
    """
    fundo = bg_pai or parent.cget("bg")
    caixa = tk.Frame(parent, bg=fundo)

    variavel = tk.StringVar(value=rotulo(chave_atual))
    menu = tk.OptionMenu(
        caixa, variavel, *[rotulo(c) for c in chaves],
        command=lambda texto: ao_mudar(chave_de_rotulo(texto)),
    )
    menu.configure(
        bg=COR_FUNDO_CAMPO, fg=COR_TEXTO,
        activebackground=COR_DESTAQUE, activeforeground=COR_TEXTO,
        relief="flat", bd=0, font=fonte("xs"),
        highlightthickness=0, indicatoron=False,
        width=largura, anchor="w", padx=ESP_SM, pady=ESP_XS // 2,
    )
    menu["menu"].configure(
        bg=COR_FUNDO_CAMPO, fg=COR_TEXTO,
        activebackground=COR_DESTAQUE, activeforeground=COR_TEXTO,
        bd=0, relief="flat", font=fonte("xs"),
    )
    menu.pack(side="left")

    seta = tk.Label(
        caixa, text="▾", font=fonte("xs"),
        bg=COR_FUNDO_CAMPO, fg=COR_TEXTO_SUAVE,
        padx=ESP_SM, cursor="hand2",
    )
    seta.pack(side="left", fill="y")
    # clicar na seta tem que abrir o menu, senao ela vira decoracao enganosa
    seta.bind("<Button-1>", lambda e: menu.event_generate("<Button-1>"))

    return caixa


class TelaCriacaoPersonagem(tk.Toplevel):
    TAMANHO_IMAGEM = 150
    LARGURA = 880
    ALTURA = 720
    LARGURA_MIN = 720
    ALTURA_MIN = 520

    def __init__(self, master, criado_por, personagem_existente=None, on_salvo=None):
        super().__init__(master)
        self.criado_por = criado_por
        self.existente = personagem_existente
        self.modo_edicao = personagem_existente is not None
        self.on_salvo = on_salvo

        self.imagem_origem = None
        self.imagem_path_salvo = ""
        self.imagem_tk = None
        self.nivel_lc = LV_MIN
        self.botoes_lc = []

        self.atributos = {nome: 0 for nome in ATRIBUTOS_NOMES}
        self.labels_atributos = {}

        self.armamentos = []
        self.itens = []
        self.aba_atual = "personagem"
        self.botoes_aba = {}
        self.frames_aba = {}

        self.vida_maxima = calcular_vida_maxima(self.nivel_lc, 0)
        self.vida_atual = self.vida_maxima
        self.energia_maxima = calcular_energia_maxima(self.nivel_lc, 0)
        self.energia_atual = self.energia_maxima
        self.medo = MEDO_INICIAL
        self.medo_maxima = calcular_medo_maximo(self.nivel_lc, 0)

        titulo_janela = "Editar Personagem" if self.modo_edicao else "Criar Personagem"
        self.title(titulo_janela)
        # a ficha era resizable(False, False) em 828x680: num notebook de 768px
        # de altura o rodape com Salvar/Cancelar ficava fora da tela. O conteudo
        # ja rola por dentro, entao redimensionar e seguro.
        self.resizable(True, True)
        self.minsize(self.LARGURA_MIN, self.ALTURA_MIN)

        self._raiz, self._barra_titulo = preparar_janela_frameless(self, titulo_janela)
        self._montar_interface()
        self._registrar_atalhos()

        if self.modo_edicao:
            self._preencher_com_existente()

        self._centralizar()
        exibir_modal_frameless(self)

    def _centralizar(self):
        """Encaixa a janela na tela: em telas baixas usa a altura disponivel
        em vez de estourar pra fora do monitor."""
        self.update_idletasks()
        largura = min(self.LARGURA, self.winfo_screenwidth() - ESP_2XL)
        altura = min(self.ALTURA, self.winfo_screenheight() - ESP_3XL * 2)
        x = (self.winfo_screenwidth() // 2) - (largura // 2)
        y = max(0, (self.winfo_screenheight() // 2) - (altura // 2))
        self.geometry(f"{largura}x{altura}+{x}+{y}")

    def _registrar_atalhos(self):
        # Ctrl+S salva, Esc fecha — a ficha so era operavel por mouse
        self.bind("<Control-s>", lambda e: self._salvar())
        self.bind("<Control-S>", lambda e: self._salvar())
        self.bind("<Escape>", lambda e: self.destroy())

    def _montar_interface(self):
        container = tk.Frame(self._raiz, bg=COR_FUNDO)
        container.pack(expand=True, fill="both", padx=ESP_XL, pady=ESP_MD)

        tk.Label(
            container,
            text="Editar Personagem" if self.modo_edicao else "Novo Personagem",
            font=fonte("xl", titulo=True),
            bg=COR_FUNDO,
            fg=COR_TEXTO,
        ).pack(anchor="w", pady=(0, 6))

        self._montar_abas(container)

        corpo_abas = tk.Frame(container, bg=COR_FUNDO)
        corpo_abas.pack(fill="both", expand=True, pady=(8, 0))

        self.frames_aba["personagem"] = tk.Frame(corpo_abas, bg=COR_FUNDO)
        self.frames_aba["inventario"] = tk.Frame(corpo_abas, bg=COR_FUNDO)

        self._montar_aba_personagem(self.frames_aba["personagem"])
        self._montar_aba_inventario(self.frames_aba["inventario"])

        self._montar_rodape(container)
        self._trocar_aba("personagem")

    def _montar_abas(self, parent):
        barra = tk.Frame(parent, bg=COR_FUNDO)
        barra.pack(fill="x")

        for chave, texto in (
            ("personagem", "Personagem"),
            ("inventario", "Inventário"),
        ):
            botao = Botao(
                barra, texto, lambda c=chave: self._trocar_aba(c),
                variante="secundario", escala="sm",
                padx=ESP_LG, pady=ESP_XS + 1, raio=5,
            )
            botao.pack(side="left", padx=(0, ESP_XS))
            self.botoes_aba[chave] = botao

        sublinha = tk.Frame(parent, bg=COR_BORDA, height=1)
        sublinha.pack(fill="x", pady=(ESP_XS, 0))

    def _trocar_aba(self, chave):
        self.aba_atual = chave
        for nome, botao in self.botoes_aba.items():
            botao.definir_ativo(nome == chave)
        for nome, frame in self.frames_aba.items():
            if nome == chave:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

    def _montar_aba_personagem(self, parent):
        area = AreaRolavel(parent, com_moldura=False)
        area.pack(fill="both", expand=True)
        conteudo = area.conteudo

        topo = tk.Frame(conteudo, bg=COR_FUNDO)
        topo.pack(fill="x")

        coluna_esq = tk.Frame(topo, bg=COR_FUNDO)
        coluna_esq.pack(side="left", padx=(0, ESP_XL), anchor="n")

        coluna_dir = tk.Frame(topo, bg=COR_FUNDO)
        coluna_dir.pack(side="left", fill="both", expand=True, anchor="n")

        self._montar_imagem(coluna_esq)
        self._montar_campos(coluna_dir)

        self._montar_barras(conteudo)
        self._montar_atributos(conteudo)
        self._montar_descricao(conteudo)

    def _montar_descricao(self, parent):
        secao = tk.Frame(parent, bg=COR_FUNDO)
        secao.pack(fill="x", pady=(ESP_LG, 0))

        tk.Label(
            secao, text="DESCRIÇÃO / HISTÓRIA", font=fonte("xl", titulo=True),
            bg=COR_FUNDO, fg=COR_TEXTO, anchor="w",
        ).pack(fill="x", pady=(0, 4))

        self.text_descricao = tk.Text(
            secao, height=8,
            bg=COR_FUNDO_CAMPO, fg=COR_TEXTO,
            insertbackground=COR_ACENTO,
            relief="flat", bd=0, padx=ESP_MD, pady=ESP_SM,
            font=fonte("sm"), wrap="word",
            highlightthickness=1, highlightbackground=COR_BORDA,
            highlightcolor=COR_ACENTO,
        )
        self.text_descricao.pack(fill="x")

    # ----- imagem -----

    def _montar_imagem(self, parent):
        self.quadro_imagem = tk.Frame(
            parent,
            bg=COR_FUNDO_CAMPO,
            width=self.TAMANHO_IMAGEM,
            height=self.TAMANHO_IMAGEM,
            highlightthickness=1,
            highlightbackground=COR_BORDA,
        )
        self.quadro_imagem.pack()
        self.quadro_imagem.pack_propagate(False)

        self.label_imagem = tk.Label(
            self.quadro_imagem,
            text="clique para\nescolher imagem",
            font=fonte("xs"),
            bg=COR_FUNDO_CAMPO,
            fg=COR_TEXTO_SUAVE,
            cursor="hand2",
        )
        self.label_imagem.pack(expand=True, fill="both")
        self.label_imagem.bind("<Button-1>", lambda e: self._escolher_imagem())

        tk.Label(
            parent,
            text="imagem do personagem",
            font=fonte("xs"),
            bg=COR_FUNDO,
            fg=COR_TEXTO_FRACO,
        ).pack(pady=(4, 0))

    def _escolher_imagem(self):
        caminho = filedialog.askopenfilename(
            parent=self,
            title="Escolher imagem",
            filetypes=[
                ("Imagens", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"),
                ("Todos os arquivos", "*.*"),
            ],
        )
        if not caminho:
            return
        reduzida = miniatura(caminho, self.TAMANHO_IMAGEM)
        if reduzida is None:
            dialogo_erro(
                self, "Erro na imagem",
                "Não foi possível ler esse arquivo como imagem.\n\n"
                "Formatos aceitos: PNG, JPG, GIF, BMP e WebP.",
            )
            return
        self.imagem_tk = ImageTk.PhotoImage(reduzida)
        self.label_imagem.configure(image=self.imagem_tk, text="")
        self.imagem_origem = caminho

    # ----- campos -----

    def _montar_campos(self, parent):
        self.campo_nome = self._criar_campo_texto(parent, "nome")
        self.campo_idade = self._criar_campo_texto(parent, "idade")

        self.campos_nasc = self._criar_campo_data(parent, "nascimento")

        self._montar_lc(parent)

    def _criar_campo_texto(self, parent, rotulo):
        tk.Label(
            parent, text=rotulo, font=fonte("xs"),
            bg=COR_FUNDO, fg=COR_TEXTO_SUAVE, anchor="w",
        ).pack(fill="x", pady=(4, 1))

        entrada = tk.Entry(
            parent, font=fonte("md"),
            **CAMPO_LINHA,
        )
        entrada.pack(fill="x")

        linha = tk.Frame(parent, bg=COR_BORDA, height=1)
        linha.pack(fill="x")
        entrada.bind("<FocusIn>", lambda e: linha.configure(bg=COR_DESTAQUE))
        entrada.bind("<FocusOut>", lambda e: linha.configure(bg=COR_BORDA))
        return entrada

    # (placeholder, quantidade de digitos) de cada parte da data.
    # O ano aceita 4 digitos; datas antigas gravadas com 2 ("98") continuam
    # validas e sao exibidas como estao.
    PARTES_DATA = (("DD", 2), ("MM", 2), ("AAAA", 4))

    def _criar_campo_data(self, parent, nome_campo):
        tk.Label(
            parent, text=nome_campo, font=fonte("xs"),
            bg=COR_FUNDO, fg=COR_TEXTO_SUAVE, anchor="w",
        ).pack(fill="x", pady=(ESP_XS, 1))

        linha_campos = tk.Frame(parent, bg=COR_FUNDO)
        linha_campos.pack(fill="x")

        partes = []
        for i, (placeholder, digitos) in enumerate(self.PARTES_DATA):
            entrada = tk.Entry(
                linha_campos, font=fonte("md"), width=digitos + 1,
                **CAMPO_LINHA,
                justify="center",
            )
            entrada.insert(0, placeholder)
            entrada.configure(fg=COR_TEXTO_FRACO)

            # validacao por tecla: so digitos e so ate `digitos` deles.
            # Registrada DEPOIS do insert do placeholder porque o Tk desliga a
            # validacao de vez se ela reprovar uma alteracao feita por codigo.
            validador = self.register(
                lambda texto, ph=placeholder, n=digitos:
                    self._validar_parte_data(texto, ph, n)
            )
            entrada.configure(validate="key", validatecommand=(validador, "%P"))

            entrada.bind(
                "<FocusIn>",
                lambda e, ent=entrada, ph=placeholder:
                    self._limpar_placeholder(ent, ph),
            )
            entrada.bind(
                "<FocusOut>",
                lambda e, ent=entrada, ph=placeholder:
                    self._restaurar_placeholder(ent, ph),
            )
            # ao completar os digitos, pula pro proximo campo
            if i < len(self.PARTES_DATA) - 1:
                entrada.bind(
                    "<KeyRelease>",
                    lambda e, idx=i, n=digitos, ps=partes:
                        self._avancar_parte_data(e, idx, n, ps),
                )
            entrada.pack(side="left", padx=(0, ESP_XS))
            partes.append(entrada)
            if i < len(self.PARTES_DATA) - 1:
                tk.Label(
                    linha_campos, text="/", font=fonte("md"),
                    bg=COR_FUNDO, fg=COR_TEXTO_SUAVE,
                ).pack(side="left", padx=(0, ESP_XS))

        sublinha = tk.Frame(parent, bg=COR_BORDA, height=1)
        sublinha.pack(fill="x", pady=(2, 0))
        return partes

    @staticmethod
    def _validar_parte_data(texto, placeholder, digitos):
        """True libera a digitacao, False bloqueia a tecla.

        Aceita o proprio placeholder e o campo vazio porque as duas coisas sao
        escritas por codigo (_limpar_placeholder / _restaurar_placeholder), e
        uma reprovacao ali faria o Tk desativar a validacao silenciosamente.
        """
        if texto == "" or texto == placeholder:
            return True
        if len(texto) > digitos:
            return False
        # isdigit() aceita sobrescrito e digito arabe-indico; aqui so ASCII
        return all(caractere in "0123456789" for caractere in texto)

    @staticmethod
    def _avancar_parte_data(evento, indice, digitos, partes):
        """Pula pro proximo campo quando este enche, como num teclado de data."""
        if evento.keysym in ("BackSpace", "Delete", "Tab", "Left", "Right"):
            return
        if len(evento.widget.get()) >= digitos and indice + 1 < len(partes):
            partes[indice + 1].focus_set()

    def _limpar_placeholder(self, entrada, placeholder):
        if entrada.get() == placeholder:
            entrada.delete(0, tk.END)
            entrada.configure(fg=COR_TEXTO)

    def _restaurar_placeholder(self, entrada, placeholder):
        if not entrada.get().strip():
            entrada.delete(0, tk.END)
            entrada.insert(0, placeholder)
            entrada.configure(fg=COR_TEXTO_FRACO)

    def _ler_data(self, partes):
        valores = []
        for entrada, (placeholder, _) in zip(partes, self.PARTES_DATA):
            valor = entrada.get().strip()
            if valor == placeholder:
                valor = ""
            valores.append(valor)
        if not any(valores):
            return ""

        dia, mes, ano = valores
        return "/".join((
            dia.zfill(2) if dia else "--",
            mes.zfill(2) if mes else "--",
            # o ano vai como foi digitado: completar "98" para "0098" seria
            # inventar um dado que o jogador nao escreveu
            ano if ano else "----",
        ))

    # ----- nivel de LV -----

    def _montar_lc(self, parent):
        tk.Label(
            parent, text="nível de LV", font=fonte("xs"),
            bg=COR_FUNDO, fg=COR_TEXTO_SUAVE, anchor="w",
        ).pack(fill="x", pady=(ESP_SM, ESP_XS))

        grade = tk.Frame(parent, bg=COR_FUNDO)
        grade.pack(anchor="w")

        for idx, nivel in enumerate(range(LV_MIN, LV_MAX + 1)):
            botao = Botao(
                grade, f"LV {nivel}",
                lambda n=nivel: self._selecionar_lc(n),
                variante="secundario", escala="xs", raio=4,
                padx=ESP_SM, pady=ESP_XS, largura_min=44,
            )
            botao.grid(row=0, column=idx, padx=2)
            botao.definir_ativo(nivel == self.nivel_lc)
            self.botoes_lc.append((nivel, botao))

    def _selecionar_lc(self, nivel):
        # trocar de LV recalcula as maximas e enche vida/energia.
        if self._lc_reset_perde_dano(nivel):
            if not dialogo_confirmar(
                self, "Trocar o nível de LV",
                f"Mudar para LV {nivel} recalcula Vida, Energia e Pontos de Medo máximos e "
                f"enche Vida e Energia até o novo máximo.\n\n"
                f"O dano que este personagem já tomou será perdido.",
                texto_confirmar=f"Mudar para LV {nivel}",
            ):
                return

        self.nivel_lc = nivel
        for n, botao in self.botoes_lc:
            botao.definir_ativo(n == nivel)
        self._recalcular_maximos(reiniciar_atual=True)

    def _lc_reset_perde_dano(self, novo_nivel):
        """So vale perguntar se ha dano a perder e o LC esta mudando de fato."""
        if novo_nivel == self.nivel_lc:
            return False
        return (
            self.vida_atual < self.vida_maxima
            or self.energia_atual < self.energia_maxima
        )

    # ----- barras (vida / energia / pontos de medo) -----

    def _montar_barras(self, parent):
        bloco = tk.Frame(parent, bg=COR_FUNDO)
        bloco.pack(fill="x", pady=(10, 0))

        for i in range(3):
            bloco.grid_columnconfigure(i, weight=1, uniform="barras")

        self.barras = {}

        col_vida = tk.Frame(bloco, bg=COR_FUNDO)
        col_vida.grid(row=0, column=0, sticky="nsew", padx=(0, ESP_MD))
        self._criar_barra(col_vida, chave="vida", texto="VIDA",
                          cor=COR_VIDA, cor_fundo=COR_VIDA_FUNDO,
                          tem_maxima_editavel=False)

        col_energia = tk.Frame(bloco, bg=COR_FUNDO)
        col_energia.grid(row=0, column=1, sticky="nsew", padx=ESP_SM)
        self._criar_barra(col_energia, chave="energia", texto="ENERGIA",
                          cor=COR_ENERGIA, cor_fundo=COR_ENERGIA_FUNDO,
                          tem_maxima_editavel=False)

        col_medo = tk.Frame(bloco, bg=COR_FUNDO)
        col_medo.grid(row=0, column=2, sticky="nsew", padx=(ESP_MD, 0))
        self._criar_barra(col_medo, chave="medo", texto="PONTOS DE MEDO",
                          cor=COR_MEDO, cor_fundo=COR_MEDO_FUNDO,
                          tem_maxima_editavel=False)

    def _criar_barra(self, parent, chave, texto, cor, cor_fundo, tem_maxima_editavel):
        tk.Label(
            parent, text=texto, font=fonte("lg"),
            bg=COR_FUNDO, fg=cor, anchor="w",
        ).pack(fill="x", pady=(0, ESP_XS))

        linha = tk.Frame(parent, bg=COR_FUNDO)
        linha.pack(fill="x")

        botao_seta(
            linha, "esquerda", lambda c=chave: self._ajustar_barra(c, -1),
        ).pack(side="left")

        botao_seta(
            linha, "direita", lambda c=chave: self._ajustar_barra(c, 1),
        ).pack(side="right")

        meio = tk.Frame(linha, bg=COR_FUNDO)
        meio.pack(side="left", expand=True, fill="x", padx=ESP_XS)

        canvas = tk.Canvas(
            meio, height=20, bg=cor_fundo,
            highlightthickness=1, highlightbackground=COR_BORDA,
        )
        canvas.pack(fill="x")
        retangulo = canvas.create_rectangle(0, 0, 0, 20, fill=cor, outline="")

        controles = tk.Frame(parent, bg=COR_FUNDO)
        controles.pack(fill="x", pady=(6, 0))

        label = tk.Label(
            controles, text="", font=fonte("xs"),
            bg=COR_FUNDO, fg=COR_TEXTO,
        )
        label.pack(side="left")

        tk.Label(
            controles, text="atual", font=fonte("xs"),
            bg=COR_FUNDO, fg=COR_TEXTO_FRACO,
        ).pack(side="left", padx=(12, 2))

        entry_atual = tk.Entry(
            controles, font=fonte("xs"), width=4, justify="center",
            **CAMPO_CAIXA,
        )
        entry_atual.pack(side="left")

        entry_maxima = None
        if tem_maxima_editavel:
            tk.Label(
                controles, text="max", font=fonte("xs"),
                bg=COR_FUNDO, fg=COR_TEXTO_FRACO,
            ).pack(side="left", padx=(8, 2))
            entry_maxima = tk.Entry(
                controles, font=fonte("xs"), width=4, justify="center",
                **CAMPO_CAIXA,
            )
            entry_maxima.pack(side="left")

        self.barras[chave] = {
            "canvas": canvas,
            "retangulo": retangulo,
            "label": label,
            "entry_atual": entry_atual,
            "entry_maxima": entry_maxima,
            "proporcao": 0.0,  # ponto de partida da animacao
        }

        entry_atual.bind("<FocusOut>", lambda e, c=chave: self._sincronizar_barra(c))
        entry_atual.bind("<Return>", lambda e, c=chave: self._sincronizar_barra(c))
        if entry_maxima is not None:
            entry_maxima.bind("<FocusOut>", lambda e, c=chave: self._sincronizar_barra(c, max_alterado=True))
            entry_maxima.bind("<Return>", lambda e, c=chave: self._sincronizar_barra(c, max_alterado=True))

        canvas.bind("<Configure>", lambda e, c=chave: self._desenhar_barra(c))
        self._atualizar_entries(chave)
        self._desenhar_barra(chave)

    def _valores_barra(self, chave):
        if chave == "vida":
            return self.vida_atual, self.vida_maxima
        if chave == "energia":
            return self.energia_atual, self.energia_maxima
        return self.medo, self.medo_maxima

    def _set_barra(self, chave, atual=None, maxima=None):
        if chave == "vida":
            if maxima is not None:
                self.vida_maxima = max(1, maxima)
            if atual is not None:
                self.vida_atual = max(0, min(self.vida_maxima, atual))
        elif chave == "energia":
            if maxima is not None:
                self.energia_maxima = max(1, maxima)
            if atual is not None:
                self.energia_atual = max(0, min(self.energia_maxima, atual))
        else:
            if maxima is not None:
                self.medo_maxima = max(1, maxima)
            if atual is not None:
                self.medo = max(0, min(self.medo_maxima, atual))

    def _ajustar_barra(self, chave, delta):
        atual, _ = self._valores_barra(chave)
        self._set_barra(chave, atual=atual + delta)
        self._atualizar_entries(chave)
        self._desenhar_barra(chave, animar=True)

    def _sincronizar_barra(self, chave, max_alterado=False):
        info = self.barras[chave]
        try:
            atual = int(info["entry_atual"].get())
        except ValueError:
            atual, _ = self._valores_barra(chave)
        maxima = None
        if max_alterado and info["entry_maxima"] is not None:
            try:
                maxima = int(info["entry_maxima"].get())
            except ValueError:
                maxima = None
        self._set_barra(chave, atual=atual, maxima=maxima)
        self._atualizar_entries(chave)
        self._desenhar_barra(chave, animar=True)

    def _atualizar_entries(self, chave):
        atual, maxima = self._valores_barra(chave)
        info = self.barras[chave]
        info["entry_atual"].delete(0, tk.END)
        info["entry_atual"].insert(0, str(atual))
        if info["entry_maxima"] is not None:
            info["entry_maxima"].delete(0, tk.END)
            info["entry_maxima"].insert(0, str(maxima))

    # animacao do preenchimento: a barra saltava instantaneamente a cada
    # clique em ◀ ▶, o que fazia o ajuste parecer que nao registrou
    PASSOS_ANIMACAO = 8
    INTERVALO_ANIMACAO = 16  # ~60fps, mesmo ritmo do fade-in do login
    LIMITE_VIDA_CRITICA = 0.25

    def _desenhar_barra(self, chave, animar=False):
        info = self.barras[chave]
        atual, maxima = self._valores_barra(chave)
        alvo = 0.0 if maxima <= 0 else max(0.0, min(1.0, atual / maxima))

        info["label"].configure(text=f"{atual} / {maxima}")

        # vida baixa fica vermelho vivo: da pra ver o perigo de longe na mesa
        if chave == "vida":
            critico = alvo <= self.LIMITE_VIDA_CRITICA and alvo > 0
            info["canvas"].itemconfigure(
                info["retangulo"], fill=COR_ERRO if critico else COR_VIDA,
            )
        # medo alto (75%+): tom esbranquiçado — escala crescente de risco
        elif chave == "medo":
            alto = alvo >= LIMITE_MEDO_ALTO
            info["canvas"].itemconfigure(
                info["retangulo"], fill=COR_MEDO_ALTO if alto else COR_MEDO,
            )

        if not animar:
            info["proporcao"] = alvo
            self._pintar_barra(chave, alvo)
            return

        self._animar_barra(chave, info.get("proporcao", alvo), alvo, passo=0)

    def _pintar_barra(self, chave, proporcao):
        info = self.barras[chave]
        canvas = info["canvas"]
        largura = max(1, canvas.winfo_width())
        altura = canvas.winfo_height() or 20
        canvas.coords(info["retangulo"], 0, 0, largura * proporcao, altura)

    def _animar_barra(self, chave, origem, destino, passo):
        # a ficha pode ser fechada com a animacao em voo
        if not self.winfo_exists():
            return
        info = self.barras[chave]
        passo += 1
        # easing out: comeca rapido e assenta no fim
        avanco = 1 - (1 - passo / self.PASSOS_ANIMACAO) ** 3
        atual = origem + (destino - origem) * avanco
        info["proporcao"] = atual
        self._pintar_barra(chave, atual)
        if passo < self.PASSOS_ANIMACAO:
            self.after(
                self.INTERVALO_ANIMACAO,
                lambda: self._animar_barra(chave, origem, destino, passo),
            )
        else:
            info["proporcao"] = destino
            self._pintar_barra(chave, destino)

    def _recalcular_maximos(self, reiniciar_atual=False):
        nova_vida = calcular_vida_maxima(
            self.nivel_lc, self.atributos.get("VITALIDADE", 0)
        )
        nova_energia = calcular_energia_maxima(
            self.nivel_lc, self.atributos.get("AGILIDADE", 0)
        )
        novo_medo = calcular_medo_maximo(
            self.nivel_lc, self.atributos.get("INTELIGENCIA_EMOCIONAL", 0)
        )
        self.vida_maxima = nova_vida
        self.energia_maxima = nova_energia
        self.medo_maxima = novo_medo
        if reiniciar_atual:
            self.vida_atual = nova_vida
            self.energia_atual = nova_energia
        else:
            self.vida_atual = min(self.vida_atual, nova_vida)
            self.energia_atual = min(self.energia_atual, nova_energia)
        self.medo = min(self.medo, novo_medo)
        if hasattr(self, "barras"):
            for chave in ("vida", "energia", "medo"):
                self._atualizar_entries(chave)
                self._desenhar_barra(chave)

    # ----- atributos -----

    def _montar_atributos(self, parent):
        secao = tk.Frame(parent, bg=COR_FUNDO)
        secao.pack(fill="x", pady=(ESP_LG, 0))

        tk.Label(
            secao, text="ATRIBUTOS", font=fonte("xl", titulo=True),
            bg=COR_FUNDO, fg=COR_TEXTO, anchor="w",
        ).pack(fill="x", pady=(0, ESP_SM))

        grade = tk.Frame(secao, bg=COR_FUNDO)
        grade.pack(fill="x")

        colunas = 4
        for c in range(colunas):
            grade.grid_columnconfigure(c, weight=1, uniform="atrs")

        for idx, nome in enumerate(ATRIBUTOS_NOMES):
            self._criar_celula_atributo(grade, nome).grid(
                row=idx // colunas, column=idx % colunas,
                padx=ESP_XS // 2, pady=ESP_XS // 2, sticky="nsew",
            )

    def _criar_celula_atributo(self, parent, nome):
        celula = tk.Frame(parent, bg=COR_FUNDO_PAINEL,
                          highlightthickness=1, highlightbackground=COR_BORDA)

        # nome acentuado para exibir; `nome` segue sendo a chave ASCII do JSON
        texto = rotulo(nome)
        fonte_rotulo = fonte("xs")
        if nome == "AGILIDADE":
            texto = f"{texto} (+{BONUS_AGILIDADE} EN)"
        elif nome == "VITALIDADE":
            texto = f"{texto} (+{BONUS_VITALIDADE} PV)"
        elif nome == "INTELIGENCIA_EMOCIONAL":
            texto = f"INT. EMOCIONAL (+{BONUS_INTELIGENCIA_EMOCIONAL} MEDO)"
            fonte_rotulo = (fonte_rotulo[0], max(7, fonte_rotulo[1] - 1))

        tk.Label(
            celula, text=texto, font=fonte_rotulo,
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_SUAVE,
        ).pack(pady=(ESP_XS, 2))

        controle = tk.Frame(celula, bg=COR_FUNDO_PAINEL)
        controle.pack(pady=(0, ESP_XS))

        Botao(
            controle, "\u2212", lambda n=nome: self._ajustar_atributo(n, -1),
            variante="secundario", escala="sm", raio=4,
            padx=ESP_XS, pady=0, largura_min=22, bg_pai=COR_FUNDO_PAINEL,
        ).pack(side="left", padx=(0, ESP_XS))

        valor = tk.Label(
            controle, text="0", font=fonte("md"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO, width=2,
        )
        valor.pack(side="left")
        self.labels_atributos[nome] = valor

        Botao(
            controle, "+", lambda n=nome: self._ajustar_atributo(n, 1),
            variante="secundario", escala="sm", raio=4,
            padx=ESP_XS, pady=0, largura_min=22, bg_pai=COR_FUNDO_PAINEL,
        ).pack(side="left", padx=(ESP_XS, 0))

        return celula

    def _ajustar_atributo(self, nome, delta):
        novo = max(0, self.atributos[nome] + delta)
        self.atributos[nome] = novo
        self.labels_atributos[nome].configure(text=str(novo))
        if nome in ("VITALIDADE", "AGILIDADE", "INTELIGENCIA_EMOCIONAL"):
            self._recalcular_maximos(reiniciar_atual=False)

    # ----- aba inventario -----

    def _montar_aba_inventario(self, parent):
        area = AreaRolavel(parent)
        area.pack(fill="both", expand=True)
        self.frame_inventario = area.conteudo

        self._renderizar_inventario()

    def _adicionar_arma(self):
        self.armamentos.append({
            "id": uuid.uuid4().hex,
            "nome": "",
            "tipo": TIPO_ARMA_PADRAO,
            "dano": "",
            "municao_atual": 0,
            "municao_maxima": 0,
            "descricao": "",
        })
        self._renderizar_inventario()

    def _remover_arma(self, arma_id):
        self.armamentos = [a for a in self.armamentos if a.get("id") != arma_id]
        self._renderizar_inventario()

    def _adicionar_item(self):
        self.itens.append({
            "id": uuid.uuid4().hex,
            "tipo": TIPO_ITEM_PADRAO,
            "nome": "",
            "quantidade": 1,
            "descricao": "",
        })
        self._renderizar_inventario()

    def _remover_item(self, item_id):
        self.itens = [i for i in self.itens if i.get("id") != item_id]
        self._renderizar_inventario()

    def _renderizar_inventario(self):
        for child in self.frame_inventario.winfo_children():
            child.destroy()

        # ----- secao armas -----
        self._cabecalho_secao(
            self.frame_inventario, "ARMAS", "+ Adicionar arma",
            self._adicionar_arma,
        )
        if not self.armamentos:
            tk.Label(
                self.frame_inventario, text="nenhuma arma cadastrada",
                font=fonte("xs"), bg=COR_FUNDO, fg=COR_TEXTO_FRACO,
            ).pack(anchor="w", padx=14, pady=(0, 4))
        for arma in self.armamentos:
            self._criar_card_arma(self.frame_inventario, arma).pack(
                fill="x", padx=8, pady=4,
            )

        # ----- secao itens -----
        self._cabecalho_secao(
            self.frame_inventario, "ITENS", "+ Adicionar item",
            self._adicionar_item, pady_topo=(16, 4),
        )
        if not self.itens:
            tk.Label(
                self.frame_inventario, text="nenhum item cadastrado",
                font=fonte("xs"), bg=COR_FUNDO, fg=COR_TEXTO_FRACO,
            ).pack(anchor="w", padx=14, pady=(0, 4))
        for item in self.itens:
            self._criar_card_item(self.frame_inventario, item).pack(
                fill="x", padx=8, pady=4,
            )

    def _cabecalho_secao(self, parent, titulo, texto_botao, callback,
                         pady_topo=(ESP_XS, ESP_XS)):
        cab = tk.Frame(parent, bg=COR_FUNDO)
        cab.pack(fill="x", padx=ESP_SM, pady=pady_topo)

        tk.Label(
            cab, text=titulo, font=fonte("xl", titulo=True),
            bg=COR_FUNDO, fg=COR_TEXTO,
        ).pack(side="left")

        Botao(
            cab, texto_botao, callback, variante="primario",
        ).pack(side="right")

    def _criar_card_arma(self, parent, arma):
        card = tk.Frame(parent, bg=COR_FUNDO_PAINEL,
                        highlightthickness=1, highlightbackground=COR_BORDA)

        # linha 1: nome + excluir
        linha1 = tk.Frame(card, bg=COR_FUNDO_PAINEL)
        linha1.pack(fill="x", padx=10, pady=(8, 4))

        tk.Label(
            linha1, text="nome", font=fonte("xs"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_FRACO,
        ).pack(side="left", padx=(0, 6))

        # \u00d7 primeiro: o campo de nome expande e engoliria a linha inteira
        botao_icone(
            linha1, "\u2715",
            lambda aid=arma["id"]: self._remover_arma(aid),
            bg_pai=COR_FUNDO_PAINEL,
        ).pack(side="right", padx=(ESP_SM, 0))

        entry_nome = tk.Entry(
            linha1, font=fonte("md"),
            **CAMPO_CAIXA,
        )
        entry_nome.insert(0, arma.get("nome", ""))
        entry_nome.pack(side="left", fill="x", expand=True)
        entry_nome.bind("<KeyRelease>", lambda e, a=arma: a.update({"nome": entry_nome.get()}))

        # linha 2: tipo + dano
        linha2 = tk.Frame(card, bg=COR_FUNDO_PAINEL)
        linha2.pack(fill="x", padx=10, pady=(0, 4))

        tk.Label(
            linha2, text="tipo", font=fonte("xs"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_FRACO,
        ).pack(side="left", padx=(0, 6))

        criar_dropdown(
            linha2, arma.get("tipo", TIPO_ARMA_PADRAO), TIPOS_ARMA,
            lambda chave, a=arma: self._on_tipo_arma_changed(a, chave),
            bg_pai=COR_FUNDO_PAINEL,
        ).pack(side="left", padx=(0, ESP_LG))

        tk.Label(
            linha2, text="dano", font=fonte("xs"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_FRACO,
        ).pack(side="left", padx=(0, 6))

        entry_dano = tk.Entry(
            linha2, font=fonte("md"), width=10,
            **CAMPO_CAIXA,
        )
        entry_dano.insert(0, arma.get("dano", ""))
        entry_dano.pack(side="left")

        # o dano era texto morto: o `2d6+3` ficava escrito na ficha enquanto o
        # rolador estava a duas abas de distancia. Agora rola dali mesmo.
        botao_dano = Botao(
            linha2, "🎲 Rolar",
            lambda: self._rolar_dano(arma, entry_dano, resultado_dano),
            variante="secundario", escala="xs",
            padx=ESP_SM, pady=ESP_XS // 2, raio=4,
            bg_pai=COR_FUNDO_PAINEL,
        )
        botao_dano.pack(side="left", padx=(ESP_SM, ESP_SM))

        resultado_dano = tk.Label(
            linha2, text="", font=fonte("md"),
            bg=COR_FUNDO_PAINEL, fg=COR_ACENTO, anchor="w",
        )
        resultado_dano.pack(side="left")

        def ao_editar_dano(_evento):
            arma["dano"] = entry_dano.get()
            # so habilita quando a notacao faz sentido, em vez de deixar clicar
            # e reclamar depois
            botao_dano.definir_habilitado(
                interpretar_notacao(entry_dano.get()) is not None
            )
            resultado_dano.configure(text="")

        entry_dano.bind("<KeyRelease>", ao_editar_dano)
        entry_dano.bind("<Return>", lambda e: self._rolar_dano(
            arma, entry_dano, resultado_dano,
        ))
        botao_dano.definir_habilitado(
            interpretar_notacao(arma.get("dano", "")) is not None
        )

        tk.Label(
            linha2, text=DICA_DANO, font=fonte("xs"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_FRACO,
        ).pack(side="right", padx=(ESP_SM, 0))

        # linha 3: municao (so para armas de fogo)
        bloco_municao = tk.Frame(card, bg=COR_FUNDO_PAINEL)
        if arma["tipo"] in TIPOS_COM_MUNICAO:
            self._montar_linha_municao(bloco_municao, arma)
            bloco_municao.pack(fill="x", padx=10, pady=(0, 4))

        # linha 4: descricao
        linha4 = tk.Frame(card, bg=COR_FUNDO_PAINEL)
        linha4.pack(fill="x", padx=10, pady=(0, 8))

        tk.Label(
            linha4, text="descrição", font=fonte("xs"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_FRACO,
        ).pack(side="left", padx=(0, 6))

        entry_desc = tk.Entry(
            linha4, font=fonte("xs"),
            **CAMPO_CAIXA,
        )
        entry_desc.insert(0, arma.get("descricao", ""))
        entry_desc.pack(side="left", fill="x", expand=True)
        entry_desc.bind("<KeyRelease>", lambda e, a=arma: a.update({"descricao": entry_desc.get()}))

        return card

    def _montar_linha_municao(self, parent, arma):
        tk.Label(
            parent, text="muni\u00e7\u00e3o", font=fonte("xs"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_FRACO,
        ).pack(side="left", padx=(0, ESP_SM))

        botao_seta(
            parent, "esquerda", lambda: ajustar(-1), bg_pai=COR_FUNDO_PAINEL,
        ).pack(side="left")

        entry_atual = tk.Entry(
            parent, font=fonte("xs"), width=4, justify="center",
            **CAMPO_CAIXA,
        )
        entry_atual.insert(0, str(int(arma.get("municao_atual", 0) or 0)))
        entry_atual.pack(side="left", padx=2)

        tk.Label(
            parent, text="/", font=fonte("xs"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_FRACO,
        ).pack(side="left")

        entry_max = tk.Entry(
            parent, font=fonte("xs"), width=4, justify="center",
            **CAMPO_CAIXA,
        )
        entry_max.insert(0, str(int(arma.get("municao_maxima", 0) or 0)))
        entry_max.pack(side="left", padx=2)

        botao_seta(
            parent, "direita", lambda: ajustar(1), bg_pai=COR_FUNDO_PAINEL,
        ).pack(side="left")

        def sincronizar():
            try:
                atual = int(entry_atual.get())
            except ValueError:
                atual = int(arma.get("municao_atual", 0) or 0)
            try:
                maxima = max(0, int(entry_max.get()))
            except ValueError:
                maxima = int(arma.get("municao_maxima", 0) or 0)
            atual = max(0, min(maxima, atual))
            arma["municao_atual"] = atual
            arma["municao_maxima"] = maxima
            entry_atual.delete(0, tk.END)
            entry_atual.insert(0, str(atual))
            entry_max.delete(0, tk.END)
            entry_max.insert(0, str(maxima))

        def ajustar(delta):
            try:
                atual = int(entry_atual.get())
            except ValueError:
                atual = int(arma.get("municao_atual", 0) or 0)
            entry_atual.delete(0, tk.END)
            entry_atual.insert(0, str(atual + delta))
            sincronizar()

        for ent in (entry_atual, entry_max):
            ent.bind("<FocusOut>", lambda e: sincronizar())
            ent.bind("<Return>", lambda e: sincronizar())

    def _rolar_dano(self, arma, entry_dano, label_resultado):
        """Rola o dano da arma e publica no historico da sessao."""
        notacao = entry_dano.get().strip()
        resultado = rolar_notacao(notacao)
        if resultado is None:
            label_resultado.configure(text="notação inválida", fg=COR_ERRO)
            return

        detalhe = "+".join(str(v) for v in resultado["rolagens"])
        if resultado["modificador"]:
            detalhe += f"{resultado['modificador']:+d}"
        label_resultado.configure(
            text=f"{resultado['total']}   ({detalhe})", fg=COR_ACENTO,
        )

        # a tela principal e a dona do historico; a ficha so contribui
        principal = self.master
        if hasattr(principal, "registrar_rolagem"):
            nome_arma = arma.get("nome") or "arma sem nome"
            nome_ficha = self.campo_nome.get().strip() or "personagem"
            principal.registrar_rolagem(
                resultado, origem=f"{nome_ficha} · {nome_arma}",
            )

    def _on_tipo_arma_changed(self, arma, novo_tipo):
        arma["tipo"] = novo_tipo
        if novo_tipo not in TIPOS_COM_MUNICAO:
            arma["municao_atual"] = 0
            arma["municao_maxima"] = 0
        self._renderizar_inventario()

    def _criar_card_item(self, parent, item):
        card = tk.Frame(parent, bg=COR_FUNDO_PAINEL,
                        highlightthickness=1, highlightbackground=COR_BORDA)

        # linha 1: tipo + nome + excluir
        linha1 = tk.Frame(card, bg=COR_FUNDO_PAINEL)
        linha1.pack(fill="x", padx=10, pady=(8, 4))

        tk.Label(
            linha1, text="tipo", font=fonte("xs"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_FRACO,
        ).pack(side="left", padx=(0, 6))

        criar_dropdown(
            linha1, item.get("tipo", TIPO_ITEM_PADRAO), TIPOS_ITEM,
            lambda chave, it=item: it.update({"tipo": chave}),
            bg_pai=COR_FUNDO_PAINEL,
        ).pack(side="left", padx=(0, ESP_LG))

        tk.Label(
            linha1, text="nome", font=fonte("xs"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_FRACO,
        ).pack(side="left", padx=(0, 6))

        # \u00d7 primeiro: o campo de nome expande e engoliria a linha inteira
        botao_icone(
            linha1, "\u2715",
            lambda iid=item["id"]: self._remover_item(iid),
            bg_pai=COR_FUNDO_PAINEL,
        ).pack(side="right", padx=(ESP_SM, 0))

        entry_nome = tk.Entry(
            linha1, font=fonte("md"),
            **CAMPO_CAIXA,
        )
        entry_nome.insert(0, item.get("nome", ""))
        entry_nome.pack(side="left", fill="x", expand=True)
        entry_nome.bind("<KeyRelease>", lambda e, it=item: it.update({"nome": entry_nome.get()}))

        # linha 2: quantidade + descricao
        linha2 = tk.Frame(card, bg=COR_FUNDO_PAINEL)
        linha2.pack(fill="x", padx=10, pady=(0, 8))

        tk.Label(
            linha2, text="qtd", font=fonte("xs"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_FRACO,
        ).pack(side="left", padx=(0, 4))

        entry_qtd = tk.Entry(
            linha2, font=fonte("xs"), width=4, justify="center",
            **CAMPO_CAIXA,
        )
        entry_qtd.insert(0, str(int(item.get("quantidade", 1) or 0)))
        entry_qtd.pack(side="left", padx=(0, 16))

        def sincronizar_qtd():
            try:
                v = max(0, int(entry_qtd.get()))
            except ValueError:
                v = int(item.get("quantidade", 1) or 0)
            item["quantidade"] = v
            entry_qtd.delete(0, tk.END)
            entry_qtd.insert(0, str(v))

        entry_qtd.bind("<FocusOut>", lambda e: sincronizar_qtd())
        entry_qtd.bind("<Return>", lambda e: sincronizar_qtd())

        tk.Label(
            linha2, text="descrição", font=fonte("xs"),
            bg=COR_FUNDO_PAINEL, fg=COR_TEXTO_FRACO,
        ).pack(side="left", padx=(0, 6))

        entry_desc = tk.Entry(
            linha2, font=fonte("xs"),
            **CAMPO_CAIXA,
        )
        entry_desc.insert(0, item.get("descricao", ""))
        entry_desc.pack(side="left", fill="x", expand=True)
        entry_desc.bind("<KeyRelease>", lambda e, it=item: it.update({"descricao": entry_desc.get()}))

        return card

    # ----- rodape -----

    def _montar_rodape(self, parent):
        rodape = tk.Frame(parent, bg=COR_FUNDO)
        rodape.pack(fill="x", pady=(ESP_MD, 0))

        Botao(
            rodape, "Cancelar", self.destroy, variante="fantasma",
        ).pack(side="right", padx=(0, ESP_SM))

        Botao(
            rodape, "Salvar", self._salvar,
            variante="primario", padx=ESP_XL, pady=ESP_MD,
        ).pack(side="right")

    def _salvar(self):
        nome = self.campo_nome.get().strip()
        if not nome:
            dialogo_aviso(
                self, "Falta o nome",
                "O personagem precisa de um nome antes de ser salvo.",
            )
            self._trocar_aba("personagem")
            self.campo_nome.focus_set()
            return

        for chave in ("vida", "energia", "medo"):
            try:
                self._sincronizar_barra(chave)
            except Exception:
                pass

        if self.imagem_origem:
            try:
                imagem_path = copiar_foto_omnea(self.imagem_origem)
            except Exception as erro:
                dialogo_erro(
                    self, "Erro na imagem",
                    f"A ficha não foi salva porque a imagem falhou:\n\n{erro}",
                )
                return
        else:
            imagem_path = self.imagem_path_salvo

        descricao = self.text_descricao.get("1.0", "end").strip()
        armamentos = [dict(a) for a in self.armamentos]
        itens = [dict(i) for i in self.itens]
        if self.modo_edicao:
            personagem = dict(self.existente)
            personagem.pop("sanidade", None)
            personagem.pop("cristalizacao", None)
            personagem.update({
                "nome": nome,
                "idade": self.campo_idade.get().strip(),
                "nascimento": self._ler_data(self.campos_nasc),
                "nivel_lc": self.nivel_lc,
                "vida_atual": self.vida_atual,
                "vida_maxima": self.vida_maxima,
                "energia_atual": self.energia_atual,
                "energia_maxima": self.energia_maxima,
                "medo": self.medo,
                "medo_maxima": self.medo_maxima,
                "atributos": dict(self.atributos),
                "descricao": descricao,
                "armamentos": armamentos,
                "itens": itens,
                "imagem": imagem_path,
            })
            try:
                if not atualizar_personagem_omnea(personagem):
                    dialogo_erro(
                        self, "Ficha não encontrada",
                        "A ficha original não existe mais — pode ter sido "
                        "excluída por outra pessoa enquanto você editava.",
                    )
                    return
            except Exception as erro:
                dialogo_erro(
                    self, "Erro ao salvar",
                    f"As alterações não foram gravadas:\n\n{erro}",
                )
                return
            # toast no pai: esta janela fecha em seguida e levaria o aviso junto
            toast(self.master, f"'{nome}' atualizado.")
            if callable(self.on_salvo):
                self.on_salvo()
            self.destroy()
            return

        personagem = {
            "id": uuid.uuid4().hex,
            "criado_por": self.criado_por,
            "criado_em": datetime.now().strftime("%d/%m/%y"),
            "nome": nome,
            "idade": self.campo_idade.get().strip(),
            "nascimento": self._ler_data(self.campos_nasc),
            "nivel_lc": self.nivel_lc,
            "vida_atual": self.vida_atual,
            "vida_maxima": self.vida_maxima,
            "energia_atual": self.energia_atual,
            "energia_maxima": self.energia_maxima,
            "medo": self.medo,
            "medo_maxima": self.medo_maxima,
            "atributos": dict(self.atributos),
            "descricao": descricao,
            "armamentos": armamentos,
            "itens": itens,
            "imagem": imagem_path,
        }

        try:
            salvar_personagem_omnea(personagem)
        except Exception as erro:
            dialogo_erro(
                self, "Erro ao salvar",
                f"O personagem não foi criado:\n\n{erro}",
            )
            return

        toast(self.master, f"'{nome}' criado.")
        if callable(self.on_salvo):
            self.on_salvo()
        self.destroy()

    def _preencher_com_existente(self):
        p = self.existente or {}

        self.campo_nome.insert(0, p.get("nome", ""))
        self.campo_idade.insert(0, p.get("idade", ""))
        self._preencher_data(self.campos_nasc, p.get("nascimento", ""))

        nivel = p.get("nivel_lv", p.get("nivel_lc"))
        if isinstance(nivel, int) and LV_MIN <= nivel <= LV_MAX:
            self.nivel_lc = nivel
        else:
            self.nivel_lc = LV_MIN
        for n, botao in self.botoes_lc:
            botao.definir_ativo(n == self.nivel_lc)

        atributos_salvos = p.get("atributos") or {}
        for nome in ATRIBUTOS_NOMES:
            valor = int(atributos_salvos.get(nome, 0) or 0)
            self.atributos[nome] = max(0, valor)
            if nome in self.labels_atributos:
                self.labels_atributos[nome].configure(text=str(self.atributos[nome]))

        self.vida_maxima = int(p.get("vida_maxima",
                                     calcular_vida_maxima(self.nivel_lc, self.atributos["VITALIDADE"])))
        self.vida_atual = int(p.get("vida_atual", self.vida_maxima))
        self.energia_maxima = int(p.get("energia_maxima",
                                        calcular_energia_maxima(self.nivel_lc, self.atributos["AGILIDADE"])))
        self.energia_atual = int(p.get("energia_atual", self.energia_maxima))
        medo_padrao = calcular_medo_maximo(
            self.nivel_lc, self.atributos["INTELIGENCIA_EMOCIONAL"]
        )
        self.medo_maxima = max(1, int(p.get("medo_maxima", medo_padrao) or medo_padrao))
        # fichas antigas com "sanidade" ignoram a escala antiga e começam do medo salvo/0
        self.medo = max(0, min(self.medo_maxima, int(p.get("medo", MEDO_INICIAL) or 0)))

        for chave in ("vida", "energia", "medo"):
            self._atualizar_entries(chave)
            self._desenhar_barra(chave)

        descricao = p.get("descricao", "") or ""
        if descricao:
            self.text_descricao.insert("1.0", descricao)

        self.armamentos = []
        for arma in (p.get("armamentos") or []):
            self.armamentos.append({
                "id": arma.get("id") or uuid.uuid4().hex,
                "nome": arma.get("nome", ""),
                "tipo": arma.get("tipo", TIPO_ARMA_PADRAO),
                "dano": arma.get("dano", ""),
                "municao_atual": int(arma.get("municao_atual", 0) or 0),
                "municao_maxima": int(arma.get("municao_maxima", 0) or 0),
                "descricao": arma.get("descricao", ""),
            })
        self.itens = []
        for item in (p.get("itens") or []):
            self.itens.append({
                "id": item.get("id") or uuid.uuid4().hex,
                "tipo": item.get("tipo", TIPO_ITEM_PADRAO),
                "nome": item.get("nome", ""),
                "quantidade": int(item.get("quantidade", 1) or 0),
                "descricao": item.get("descricao", ""),
            })
        self._renderizar_inventario()

        imagem_path = p.get("imagem") or p.get("foto") or ""
        self.imagem_path_salvo = imagem_path
        if imagem_path:
            reduzida = miniatura(caminho_absoluto_foto(imagem_path), self.TAMANHO_IMAGEM)
            if reduzida is not None:
                self.imagem_tk = ImageTk.PhotoImage(reduzida)
                self.label_imagem.configure(image=self.imagem_tk, text="")

    def _preencher_data(self, partes, valor):
        if not valor:
            return
        for entrada, pedaco in zip(partes, valor.split("/")):
            pedaco = (pedaco or "").strip()
            # "--" (dia/mes) e "----" (ano) sao marcadores de parte em branco
            if not pedaco or set(pedaco) == {"-"}:
                continue
            entrada.delete(0, tk.END)
            entrada.insert(0, pedaco)
            entrada.configure(fg=COR_TEXTO)


