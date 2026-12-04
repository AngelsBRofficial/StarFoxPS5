"""Monta a pasta distribuível do StarFox PS5 Builder (uso do desenvolvedor, no PC do AngelsBR).

  <python do instalador de PC> builder\\make_kit.py [--out D:\\StarFoxPS5\\dist\\StarFoxPS5Builder]

Junta o que NÃO vem do jogo: o runtime do port já compilado (objetos do build de release), o kit do PS5 (sdk, link,
bibliotecas, ferramentas Windows), o recompilador, os scripts de shader, Python e glslang, a arte do port e o modelo do
link. Nenhum arquivo do jogo entra: o builder do jogador recompila tudo a partir da cópia dele.
Pré-requisito: build/ps5_release feito (ps5_port/prepare_release.py).
"""
import argparse
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # D:\StarFoxPS5
WSL_KIT = r"\\wsl.localhost\Ubuntu-24.04\home\angelsbr\starfox-ps5-kit"     # kit Linux (sdk, link, lib, obj)
PC = r"D:\SWITCH 2\JOGOS NINTENDO SWITCH 2\StarFox"                          # instalador de PC: python, glslang, nup/nso
ZELDA_TOOLS = r"D:\SWITCH 2\ZELDA PS5\NOVO\PS5LongshotPlusBuilder-Windows-x64\tools"   # clang/lld/nm/ps5-native-tool .exe
RELEASE = os.path.join(ROOT, "build", "ps5_release")


def copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def tree(src, dst, ignore=None):
    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=ignore)


SYS_PY = r"C:\Python313"   # Python 3.13 do sistema: fonte do tkinter (o Python embutido do instalador não o tem)


def add_tkinter(py):
    """Janela do builder (app/gui.pyw): tkinter + Tcl/Tk do Python 3.13 do sistema no Python embutido (mesma 3.13)."""
    for f in ("_tkinter.pyd", "tcl86t.dll", "tk86t.dll", "zlib1.dll"):
        copy(os.path.join(SYS_PY, "DLLs", f), os.path.join(py, f))
    tree(os.path.join(SYS_PY, "Lib", "tkinter"), os.path.join(py, "Lib", "site-packages", "tkinter"),
         ignore=shutil.ignore_patterns("__pycache__", "test"))
    for d in ("tcl8.6", "tk8.6"):
        tree(os.path.join(SYS_PY, "tcl", d), os.path.join(py, "tcl", d))


def write_launchers(out):
    """Duplo clique: StarFoxPS5Builder.cmd abre a janela (pythonw, sem console) e LEIA-ME.txt."""
    open(os.path.join(out, "StarFoxPS5Builder.cmd"), "w", newline="\r\n").write(
        '@echo off\r\nstart "" "%~dp0python\\pythonw.exe" "%~dp0app\\gui.pyw"\r\n')
    open(os.path.join(out, "LEIA-ME.txt"), "w", encoding="utf-8", newline="\r\n").write(
        "StarFox PS5 Builder — por AngelsBR\n\n"
        "Monta a pasta do Star Fox para o PS5 a partir da SUA cópia do jogo. O programa não contém nada do jogo.\n\n"
        "Precisa de: Windows 10/11 64 bits; Star Fox (Nintendo Switch 2) com a atualização 2.0.0, em .nup\n"
        "(StarFox [0400E88025B1A000][v131072].nup); ~8 GB livres; 30 a 60 minutos.\n\n"
        "1. Extraia esta pasta num caminho sem acentos (ex.: C:\\StarFoxPS5Builder), fora de Arquivos de Programas.\n"
        "2. Abra StarFoxPS5Builder.cmd. Escolha a cópia (.nup), a pasta de saída e o idioma; clique em Gerar.\n"
        "3. No fim, copie a pasta PPSA99201 gerada para /data/homebrew no PS5.\n"
        "4. Coloque a sua cópia do jogo (.nup) em um destes lugares; o jogo acha sozinho:\n"
        "   - dentro da pasta PPSA99201 (qualquer nome .nup);\n"
        "   - numa pasta starfox-ps5 na raiz do SSD interno (/data), da unidade M.2 ou do HD/pendrive USB\n"
        "     (qualquer nome .nup; ex.: starfox-ps5/game.nup);\n"
        "   - solto na raiz do disco, com nome começando por StarFox ou contendo 0400E88025B1A000.\n"
        "   HD/pendrive formatado no PC: use exFAT. Subpastas não são procuradas. Deixe só uma cópia do jogo.\n"
        "5. Abra o jogo no PS5. A 1ª abertura prepara os shaders e demora mais.\n\n"
        "A pasta gerada é feita da sua cópia: nunca a compartilhe.\n"
        "Sem janela: StarFoxPS5Builder-cli.cmd --game <cópia.nup> --out <pasta> --language pt-BR\n"
        "Licenças em licencas\\ ; fontes do port (GPL) em fontes\\.\n")


