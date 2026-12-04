"""StarFox PS5 Builder (AngelsBR): a janela. Roda app/pipeline.py e mostra as etapas, o progresso e o log."""
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = os.path.join(ROOT, "python")
os.environ.setdefault("TCL_LIBRARY", os.path.join(PY, "tcl", "tcl8.6"))
os.environ.setdefault("TK_LIBRARY", os.path.join(PY, "tcl", "tk8.6"))
import tkinter as tk                                   # noqa: E402
from tkinter import filedialog, messagebox, ttk        # noqa: E402

VERSAO = "1.0.0"
CONF = os.path.join(os.environ.get("APPDATA", ROOT), "StarFoxPS5Builder", "config.json")
IDIOMAS = [("Português (Brasil)", "pt-BR"), ("Português (Portugal)", "pt"), ("English (US)", "en-US"),
           ("English (UK)", "en-GB"), ("Español (Latinoamérica)", "es-419"), ("Español (España)", "es"),
           ("Français", "fr"), ("Deutsch", "de"), ("Italiano", "it"), ("Nederlands", "nl"), ("日本語", "ja"),
           ("한국어", "ko"), ("中文 (简体)", "zh-Hans"), ("中文 (繁體)", "zh-Hant")]
PESOS = [1, 2, 80, 6, 8, 3]                 # peso de cada etapa no progresso total (a recompilação domina)
LOTES = 908                                 # lotes (= objetos) dos 6 módulos: progresso real da recompilação
BG, PANEL, FG, SUB, ACC, ERR = "#050705", "#10160E", "#F2F7EE", "#9AA48C", "#8CCB0E", "#F85149"   # cores da arte
ARTE = os.path.join(ROOT, "arte")


def imagem(nome, alt):
    """PNG da arte em altura `alt`, como PhotoImage (via PIL num PNG temporário; sem a arte: None)."""
    try:
        import tempfile
        from PIL import Image
        im = Image.open(os.path.join(ARTE, nome)).convert("RGBA")
        im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox())
        im = im.resize((max(1, round(im.width * alt / im.height)), alt), Image.LANCZOS)
        fundo = Image.new("RGBA", im.size, BG)
        fundo.alpha_composite(im)
        tmp = os.path.join(tempfile.gettempdir(), "sfps5_%s_%d.png" % (os.path.splitext(nome)[0], alt))
        fundo.convert("RGB").save(tmp)
        return tk.PhotoImage(file=tmp)
    except Exception:  # noqa: BLE001
        return None


