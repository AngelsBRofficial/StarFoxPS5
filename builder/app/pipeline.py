"""StarFox PS5 Builder (AngelsBR): a pasta do jogo para o PS5, feita no PC a partir da cópia do próprio jogador.

  python pipeline.py --game <StarFox ... [v131072].nup> --out <pasta> [--language pt-BR] [--jobs N]

Passos (cada um refeito só se faltar o seu resultado):
  1. verificar  a cópia é Star Fox 2.0.0 (v131072): SHA-256 dos executáveis no índice do .nup
  2. extrair    executáveis (exefs) do .nup e imagens de memória dos módulos (work/*.bin)
  3. recompilar código ARM64 do jogo -> C++ -> objetos do PS5 (clang do kit), ~30–60 min
  4. ligar      objetos do jogo + runtime pronto do port -> eboot.bin assinado (ld.lld, ps5-native-tool)
  5. shaders    todos os shaders do jogo (pacotes do romfs + arquivo VIPR) -> SPIR-V (glslang), ~1 min
  6. pasta      <out>/PPSA99201 pronta: copiar para /data/homebrew no PS5 e colocar o game.nup dentro dela

Nada do que sai daqui pode ser compartilhado: é feito da cópia do jogador. O builder não contém nada do jogo.
Linhas "@@" são para a janela: "@@step <n> <total> <nome>", "@@progress <0-1>", "@@done <pasta>", "@@error <texto>".
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                      # pasta do builder
KIT = os.path.join(ROOT, "ps5kit")                # kit/ (sdk, link, lib, obj) + tools/bin (Windows)
RUNTIME = os.path.join(ROOT, "runtime")           # objetos do runtime do port + link.rsp (modelo) + app-symbols.map
RECOMP = os.path.join(ROOT, "recomp")
FULL = os.path.join(RECOMP, "build", "full")      # objetos do jogo (fullbuild)
TOOLS = os.path.join(ROOT, "tools")               # nup.py, nso.py
TITLE = os.path.join(ROOT, "title")               # sce_sys (arte do port), sce_module
EXE = ".exe" if os.name == "nt" else ""
TITLE_ID = "PPSA99201"
APP = "/data/homebrew/" + TITLE_ID                # pasta no console (lida pelo caminho real, não /app0)
TITRE, VERSION = 0x0400E88025B1A000, 131072
MODULES = ["main", "subsdk0", "subsdk1", "subsdk2", "subsdk3", "sdk"]
EXEFS = {   # SHA-256 dos executáveis do patch 2.0.0 (mesmos do instalador de PC, recomp/launcher/preparer.py)
    "main": "37466c29a0ce6261656b98670e6977fd7a6cfffe3ba4b411022313d694802716",
    "sdk": "f306d21b0507dce55bd5c8c9a9fa48ffbf11f3cdc246c9fe78079895241546c9",
    "subsdk0": "ab06fd16da9921d25a2196276ad523b510607625e257c03f7b5a4a7ca2b33c4c",
    "subsdk1": "409ed2912dda8737a3dd9753c2d34c16544dff7c863b36e2647b66f5eb337f49",
    "subsdk2": "517e7eb922bbe312740b9e4af4eab01aeeec6d5b230b5fa9ef28fcd897ed18d8",
    "subsdk3": "164f09d5abfc3a31df47e2665087aabbf704943286806d1a5b685de675a22cd8",
}
LANGS = ("auto", "pt-BR", "pt", "en-US", "en-GB", "es", "es-419", "fr", "de", "it", "nl", "ja", "ko", "zh-Hans", "zh-Hant")
STEPS = ["Verificando a cópia", "Extraindo os executáveis", "Recompilando o jogo para o PS5", "Gerando o eboot.bin",
         "Gerando os shaders", "Montando a pasta do jogo"]


class Stop(Exception):
    pass


def say(text):
    print(text, flush=True)


def step(n):
    say("@@step %d %d %s" % (n, len(STEPS), STEPS[n - 1]))


def run(cmd, env=None, cwd=None, what=None, quiet=False):
    """Roda um programa; a saída vai ao log (as linhas "@progres" do fullbuild viram progresso da janela)."""
    p = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, cwd=cwd,
                         text=True, encoding="utf-8", errors="replace")
    tail = []
    for line in p.stdout:
        line = line.rstrip()
        tail = (tail + [line])[-30:]
        if not quiet:
            say("  " + line[:300])
    if p.wait():
        raise Stop("%s falhou (código %d): %s" % (what or os.path.basename(str(cmd[0])), p.returncode,
                                                  " | ".join(tail[-3:])))
    return "\n".join(tail)


def py_env(extra=None):
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([TOOLS, RECOMP, os.path.join(RECOMP, "shaders")])
    env["PYTHONUTF8"] = "1"
    env.update(extra or {})
    return env


# ---------------------------------------------------------------------------------------------- 1. verificar
def open_copy(game):
    sys.path.insert(0, TOOLS)
    import nup
    try:
        n = nup.Nup(game)
    except Exception as e:  # noqa: BLE001
        raise Stop("este arquivo não é uma cópia .nup legível (%s)" % e)
    idx = next((i for i, c in enumerate(n.contents)
                if c["type"] == 1 and (c["title_id"] & ~0xFFF) == TITRE and c.get("version") == VERSION), None)
    if idx is None:
        raise Stop("cópia não reconhecida: é preciso Star Fox (0400E88025B1A000) com a atualização 2.0.0 (v131072)")
    files = {p: fi for p, fi in n.walk(idx)}
    return n, idx, files


def verify(n, files):
    step(1)
    for m, want in EXEFS.items():
        fi = files.get("exefs/" + m)
        if fi is None:
            raise Stop("exefs/%s ausente na cópia" % m)
        h = fi["sha256"].hex() if isinstance(fi["sha256"], (bytes, bytearray)) else str(fi["sha256"])
        if h != want:
            raise Stop("exefs/%s não é o da versão 2.0.0 (cópia modificada ou outra versão)" % m)
    dz = files.get("romfs/data.zip")
    if dz is None or dz["compressed"]:
        raise Stop("romfs/data.zip ausente ou em formato inesperado")
    say("cópia: Star Fox 2.0.0 (v131072), executáveis conferidos")


# ---------------------------------------------------------------------------------------------- 2. extrair
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def extract(n, files, work):
    step(2)
    exefs = os.path.join(work, "extracted", "patch_v131072", "exefs")
    os.makedirs(exefs, exist_ok=True)
    os.makedirs(os.path.join(work, "work"), exist_ok=True)
    for k, m in enumerate(MODULES):
        dst = os.path.join(exefs, m)
        if not (os.path.exists(dst) and sha256_file(dst) == EXEFS[m]):
            say("exefs/" + m)
            if n.extract(files["exefs/" + m], dst, verify=True) is False:
                raise Stop("exefs/%s: SHA-256 diferente após extrair (cópia danificada?)" % m)
        img = os.path.join(work, "work", m + ".bin")
        if not (os.path.exists(img) and os.path.getmtime(img) >= os.path.getmtime(dst)):
            run([sys.executable, "-X", "utf8", os.path.join(TOOLS, "nso.py"), "unpack", dst, img], env=py_env(),
                what="nso.py " + m, quiet=True)
        say("@@progress %.3f" % ((k + 1) / len(MODULES)))


# ---------------------------------------------------------------------------------------------- 3. recompilar
def recompile(work, jobs):
    step(3)
    env = py_env({"STARFOX_PS5_KIT": KIT, "STARFOX_INPUT_ROOT": work})
    order = ["subsdk3", "subsdk0", "subsdk1", "subsdk2", "sdk", "main"]   # (main por último: o maior)
    for k, m in enumerate(order):
        say("@@progress %.3f" % (k / len(order)))
        say("módulo " + m)
        run([sys.executable, "-X", "utf8", "-u", os.path.join(HERE, "recompile.py"), m, str(jobs)], env=env, cwd=RECOMP,
            what="recompilação de " + m)
    say("@@progress 1")


# ---------------------------------------------------------------------------------------------- 4. ligar
def link(work):
    step(4)
    kit, tools = os.path.join(KIT, "kit"), os.path.join(KIT, "tools", "bin")
    out = os.path.join(work, "link")
    os.makedirs(out, exist_ok=True)
    pie, native, fself = (os.path.join(out, x) for x in ("eboot-pie.elf", "eboot-native.elf", "eboot.bin"))
    slash = lambda p: p.replace("\\", "/")
    rsp = open(os.path.join(RUNTIME, "link.rsp"), encoding="utf-8").read()
    rsp = (rsp.replace("{SDK}", slash(KIT)).replace("{RUNTIME}", slash(RUNTIME)).replace("{GAME}", slash(FULL))
              .replace("{OUT}", slash(out)))
    faltam = [p for p in re.findall(r'^"([^"]+\.o)"$', rsp, re.M) if not os.path.exists(p)]
    if faltam:
        raise Stop("objeto ausente para o link (%d): %s" % (len(faltam), faltam[0]))
    open(os.path.join(out, "link.rsp"), "w", encoding="utf-8", newline="\n").write(rsp)
    run([os.path.join(tools, "ld.lld" + EXE), "@" + os.path.join(out, "link.rsp")], what="ld.lld", quiet=True)
    exported = set(open(os.path.join(kit, "link", "exported.txt"), encoding="utf-8").read().split())
    nm = subprocess.run([os.path.join(tools, "llvm-nm" + EXE), "-D", "--undefined-only", pie], capture_output=True,
                        text=True)
    unknown = [l.split()[-1] for l in nm.stdout.splitlines() if len(l.split()) == 2
               and l.split()[-1].split("@")[0] not in exported]
    if unknown:
        raise Stop("imports desconhecidos no executável: %s" % unknown[:10])
    nt = os.path.join(tools, "ps5-native-tool" + EXE)
    run([nt, "link", "--in", pie, "--out", native, "--stub-dir", os.path.join(kit, "sdk", "target", "lib"),
         "--stub", os.path.join(kit, "lib", "stubs", "libSceAgc.so"), "--stub", os.path.join(kit, "lib", "stubs", "libSceAgcDriver.so"),
         "--module-sdk", "0x02000009", "--companion-sdk", "0x08050001", "--file-name", "eboot.elf"], what="ps5-native-tool link",
        quiet=True)
    run([nt, "self", "--sign", "--in", native, "--out", fself, "--magic", "0x1D3D154F"], what="assinatura", quiet=True)
    insp = run([nt, "self", "--inspect", "--file", fself], what="conferência do eboot.bin", quiet=True)
    if not re.search(r"^integrity:\s+valid\s*$", insp, re.M):
        raise Stop("eboot.bin: integridade não confere")
    say("eboot.bin: %d MB, integridade válida" % (os.path.getsize(fself) >> 20))
    return fself


# ---------------------------------------------------------------------------------------------- 5. shaders
def shaders(game, work, jobs):
    step(5)
    dump, cache = os.path.join(work, "shaders"), os.path.join(work, "shader_cache")
    os.makedirs(dump, exist_ok=True)
    os.makedirs(cache, exist_ok=True)
    gdir = os.path.join(ROOT, "glslang")
    glslang = next((os.path.join(d, f) for d, _, fs in os.walk(gdir) for f in fs
                    if f.lower() in ("glslangvalidator" + EXE, "glslang" + EXE)), None)
    if not glslang:
        raise Stop("glslang não encontrado em " + gdir)
    env = py_env({"RECOMP_GLSLANG": glslang})
    sh = os.path.join(RECOMP, "shaders")
    run([sys.executable, "-X", "utf8", "-u", os.path.join(sh, "romfs_shaders.py"), "--nup", game, "--out", dump], env=env,
        what="extração dos shaders")
    say("@@progress 0.2")
    run([sys.executable, "-X", "utf8", "-u", os.path.join(sh, "shaderc.py"), "--dump", dump, "--out", cache, "-j", str(jobs)],
        env=env, what="tradução dos shaders")
    n = len([f for f in os.listdir(cache) if f.endswith(".spv")])
    if n < 2300:
        raise Stop("só %d shaders gerados (esperado ~2380)" % n)
    say("shaders: %d" % n)
    return cache


# ---------------------------------------------------------------------------------------------- 6. pasta do jogo
def manifest(n, idx, work):
    sys.path.insert(0, RECOMP)
    os.environ["STARFOX_INPUT_ROOT"] = work
    from a64.module import Module
    lines = ["# StarFox PS5 (AngelsBR): módulos e romfs; o game.nup fica na pasta do jogo"]
    for m in MODULES:
        mod = Module.from_work(m)
        lines.append("%s 0x%x 0x%x 0x%x 0x%x %s/work/%s.bin" % (m, mod.base, mod.text_size, mod.ro_off, mod.data_off, APP, m))
    lines.append("nup %s/game.nup" % APP)
    for p, fi in n.walk(idx):
        if p in ("romfs/data.zip", "romfs/veclipse_build.cvar") and not fi["compressed"]:
            lines.append("romfs 0x%x 0x%x %s" % (fi["offset"], fi["size"], p[len("romfs/"):]))
    if len(lines) != 1 + len(MODULES) + 1 + 2:
        raise Stop("manifesto incompleto (romfs inesperado)")
    return "\n".join(lines) + "\n"


TEXTO_PREPARO = {   # tela da 1ª abertura (runtime: vk_render.cpp tela_preparo)
    "pt": ("Preparando o jogo para a primeira execução…",
           "Isso só acontece na primeira vez (e depois de atualizar o jogo). Não feche o jogo."),
    "en": ("Preparing the game for its first launch…",
           "This only happens the first time (and after an update). Please don't close the game."),
    "es": ("Preparando el juego para el primer inicio…",
           "Solo ocurre la primera vez (y después de actualizar). No cierres el juego."),
    "fr": ("Préparation du jeu pour le premier lancement…",
           "Cela n'arrive que la première fois (et après une mise à jour). Ne fermez pas le jeu."),
    "de": ("Das Spiel wird für den ersten Start vorbereitet…",
           "Das passiert nur beim ersten Mal (und nach einem Update). Bitte das Spiel nicht schließen."),
    "it": ("Preparazione del gioco per il primo avvio…",
           "Succede solo la prima volta (e dopo un aggiornamento). Non chiudere il gioco."),
}


ARTE = os.path.join(ROOT, "arte")
IDIOMAS_TELA = ["pt", "en", "es", "fr", "de", "it"]   # ordem = índice de idioma nas flags do loading.bin (vk_render.cpp)   # peças da tela de carregamento (arte do AngelsBR, PNG com transparência)


def loading_bin(path, lang, arte=ARTE):
    """loading.bin (runtime: vk_render.cpp tp_init): a tela de carregamento de toda abertura, em peças já compostas
    sobre o fundo preto, para o PS5 só copiar (blit, sem shader). Tela de referência 1920x1080.
    "SFL2", u32 W, u32 H, 16 bytes de paleta RGBA (fundo, trilho, barra, livre), i32 barra x y w h, u32 peças;
    por peça: i32 x y, u32 w h quadros flags, quadros*w*h RGBA sRGB (os quadros empilhados na vertical; animação a
    20 quadros/s em laço). flags: bit 0 = só na preparação da 1ª abertura; bits 8-15 = idioma (0 = todos; senão
    1 + índice em IDIOMAS_TELA). Os textos vão nos 6 idiomas: o PS5 escolhe pelo recomp.ini a cada abertura (o idioma
    pode mudar pelo menu do jogo); `lang` não muda mais o arquivo (mantido por compatibilidade)."""
    import struct
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    W, H = 1920, 1080

    def abrir(nome):   # recorte justo da parte visível
        im = Image.open(os.path.join(arte, nome)).convert("RGBA")
        return im.crop(im.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox())

    def escala(im, w=None, h=None):
        s = (w / im.width) if w else (h / im.height)
        return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)

    def sobre_preto(im):
        a = np.asarray(im, np.float32) / 255.0
        rgb = a[..., :3] * a[..., 3:4]
        return np.dstack([rgb, np.ones(rgb.shape[:2], np.float32)])

    def u8(a):
        return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)

    pecas = []   # (x, y, w, h, quadros, flags, bytes)

    # raposa: brilho verde pulsando em volta e uma faixa de luz atravessando (32 quadros = 1,6 s)
    rap = escala(abrir("raposa.png"), w=485)
    M = 30
    base = Image.new("RGBA", (rap.width + 2 * M, rap.height + 2 * M), (0, 0, 0, 0))
    base.paste(rap, (M, M))
    alfa = np.asarray(base.getchannel("A"), np.float32) / 255.0
    halo = np.asarray(base.getchannel("A").filter(ImageFilter.GaussianBlur(14)), np.float32) / 255.0
    cor = sobre_preto(base)[..., :3]
    hh, ww = alfa.shape
    yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
    diag = xx + yy * 0.45
    N = 32
    quadros = []
    for i in range(N):
        pulso = 0.5 - 0.5 * np.cos(2 * np.pi * i / N)
        q = halo[..., None] * np.array([0.45, 1.0, 0.10], np.float32) * (0.25 + 0.45 * pulso) * (1 - alfa[..., None])
        q = q + cor * (0.92 + 0.08 * pulso)
        f = i / (N * 0.6)
        if f <= 1.0:   # faixa de luz nos primeiros 60% do laço
            centro = -80 + f * (ww + hh * 0.45 + 160)
            faixa = np.exp(-((diag - centro) / 38.0) ** 2) * 0.55
            q = q + (faixa * alfa)[..., None]
        quadros.append(np.dstack([u8(q), np.full((hh, ww), 255, np.uint8)]))
    pecas.append((960 - ww // 2, 292 - M, ww, hh, N, 0, np.concatenate(quadros).tobytes()))

    # assinatura, centralizada abaixo da raposa
    ass = escala(abrir("assinatura.png"), w=485)
    pecas.append((960 - ass.width // 2, 605, ass.width, ass.height, 1, 0, u8(sobre_preto(ass)).tobytes()))

    fontes = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    def fonte(nome, tam):
        try:
            return ImageFont.truetype(os.path.join(fontes, nome), tam)
        except OSError:
            return ImageFont.load_default(tam)
    for i, lg in enumerate(IDIOMAS_TELA):
        idf = (i + 1) << 8
        # "Carregando…" no idioma (sem a peça do idioma: inglês), no canto inferior direito
        nome = "carregando_%s.png" % lg
        txt = escala(abrir(nome if os.path.exists(os.path.join(arte, nome)) else "carregando_en.png"), h=79)
        pecas.append((1874 - txt.width, 1042 - txt.height, txt.width, txt.height, 1, idf, u8(sobre_preto(txt)).tobytes()))
        # 1ª abertura: aviso da preparação abaixo da barra
        t1, t2 = TEXTO_PREPARO[lg]
        av = Image.new("RGBA", (1300, 84), (0, 0, 0, 255))
        d = ImageDraw.Draw(av)
        for texto, f, c, y in ((t1, fonte("segoeuib.ttf", 30), (0xF0, 0xF6, 0xFC), 0),
                               (t2, fonte("segoeui.ttf", 22), (0x9A, 0xA4, 0x8C), 48)):
            d.text(((av.width - d.textlength(texto, font=f)) / 2, y), texto, font=f, fill=c + (255,))
        pecas.append((960 - av.width // 2, 712, av.width, av.height, 1, idf | 1, av.tobytes()))

    paleta = bytes([0, 0, 0, 255, 0x26, 0x2B, 0x1E, 255, 0x9C, 0xE0, 0x10, 255, 0, 0, 0, 255])
    with open(path, "wb") as fp:
        fp.write(b"SFL2" + struct.pack("<II", W, H) + paleta + struct.pack("<iiiiI", 718, 684, 485, 6, len(pecas)))
        for x, y, w, h, n, fl, dados in pecas:
            fp.write(struct.pack("<iiIIII", x, y, w, h, n, fl) + dados)


def title(n, idx, work, eboot, cache, out, lang):
    step(6)
    app = os.path.join(out, TITLE_ID)
    tmp = app + ".incompleto"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(tmp, "work"))
    shutil.copy2(eboot, os.path.join(tmp, "eboot.bin"))
    shutil.copytree(os.path.join(TITLE, "sce_sys"), os.path.join(tmp, "sce_sys"))
    shutil.copytree(os.path.join(TITLE, "sce_module"), os.path.join(tmp, "sce_module"))
    for m in MODULES:
        shutil.copy2(os.path.join(work, "work", m + ".bin"), os.path.join(tmp, "work", m + ".bin"))
    open(os.path.join(tmp, "manifest.txt"), "w", encoding="utf-8", newline="\n").write(manifest(n, idx, work))
    open(os.path.join(tmp, "recomp.ini"), "w", encoding="utf-8", newline="\n").write(
        "[display]\nresolution = 1080\nrefresh_rate = 60\ndlss = off\nfsr = off\n\n[game]\nlanguage = %s\n" % lang)
    shutil.copytree(cache, os.path.join(tmp, "shader_cache"))
    loading_bin(os.path.join(tmp, "loading.bin"), lang)
    open(os.path.join(tmp, "COLOQUE_O_game.nup_AQUI.txt"), "w", encoding="utf-8", newline="\r\n").write(
        "Copie esta pasta (%s) para /data/homebrew no PS5.\n"
        "Depois coloque a sua cópia do jogo (.nup) em UM destes lugares; o jogo acha sozinho:\n"
        "  - dentro desta pasta (%s/game.nup)\n"
        "  - numa pasta chamada exatamente starfox-ps5 (minúsculo, com hífen) na RAIZ do SSD interno (/data),\n"
        "    da unidade M.2 ou do HD/pendrive USB. Ex.: starfox-ps5/game.nup\n"
        "    (nesta pasta e na pasta do jogo o .nup pode ter qualquer nome)\n"
        "  - solto na raiz do disco: aí o nome precisa começar com StarFox ou conter 0400E88025B1A000\n"
        "    (ex.: StarFox [0400E88025B1A000][v131072].nup)\n"
        "Subpastas (ex.: Jogos/starfox-ps5) não são procuradas. Deixe só uma cópia do jogo.\n"
        "HD/pendrive formatado no PC: use exFAT.\n"
        "Esta pasta foi feita da sua cópia do jogo: não a compartilhe.\n" % (TITLE_ID, APP))
    if os.path.exists(app):   # (pasta de um build anterior: o save e os caches do console ficam no PS5, não aqui)
        shutil.rmtree(app)
    os.rename(tmp, app)
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(app) for f in fs)
    say("pasta: %s (%d MB, sem o game.nup)" % (app, size >> 20))
    return app


# ----------------------------------------------------------------------------------------------
def build(a):
    t0 = time.time()
    game, out = os.path.abspath(a.game), os.path.abspath(a.out)
    work = os.path.abspath(a.work or os.path.join(out, "starfox-ps5-work"))
    os.makedirs(work, exist_ok=True)
    free = shutil.disk_usage(work).free / 2**30
    say("StarFox PS5 Builder (AngelsBR): cópia %s; trabalho em %s (%.0f GB livres)" % (game, work, free))
    if free < 8:
        raise Stop("o disco da pasta de trabalho tem %.1f GB livres: o build precisa de ~8 GB" % free)
    if a.language not in LANGS:
        raise Stop("idioma inválido: %s" % a.language)
    n, idx, files = open_copy(game)
    verify(n, files)
    extract(n, files, work)
    recompile(work, a.jobs)
    eboot = link(work)
    cache = shaders(game, work, a.jobs)
    app = title(n, idx, work, eboot, cache, out, a.language)
    say("tempo total: %.0f min" % ((time.time() - t0) / 60))
    say("@@done " + app)


def main():
    ap = argparse.ArgumentParser(description="StarFox PS5 Builder: a pasta do PS5 a partir da sua cópia do jogo")
    ap.add_argument("--game", required=True, help="StarFox [0400E88025B1A000][v131072].nup")
    ap.add_argument("--out", required=True, help="pasta onde criar PPSA99201")
    ap.add_argument("--language", default="auto", help="idioma do jogo: " + ", ".join(LANGS))
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) - 1))
    ap.add_argument("--work", help="pasta de trabalho (padrão: <out>/starfox-ps5-work)")
    a = ap.parse_args()
    try:
        build(a)
    except Stop as e:
        say("@@error " + str(e))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