def main():
    if sys.argv[1:2] == ["--add-tkinter"]:   # (aplicar numa pasta já montada)
        add_tkinter(sys.argv[2])
        return
    if sys.argv[1:2] == ["--launchers"]:
        write_launchers(sys.argv[2])
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "dist", "StarFoxPS5Builder"))
    a = ap.parse_args()
    out = a.out
    if os.path.exists(out):
        sys.exit("a pasta de saída já existe (apague ou renomeie): " + out)
    print("montando", out)

    # ---- modelo do link (a partir do link real do build de release) e objetos do runtime ----
    rsp = open(os.path.join(RELEASE, "loader.rsp"), encoding="utf-8").read()
    objs = []
    def runtime_obj(m):
        objs.append(m.group(1))
        return '"{RUNTIME}/' + os.path.basename(m.group(1)) + '"'
    rsp = re.sub(r'^"(/mnt/d/StarFoxPS5/build/(?:ps5_runtime_v005f|ps5_release)/[^"/]+\.o)"$', runtime_obj, rsp, flags=re.M)
    rsp = rsp.replace('"/mnt/d/StarFoxPS5/build/ps5_native_v005g/app-symbols.map"', '"{RUNTIME}/app-symbols.map"')
    rsp = rsp.replace('"-Map=/mnt/d/StarFoxPS5/build/ps5_release/loader.map"', '"-Map={OUT}/eboot.map"')
    rsp = rsp.replace('"/mnt/d/StarFoxPS5/build/ps5_release/loader-pie.elf"', '"{OUT}/eboot-pie.elf"')
    rsp = rsp.replace("/mnt/d/StarFoxPS5/recomp/build/full", "{GAME}").replace("/home/angelsbr/starfox-ps5-kit", "{SDK}")
    resto = sorted(set(re.findall(r'(/mnt/[^"]+|/home/[^"]+)', rsp)))
    if resto:
        sys.exit("caminhos absolutos restantes no modelo do link: %s" % resto[:5])
    if len(objs) != 38 or rsp.count("{GAME}/") != 908:   # 29 do runtime base + 9 recompilados no release
        sys.exit("modelo do link inesperado: %d objetos do runtime, %d do jogo" % (len(objs), rsp.count("{GAME}/")))
    rdir = os.path.join(out, "runtime")
    os.makedirs(rdir)
    open(os.path.join(rdir, "link.rsp"), "w", encoding="utf-8", newline="\n").write(rsp)
    nomes = set()
    for o in objs:
        b = os.path.basename(o)
        if b in nomes:
            sys.exit("objeto do runtime com nome repetido: " + b)
        nomes.add(b)
        copy(o.replace("/mnt/d/StarFoxPS5", ROOT).replace("/", os.sep), os.path.join(rdir, b))
    copy(os.path.join(ROOT, "build", "ps5_native_v005g", "app-symbols.map"), os.path.join(rdir, "app-symbols.map"))
    print("runtime: %d objetos + modelo do link" % len(objs))

    # ---- kit do PS5: só as partes usadas (sdk, link, app_crt.o, bibliotecas do link, libc.prx) + ferramentas Windows ----
    kit = os.path.join(out, "ps5kit", "kit")
    for f in ("kit.json", "NOTICE.md"):
        copy(os.path.join(WSL_KIT, "kit", f), os.path.join(kit, f))
    tree(os.path.join(WSL_KIT, "kit", "sdk"), os.path.join(kit, "sdk"))
    tree(os.path.join(WSL_KIT, "kit", "link"), os.path.join(kit, "link"))
    copy(os.path.join(WSL_KIT, "kit", "obj", "app_crt.o"), os.path.join(kit, "obj", "app_crt.o"))
    for rel in sorted(set(re.findall(r'\{SDK\}/kit/(lib/[^"]+)', rsp))):
        copy(os.path.join(WSL_KIT, "kit", *rel.split("/")), os.path.join(kit, *rel.split("/")))
    tree(ZELDA_TOOLS, os.path.join(out, "ps5kit", "tools"))
    print("kit do PS5 e ferramentas Windows")

    # ---- recompilador, scripts de shader, nup/nso ----
    rc = os.path.join(out, "recomp")
    for f in ("build.py", "fullbuild.py", "plateforme.py", "recomp.py", "hooks.txt", "lots.txt", "VERSION"):
        if os.path.exists(os.path.join(ROOT, "recomp", f)):
            copy(os.path.join(ROOT, "recomp", f), os.path.join(rc, f))
    tree(os.path.join(ROOT, "recomp", "a64"), os.path.join(rc, "a64"), ignore=shutil.ignore_patterns("__pycache__"))
    for f in os.listdir(os.path.join(ROOT, "recomp", "runtime")):
        if f.endswith(".h"):
            copy(os.path.join(ROOT, "recomp", "runtime", f), os.path.join(rc, "runtime", f))
    for f in ("glsl.py", "nvshader.py", "romfs_shaders.py", "sass.py", "shaderc.py"):
        copy(os.path.join(ROOT, "recomp", "shaders", f), os.path.join(rc, "shaders", f))
    for f in ("nup.py", "nso.py"):
        copy(os.path.join(PC, "tools", f), os.path.join(out, "tools", f))
    print("recompilador e shaders")

    # ---- Python e glslang (do instalador de PC) ----
    tree(os.path.join(PC, "outils", "python"), os.path.join(out, "python"), ignore=shutil.ignore_patterns("__pycache__"))
    add_tkinter(os.path.join(out, "python"))
    tree(os.path.join(PC, "outils", "glslang"), os.path.join(out, "glslang"))

    # ---- arte do port e módulo do sistema ----
    for f in ("param.json", "icon0.png", "pic0.dds", "pic1.dds"):
        copy(os.path.join(ROOT, "ps5_port", "v005h_template", f), os.path.join(out, "title", "sce_sys", f))
    copy(os.path.join(WSL_KIT, "kit", "title", "sce_module", "libc.prx"), os.path.join(out, "title", "sce_module", "libc.prx"))
    tree(os.path.join(ROOT, "builder", "arte"), os.path.join(out, "arte"))   # peças da tela de carregamento (loading.bin)

    # ---- programa, fontes (GPL) e licenças ----
    tree(os.path.join(ROOT, "builder", "app"), os.path.join(out, "app"), ignore=shutil.ignore_patterns("__pycache__"))
    tree(os.path.join(ROOT, "recomp", "runtime"), os.path.join(out, "fontes", "runtime"),
         ignore=shutil.ignore_patterns("__pycache__", "*.o", "*.obj"))
    tree(os.path.join(ROOT, "ps5_port"), os.path.join(out, "fontes", "ps5_port"),
         ignore=shutil.ignore_patterns("__pycache__", "*.o", "*.dds", "*.png"))
    tree(os.path.join(ROOT, "recomp", "licences"), os.path.join(out, "licencas"))
    write_launchers(out)
    open(os.path.join(out, "StarFoxPS5Builder-cli.cmd"), "w", newline="\r\n").write(
        '@echo off\r\n"%~dp0python\\python.exe" -X utf8 -u "%~dp0app\\pipeline.py" %*\r\n')
    total = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
    print("pronto: %s (%d MB)" % (out, total >> 20))


if __name__ == "__main__":
    main()