def carregar():
    try:
        return json.load(open(CONF, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def salvar(d):
    try:
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        json.dump(d, open(CONF, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:  # noqa: BLE001
        pass


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("StarFox PS5 Builder — AngelsBR")
        self.configure(bg=BG)
        self.minsize(780, 800)
        c = carregar()
        self.proc = None
        self.q = queue.Queue()
        self.lotes = {}
        self.etapa = 0
        self.frac = 0.0
        self.t0 = None
        self.saida = None
        self.logf = None

        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=FG, fieldbackground=PANEL, bordercolor="#30363D")
        st.configure("TLabel", background=BG, foreground=FG, font=("Segoe UI", 10))
        st.configure("Sub.TLabel", foreground=SUB, font=("Segoe UI", 9))
        st.configure("Title.TLabel", font=("Segoe UI Semibold", 20))
        st.configure("Step.TLabel", font=("Segoe UI Semibold", 11))
        st.configure("TEntry", fieldbackground=PANEL, foreground=FG, insertcolor=FG)
        st.configure("TCombobox", fieldbackground=PANEL, foreground=FG, background=PANEL, arrowcolor=FG)
        st.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", FG)])
        st.configure("TButton", background="#1A2416", foreground=FG, padding=(12, 6), font=("Segoe UI", 10))
        st.map("TButton", background=[("active", "#26351F"), ("disabled", "#10160E")], foreground=[("disabled", SUB)])
        st.configure("Go.TButton", background=ACC, foreground="#061000", font=("Segoe UI Semibold", 11), padding=(12, 8))
        st.configure("Bt.TButton", font=("Segoe UI Semibold", 11), padding=(12, 8))   # mesmo tamanho do Iniciar
        st.map("Go.TButton", background=[("active", "#A6E21C"), ("disabled", "#2E4214")],
               foreground=[("disabled", "#5E6E4A")])
        st.configure("Horizontal.TProgressbar", troughcolor=PANEL, background=ACC, bordercolor=PANEL, thickness=14)

        f = ttk.Frame(self, padding=20, style="TFrame")
        st.configure("TFrame", background=BG)
        f.pack(fill="both", expand=True)
        self.img_raposa, self.img_ass = imagem("raposa.png", 110), imagem("assinatura.png", 30)
        self.img_icone = imagem("raposa.png", 64)
        if self.img_icone:
            self.iconphoto(True, self.img_icone)
        topo = ttk.Frame(f)   # raposa, título e assinatura centralizados, um abaixo do outro
        topo.pack(fill="x", pady=(0, 14))
        if self.img_raposa:
            tk.Label(topo, image=self.img_raposa, bg=BG, bd=0).pack(anchor="center")
        ttk.Label(topo, text="StarFox PS5 Builder", style="Title.TLabel").pack(anchor="center", pady=(6, 0))
        if self.img_ass:
            tk.Label(topo, image=self.img_ass, bg=BG, bd=0).pack(anchor="center", pady=(2, 6))
        ttk.Label(topo, text="v%s  •  monta a pasta do PS5 a partir da SUA cópia do jogo. "
                             "Nunca compartilhe a pasta gerada." % VERSAO, style="Sub.TLabel").pack(anchor="center")

        g = ttk.Frame(f)
        g.pack(fill="x")
        g.columnconfigure(1, weight=1)
        self.nup = tk.StringVar(value=c.get("nup", ""))
        self.out = tk.StringVar(value=c.get("out", os.path.join(os.path.expanduser("~"), "StarFoxPS5")))
        nomes = [n for n, _ in IDIOMAS]
        cod = c.get("idioma", "pt-BR")
        self.idioma = tk.StringVar(value=next((n for n, k in IDIOMAS if k == cod), nomes[0]))
        self._linha(g, 0, "Cópia do jogo (.nup)", self.nup, self._escolher_nup)
        self._linha(g, 1, "Pasta de saída", self.out, self._escolher_out)
        ttk.Label(g, text="Idioma do jogo").grid(row=2, column=0, sticky="w", pady=6, padx=(0, 10))
        self.cb = ttk.Combobox(g, textvariable=self.idioma, values=nomes, state="readonly", width=28)
        self.cb.grid(row=2, column=1, sticky="w", pady=6)
        ttk.Label(f, text="Precisa de: Star Fox (Switch 2) com a atualização 2.0.0 em .nup, ~8 GB livres. "
                          "Leva de 10 a 60 minutos (depende do PC).", style="Sub.TLabel").pack(anchor="w", pady=(6, 10))

        b = ttk.Frame(f)   # os três botões do mesmo tamanho, na mesma linha, centralizados
        b.pack(anchor="center", pady=(4, 12))
        self.go = ttk.Button(b, text="Iniciar Builder", style="Go.TButton", width=20, command=self.iniciar)
        self.cancel = ttk.Button(b, text="Cancelar", style="Bt.TButton", width=20, command=self.cancelar, state="disabled")
        self.abrir = ttk.Button(b, text="Abrir pasta gerada", style="Bt.TButton", width=20, command=self.abrir_pasta,
                                state="disabled")
        for i, w in enumerate((self.go, self.cancel, self.abrir)):
            w.grid(row=0, column=i, padx=6)

        self.lbl = ttk.Label(f, text="Pronto.", style="Step.TLabel")
        self.lbl.pack(anchor="w")
        self.bar = ttk.Progressbar(f, maximum=1000, style="Horizontal.TProgressbar")
        self.bar.pack(fill="x", pady=6)
        self.tempo = ttk.Label(f, text="", style="Sub.TLabel")
        self.tempo.pack(anchor="w")
        lf = tk.Frame(f, bg=PANEL)
        lf.pack(fill="both", expand=True, pady=(8, 0))
        self.log = tk.Text(lf, bg=PANEL, fg="#C9D1D9", insertbackground=FG, relief="flat", font=("Consolas", 9),
                           wrap="none", height=14, state="disabled")
        sb = ttk.Scrollbar(lf, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        self.log.tag_configure("err", foreground=ERR)
        self.protocol("WM_DELETE_WINDOW", self.fechar)
        self.after(150, self.bombear)

    def _linha(self, g, r, txt, var, cmd):
        ttk.Label(g, text=txt).grid(row=r, column=0, sticky="w", pady=6, padx=(0, 10))
        ttk.Entry(g, textvariable=var).grid(row=r, column=1, sticky="ew", pady=6)
        ttk.Button(g, text="Escolher…", command=cmd).grid(row=r, column=2, padx=(8, 0), pady=6)

    def _escolher_nup(self):
        p = filedialog.askopenfilename(title="Cópia do Star Fox (.nup)", filetypes=[("Cópia do jogo", "*.nup"), ("Todos", "*.*")])
        if p:
            self.nup.set(os.path.normpath(p))

    def _escolher_out(self):
        p = filedialog.askdirectory(title="Pasta onde criar PPSA99201")
        if p:
            self.out.set(os.path.normpath(p))

    def escrever(self, txt, tag=None):
        self.log.configure(state="normal")
        self.log.insert("end", txt + "\n", tag or ())
        self.log.see("end")
        self.log.configure(state="disabled")
        if self.logf:
            self.logf.write(txt + "\n")
            self.logf.flush()

    # ------------------------------------------------------------------------------------------ build
    def iniciar(self):
        nup, out = self.nup.get().strip().strip('"'), self.out.get().strip().strip('"')
        if not os.path.isfile(nup):
            messagebox.showerror("StarFox PS5 Builder", "Escolha a sua cópia do jogo (.nup).")
            return
        if not out:
            messagebox.showerror("StarFox PS5 Builder", "Escolha a pasta de saída.")
            return
        if re.search(r"[^\x00-\x7F]", out):
            messagebox.showerror("StarFox PS5 Builder", "Use uma pasta de saída sem acentos nem caracteres especiais "
                                                        "(por exemplo C:\\StarFoxPS5).")
            return
        cod = dict(IDIOMAS)[self.idioma.get()]
        salvar({"nup": nup, "out": out, "idioma": cod})
        os.makedirs(out, exist_ok=True)
        self.logf = open(os.path.join(out, "starfox-ps5-build.log"), "w", encoding="utf-8")
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.lotes, self.etapa, self.frac, self.saida, self.t0 = {}, 0, 0.0, None, time.time()
        self.bar["value"] = 0
        for w in (self.go, self.cb):
            w.configure(state="disabled")
        self.cancel.configure(state="normal")
        self.abrir.configure(state="disabled")
        cmd = [os.path.join(PY, "python.exe"), "-X", "utf8", "-u", os.path.join(HERE, "pipeline.py"),
               "--game", nup, "--out", out, "--language", cod]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                     errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self._ler, args=(self.proc,), daemon=True).start()

    def _ler(self, p):
        for linha in p.stdout:
            self.q.put(linha.rstrip("\n"))
        self.q.put(("FIM", p.wait()))

    def bombear(self):
        try:
            while True:
                item = self.q.get_nowait()
                if isinstance(item, tuple):
                    self.terminou(item[1])
                else:
                    self.linha(item)
        except queue.Empty:
            pass
        if self.t0 and self.proc:
            s = int(time.time() - self.t0)
            self.tempo.configure(text="Tempo: %d min %02d s" % (s // 60, s % 60))
        self.after(150, self.bombear)

    def total(self):
        feito = sum(PESOS[:max(0, self.etapa - 1)]) + (PESOS[self.etapa - 1] * self.frac if self.etapa else 0)
        self.bar["value"] = int(1000 * feito / sum(PESOS))

    def linha(self, s):
        m = re.match(r"@@step (\d+) (\d+) (.*)", s)
        if m:
            self.etapa, self.frac = int(m.group(1)), 0.0
            self.lbl.configure(text="Etapa %s de %s: %s…" % (m.group(1), m.group(2), m.group(3)))
            self.escrever("== " + m.group(3))
            self.total()
            return
        m = re.match(r"@@progress ([\d.]+)", s)
        if m:
            if self.etapa != 3:
                self.frac = float(m.group(1))
                self.total()
            return
        if s.startswith("@@done "):
            self.saida = s[7:].strip()
            return
        if s.startswith("@@error "):
            self.escrever("ERRO: " + s[8:], "err")
            return
        m = re.search(r"(\w+): (\d+)/(\d+) batches compiled", s)
        if m and self.etapa == 3:
            self.lotes[m.group(1)] = int(m.group(2))
            self.frac = min(1.0, sum(self.lotes.values()) / LOTES)
            self.total()
        self.escrever(s)

    def terminou(self, rc):
        self.proc = None
        for w in (self.go, self.cb):
            w.configure(state="normal")
        self.cancel.configure(state="disabled")
        if rc == 0 and self.saida:
            self.bar["value"] = 1000
            self.lbl.configure(text="Pronto! Pasta gerada.")
            self.abrir.configure(state="normal")
            self.escrever("")
            self.escrever("COMO INSTALAR NO PS5:")
            self.escrever("  1. Copie a pasta %s para /data/homebrew no PS5." % self.saida)
            self.escrever("  2. Coloque a sua cópia do jogo (.nup) dentro dela, ou numa pasta starfox-ps5")
            self.escrever("     no SSD interno, na M.2 ou no HD USB (exFAT). O jogo acha sozinho.")
            self.escrever("  3. Abra o jogo. A 1ª abertura prepara os shaders e demora mais.")
            messagebox.showinfo("StarFox PS5 Builder", "Pasta gerada:\n%s\n\nCopie-a para /data/homebrew no PS5 e coloque "
                                "a sua cópia do jogo (.nup) nela ou numa pasta starfox-ps5 de qualquer disco." % self.saida)
        else:
            self.lbl.configure(text="Parou com erro. Veja o log abaixo (também em starfox-ps5-build.log).")
        if self.logf:
            self.logf.close()
            self.logf = None

    def cancelar(self):
        if self.proc and messagebox.askyesno("StarFox PS5 Builder", "Cancelar a geração? O que já foi compilado é "
                                                                    "reaproveitado na próxima vez."):
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.proc.pid)], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.escrever("Cancelado.", "err")

    def abrir_pasta(self):
        if self.saida and os.path.isdir(self.saida):
            os.startfile(os.path.dirname(self.saida))

    def fechar(self):
        if self.proc:
            if not messagebox.askyesno("StarFox PS5 Builder", "A geração está em andamento. Cancelar e sair?"):
                return
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.proc.pid)], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
