"""Recompila um módulo do jogo para o PS5 (chamado pelo pipeline, um processo por módulo).

  python recompile.py <módulo> <jobs>

Ambiente: STARFOX_PS5_KIT (kit: kit/ + tools/bin), STARFOX_INPUT_ROOT (pasta com extracted/ e work/ do jogador).
Arquivo próprio (e não python -c): o fullbuild usa multiprocessing, que no Windows (spawn) exige __main__ protegido.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "recomp"))

if __name__ == "__main__":
    import fullbuild
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    fullbuild.build_module(sys.argv[1], int(sys.argv[2]), "2", False, 60000)
