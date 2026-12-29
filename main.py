"""Buscador de downloads por nome e extensão.

Instalar:  pip install customtkinter ddgs requests beautifulsoup4
Executar:  python main.py
"""
import os
import queue
import subprocess
import sys
import threading
import tkinter
import webbrowser
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote, unquote, urljoin, urlparse

import customtkinter as ctk
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS

OFICIAIS = ("nvidia.com", "amd.com", "intel.com", "microsoft.com",
            "windowsupdate.com", "dell.com", "hp.com", "lenovo.com",
            "asus.com", "realtek.com", "logitech.com")
# usadas quando a busca é só pelo nome
COMUNS = ("exe", "msi", "zip", "rar", "7z", "iso", "pdf", "docx", "xlsx", "epub",
          "apk", "deb", "rpm", "appimage", "dmg", "gz", "xz", "mp3", "mp4")
CABECALHO = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def dominio(url):
    return (urlparse(url).hostname or "").lower()


def eh_oficial(url):
    host = dominio(url)
    return any(host == d or host.endswith("." + d) for d in OFICIAIS)


def tem_extensao(url, ext):
    p = urlparse(url)
    if p.scheme not in ("http", "https"):
        return False
    alvo = tuple("." + e for e in ([ext] if ext else COMUNS))
    # aceita .../arquivo.msi e também download.php?file=arquivo.msi
    partes = [p.path] + [v.split("=")[-1] for v in p.query.split("&")]
    return any(unquote(x).lower().endswith(alvo) for x in partes)


