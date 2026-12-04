#!/usr/bin/env python3
"""Release do StarFox PS5 (AngelsBR): o runtime do V0.0.6B, mas tudo numa pasta só, sem arquivos de teste.

  python3 ps5_port/prepare_release.py --sdk <kit> --game <pasta do jogo> [--language pt-BR]

Diferenças em relação à cadeia de diagnóstico (V0.0.5H..V0.0.6B):
  * pasta única no console: /data/homebrew/PPSA99201 (= /app0). O game.nup e os módulos (work/*.bin) são lidos pelo
    caminho real em /data, não por /app0 (mais lento: módulos a ~93 MB/s por /app0, game.nup a ~425 MB/s em /data);
  * sem /data/starfox-ps5: stage = 2 e pilha host = 4 MiB por padrão (stage.txt / host_stack_mb.txt opcionais, na pasta
    do jogo); diagnósticos (dump_after, trace_*, verbose) só se o arquivo existir na pasta do jogo;
  * log: /data/homebrew/PPSA99201/starfox.log (recriado a cada abertura);
  * recomp.ini com [game] language (--language; padrão auto = inglês no PS5).
Saída: build/ps5_release/PPSA99201 (sem o game.nup: o jogador o coloca dentro da pasta).
"""
import sys, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v006b as b  # noqa: F401  (cadeia h..6b)
import prepare_v005w as w
import prepare_v005r as r
import prepare_v005p as p
import prepare_v005l as l
import prepare_v005h as p5

APP = '/data/homebrew/PPSA99201'
LANGS = ('auto', 'fr', 'en-US', 'en-GB', 'de', 'es', 'es-419', 'it', 'nl', 'pt', 'pt-BR', 'ja', 'ko', 'zh-Hans', 'zh-Hant')

p5.OUT = p5.ROOT / 'build/ps5_release'
p.HLE_OS_OBJ = p5.OUT / 'hle_os_release.o'
r.MEM_OBJ = p5.OUT / 'memory_release.o'
w.EXTRA.clear()
w.EXTRA.update({name: p5.OUT / f'{name}_release.o' for name in ('vk_render', 'menu', 'svc_fs', 'loader')})
b.RUNTIME_OBJ = p5.OUT / 'runtime_release.o'
# kernel.cpp recompilado aqui (não o kernel_v005l.o de diagnóstico): pilha host padrão 4 MiB, arquivo na pasta do jogo
l.KERNEL_OBJ = p5.OUT / 'kernel_release.o'
l.KERNEL_NEW = l.KERNEL_NEW.replace('unsigned mb = 16;', 'unsigned mb = 4;').replace('/data/starfox-ps5/', APP + '/')

_prev_src = p5.source_text
def source_text(text):
    t = _prev_src(text)
    if t.count('/data/starfox-ps5/loader_v006b.log') != 2: raise RuntimeError('log: layout inesperado')
    t = t.replace('/data/starfox-ps5/loader_v006b.log', APP + '/starfox.log')   # log + marcador de início
    t = p5.replace_once(t, '    int k_stage = 0;', '    int k_stage = 2;   // release: jogo inicia sem stage.txt')
    t = p5.replace_once(t, 'g_logfile = fopen(logpath.c_str(), "a");', 'g_logfile = fopen(logpath.c_str(), "w");')
    t = t.replace('/data/starfox-ps5', APP)   # stage.txt, dump_after.txt, trace_*.txt, verbose.txt: opcionais
    if '/data/starfox-ps5' in t: raise RuntimeError('caminho de diagnóstico restante')
    return t
p5.source_text = source_text

_prev_manifest = p5.make_manifest
def make_manifest(game):
    m = _prev_manifest(game)
    if m.count('/app0/work/') != 6 or m.count('nup /data/starfox-ps5/game.nup') != 1:
        raise RuntimeError('manifest com layout inesperado')
    return m.replace('/app0/work/', APP + '/work/').replace('nup /data/starfox-ps5/game.nup', 'nup ' + APP + '/game.nup')
p5.make_manifest = make_manifest

if __name__ == '__main__':
    sdk, lang = None, 'auto'
    for i, a in enumerate(sys.argv):
        if a == '--sdk' and i + 1 < len(sys.argv): sdk = Path(sys.argv[i + 1])
        if a == '--language' and i + 1 < len(sys.argv): lang = sys.argv[i + 1]
    if sdk is None: sys.exit('--sdk required')
    if lang not in LANGS: sys.exit('--language: um de ' + ', '.join(LANGS))
    sys.argv = [x for k, x in enumerate(sys.argv) if not (x == '--language' or (k and sys.argv[k - 1] == '--language'))]
    try:
        l.compile_kernel(sdk)
        p.compile_hle_os(sdk)
        r.compile_memory(sdk)
        w.compile_extra(sdk)
        b.compile_runtime(sdk)
        p5.main()
        stage = p5.OUT / 'PPSA99201'
        for name in ('pic0.dds', 'pic1.dds'):
            shutil.copyfile(p5.ROOT / 'ps5_port/v005h_template' / name, stage / 'sce_sys' / name)
        with open(stage / 'recomp.ini', 'a', encoding='utf-8', newline='\n') as f:
            f.write('\n[game]\nlanguage = %s\n' % lang)
        print('PASS release: %s (language %s); colocar game.nup em %s/game.nup' % (stage, lang, APP), flush=True)
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