def pesquisar(nome, ext):
    """Devolve as páginas encontradas em várias variações da busca."""
    paginas, erro = [], None
    consultas = (f"{nome} {ext} download", f"{nome} filetype:{ext}",
                 f"{nome} download oficial .{ext}",
                 f"{nome} baixar {ext}", f'"index of" {nome} {ext}',
                 f"{nome} {ext} mirror", f"{nome} {ext} releases")
    if not ext:
        consultas = (nome, f"{nome} download", f"{nome} baixar",
                     f'"index of" {nome}')
    def consultar(args):
        consulta, regiao, pagina = args
        try:
            return DDGS().text(consulta, region=regiao, page=pagina, max_results=40), None
        except Exception as e:  # limite de buscas, sem internet etc.
            return [], e

    pedidos = [(c, r, p) for c in consultas
               for r in ("br-pt", "us-en") for p in (1, 2)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for achados, falha in pool.map(consultar, pedidos):
            erro = falha or erro
            for r in achados:
                if r["href"] not in paginas:
                    paginas.append(r["href"])
    if not paginas and erro:
        raise RuntimeError(f"A busca falhou: {erro}")
    return paginas


def extrair_links(pagina, ext, nivel=1):
    """Abre uma página e pega os links que terminam na extensão."""
    if tem_extensao(pagina, ext):
        return [pagina]
    try:
        with requests.get(pagina, headers=CABECALHO, timeout=10, stream=True) as r:
            if "html" not in r.headers.get("content-type", ""):
                return []
            html = r.raw.read(2_000_000, decode_content=True)
            base = r.url
    except Exception:
        return []  # página fora do ar ou bloqueada: ignora
    links, seguir = [], []
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        try:
            url = urljoin(base, a["href"].strip())
            if tem_extensao(url, ext):
                links.append(url)
            elif (nivel and url.startswith("http") and dominio(url) == dominio(base)
                  and any(t in (a.get_text() + url).lower() for t in ("download", "baixar"))
                  and url not in seguir):
                seguir.append(url)
        except ValueError:
            continue
    # entra em até 6 páginas de "download" do mesmo site
    for url in seguir[:15]:
        links += extrair_links(url, ext, nivel - 1)
    return links


def ler_json(url, **params):
    r = requests.get(url, params=params, headers=CABECALHO, timeout=15)
    r.raise_for_status()
    return r.json()


def buscar_archive(nome, ext):
    """Arquivos guardados no Internet Archive."""
    links = []
    try:
        docs = ler_json("https://archive.org/advancedsearch.php", q=nome,
                        output="json", rows=25, **{"fl[]": "identifier"})
        for d in docs["response"]["docs"]:
            item = d["identifier"]
            for f in ler_json(f"https://archive.org/metadata/{item}").get("files", []):
                if f["name"].lower().endswith(tuple("." + e for e in ([ext] if ext else COMUNS))):
                    links.append(f"https://archive.org/download/{item}/{quote(f['name'])}")
    except Exception:
        pass  # fonte indisponível: as outras continuam
    return links[:100]


def buscar_github(nome, ext):
    """Arquivos publicados nas versões (releases) de projetos do GitHub."""
    links = []
    try:
        repos = ler_json("https://api.github.com/search/repositories",
                         q=nome, per_page=8)["items"]
        for repo in repos:
            try:
                versao = ler_json(f"https://api.github.com/repos/{repo['full_name']}/releases/latest")
            except requests.RequestException:
                continue
            links += [a["browser_download_url"] for a in versao.get("assets", [])
                      if a["name"].lower().endswith(tuple("." + e for e in ([ext] if ext else COMUNS)))]
    except Exception:
        pass
    return links


def tamanho(url):
    """Tamanho em bytes informado pelo servidor, ou None."""
    try:
        r = requests.head(url, headers=CABECALHO, timeout=8, allow_redirects=True)
        if r.ok and "html" not in r.headers.get("content-type", ""):
            return int(r.headers["content-length"])
    except (requests.RequestException, KeyError, ValueError):
        pass
    return None


def coletar(minimo, maximo, funcao, *args):
    """Busca links, mede cada um e aplica o filtro de tamanho."""
    saida = []
    urls = list(dict.fromkeys(funcao(*args)))[:150]
    with ThreadPoolExecutor(max_workers=8) as pool:
        medidas = list(pool.map(tamanho, urls))
    for url, t in zip(urls, medidas):
        if minimo is not None or maximo is not None:
            if t is None or t < (minimo or 0) or (maximo is not None and t > maximo):
                continue
        saida.append((url, t))
    return saida


def abrir(url):
    """Usa o navegador padrão definido no sistema."""
    if not url.startswith(("http://", "https://")):
        return
    if sys.platform == "win32":
        os.startfile(url)
    elif sys.platform.startswith("linux"):
        subprocess.Popen(["xdg-open", url])
    else:
        webbrowser.open(url)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("BuscaKi")
        pasta = os.path.dirname(os.path.abspath(__file__))
        if sys.platform == "win32":
            self.iconbitmap(os.path.join(pasta, "buscaki.ico"))
        else:
            self.icone = tkinter.PhotoImage(file=os.path.join(pasta, "buscaki.png"))
            self.iconphoto(True, self.icone)
        self.geometry("920x640")
        self.minsize(720, 600)
        self.fila = queue.Queue()
        self.links = set()
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        lado = ctk.CTkFrame(self, width=240, corner_radius=0)
        lado.grid(row=0, column=0, rowspan=2, sticky="ns")
        self.nome = self.campo(lado, "Nome", "ex.: driver nvidia")
        self.ext = self.campo(lado, "Extensão", "ex.: exe, msi, zip")
        self.so_nome = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(lado, text="Buscar só pelo nome", variable=self.so_nome,
                        command=self.alternar).pack(padx=20, pady=(10, 0), anchor="w")
        self.minimo = self.campo(lado, "Tamanho mínimo (opcional)", "ex.: 100")
        self.maximo = self.campo(lado, "Tamanho máximo (opcional)", "ex.: 700")
        self.unidade = ctk.CTkSegmentedButton(lado, values=["MB", "GB"])
        self.unidade.set("MB")
        self.unidade.pack(padx=20, pady=(8, 0))
        self.botao = ctk.CTkButton(lado, text="Buscar", width=200, height=38,
                                   command=self.buscar)
        self.botao.pack(padx=20, pady=20)
        self.status = ctk.CTkLabel(lado, text="Preencha o nome e a extensão.",
                                   wraplength=200, justify="left")
        self.status.pack(padx=20, anchor="w")
        self.bind("<Return>", lambda e: self.buscar())

        self.lista = ctk.CTkScrollableFrame(self, label_text="Links encontrados")
        self.lista.grid(row=0, column=1, sticky="nsew", padx=12, pady=12)
        self.resultados, self.visiveis, self.pagina = [], [], 0
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.grid(row=1, column=1, pady=(0, 10))
        self.anterior = ctk.CTkButton(barra, text="Anterior", width=90,
                                      command=lambda: self.mudar(-1))
        self.anterior.pack(side="left")
        self.contador = ctk.CTkLabel(barra, text="", width=160)
        self.contador.pack(side="left")
        self.proxima = ctk.CTkButton(barra, text="Próxima", width=90,
                                     command=lambda: self.mudar(1))
        self.proxima.pack(side="left")
        self.mostrar()
        self.after(150, self.ler_fila)

    def mudar(self, passo):
        self.pagina += passo
        self.mostrar()
        self.lista._parent_canvas.yview_moveto(0)

    def mostrar(self):
        total = max(1, (len(self.resultados) + 9) // 10)
        self.pagina = min(max(self.pagina, 0), total - 1)
        fatia = self.resultados[self.pagina * 10:(self.pagina + 1) * 10]
        if fatia != self.visiveis:
            for item in self.lista.winfo_children():
                item.destroy()
            for url, bytes_ in fatia:
                self.adicionar(url, bytes_)
            self.visiveis = fatia
        self.contador.configure(text=f"Página {self.pagina + 1} de {total}")
        self.anterior.configure(state="normal" if self.pagina > 0 else "disabled")
        self.proxima.configure(state="normal" if self.pagina < total - 1 else "disabled")

    def campo(self, pai, titulo, dica):
        ctk.CTkLabel(pai, text=titulo).pack(padx=20, pady=(18, 2), anchor="w")
        entrada = ctk.CTkEntry(pai, width=200, placeholder_text=dica)
        entrada.pack(padx=20)
        return entrada

    def alternar(self):
        self.ext.configure(state="disabled" if self.so_nome.get() else "normal")

    def ler_tamanho(self, campo):
        texto = campo.get().strip().replace(",", ".")
        if not texto:
            return None
        fator = 1024 ** (3 if self.unidade.get() == "GB" else 2)
        return float(texto) * fator

    def buscar(self):
        nome = self.nome.get().strip()
        ext = self.ext.get().strip().lower().lstrip(".")
        if self.botao.cget("state") == "disabled":
            return
        if self.so_nome.get():
            ext = ""
        if not nome or (not ext and not self.so_nome.get()):
            self.status.configure(text="Informe o nome e a extensão.")
            return
        try:
            minimo = self.ler_tamanho(self.minimo)
            maximo = self.ler_tamanho(self.maximo)
        except ValueError:
            self.status.configure(text="Use apenas números no tamanho.")
            return
        self.links.clear()
        self.resultados, self.pagina = [], 0
        self.mostrar()
        self.botao.configure(state="disabled", text="Buscando...")
        self.status.configure(text="Pesquisando na internet...")
        threading.Thread(target=self.trabalho, args=(nome, ext, minimo, maximo), daemon=True).start()

    def trabalho(self, nome, ext, minimo, maximo):
        """Roda em segundo plano; só conversa com a tela pela fila."""
        try:
            paginas = pesquisar(nome, ext)
            if not ext and minimo is None and maximo is None:
                for p in paginas:  # só pelo nome: mostra também as páginas
                    self.fila.put(("link", (p, None)))
            with ThreadPoolExecutor(max_workers=8) as pool:
                tarefas = [pool.submit(coletar, minimo, maximo, extrair_links, p, ext) for p in paginas]
                tarefas += [pool.submit(coletar, minimo, maximo, f, nome, ext)
                            for f in (buscar_archive, buscar_github)]
                for i, tarefa in enumerate(as_completed(tarefas), 1):
                    for link in tarefa.result():
                        self.fila.put(("link", link))
                    self.fila.put(("status", f"Verificando páginas: {i}/{len(tarefas)}"))
            self.fila.put(("fim", None))
        except Exception as e:
            self.fila.put(("erro", str(e)))

    def ler_fila(self):
        while not self.fila.empty():
            tipo, valor = self.fila.get()
            if tipo == "link" and valor[0] not in self.links and len(self.links) < 1000:
                self.links.add(valor[0])
                # sites oficiais vêm primeiro
                pos = (sum(eh_oficial(u) for u, _ in self.resultados)
                       if eh_oficial(valor[0]) else len(self.resultados))
                self.resultados.insert(pos, valor)
            elif tipo == "status":
                self.status.configure(text=f"{valor}\n{len(self.links)} link(s)")
            elif tipo in ("fim", "erro"):
                self.botao.configure(state="normal", text="Buscar")
                texto = valor or (f"Pronto: {len(self.links)} link(s)." if self.links
                                  else "Nenhum link direto. Tente um nome mais curto "
                                       "ou outra extensão.")
                self.status.configure(text=texto)
        self.mostrar()
        self.after(150, self.ler_fila)

    def adicionar(self, url, bytes_=None):
        oficial = eh_oficial(url)
        cartao = ctk.CTkFrame(self.lista)
        cartao.pack(fill="x", pady=4)
        arquivo = unquote(url.split("?")[0].rsplit("/", 1)[-1])[:60]
        selo = "✔ site oficial" if oficial else "⚠ site de terceiros"
        if bytes_ is not None:
            mb = bytes_ / 1024 ** 2
            selo += f"   {mb / 1024:.2f} GB" if mb >= 1024 else f"   {mb:.1f} MB"
        ctk.CTkButton(cartao, text="Abrir", width=70,
                      command=lambda: abrir(url)).pack(side="right", padx=8)
        ctk.CTkButton(cartao, text="Copiar", width=70, fg_color="gray40",
                      command=lambda: self.copiar(url)).pack(side="right")
        ctk.CTkLabel(cartao, text=f"{arquivo}\n{dominio(url)}   {selo}",
                     justify="left", anchor="w").pack(side="left", padx=10, pady=6)

    def copiar(self, url):
        self.clipboard_clear()
        self.clipboard_append(url)
        self.status.configure(text="Link copiado.")


if __name__ == "__main__":
    ctk.set_appearance_mode("system")
    App().mainloop()
