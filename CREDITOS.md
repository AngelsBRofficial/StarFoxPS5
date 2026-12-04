# Créditos

## StarFox PS5
- **AngelsBR**: port para o PS5, StarFox PS5 Builder, tela de carregamento, arte (raposa, assinatura, textos) e testes no console.
- Código escrito em grande parte com IA (**Claude**, da Anthropic, via Claude Code), sob direção e revisão do AngelsBR.

## Projeto base
- **[SpaceAnimalsRecomp](https://github.com/SerenityG4K/SpaceAnimalsRecomp)**, de **SerenityG4K** (GPL-3.0):
  recompilação estática de Star Fox (Switch 2) para PC — recompilador, runtime, NVN → Vulkan, shaders, menu do jogo.
  A documentação original está em [docs/](docs/).

## Kit do PS5 e ferramentas (incluídos no pacote da release)
| Parte | Origem | Licença |
|---|---|---|
| Kit do PS5 (`ps5kit/kit`: sdk, link, bibliotecas) | ps5-kit-v1 da release de [Cloudiny/dkb-ps5-recomp](https://github.com/Cloudiny/dkb-ps5-recomp), montado a partir do PS5_Longshot ([MagicBeanDev/Longshot](https://git.magicbean.dev/MagicBeanDev/Longshot), PS5_Hookshot) | GPL-3.0 (detalhes em `ps5kit/kit/NOTICE.md`) |
| SDK de payloads | [ps5-payload-dev/sdk](https://github.com/ps5-payload-dev/sdk) | GPL-3.0 |
| Vulkan/RADV no PS5 | [mihawk-99/PS5_Vulkan](https://github.com/mihawk-99/PS5_Vulkan), [PS5_Mesa](https://github.com/mihawk-99/PS5_Mesa), [PS5_PayloadSDK](https://github.com/mihawk-99/PS5_PayloadSDK) | MIT / GPL-3.0 |
| clang, lld, llvm-nm (Windows) | [LLVM](https://llvm.org) | Apache-2.0 com exceções LLVM |
| ps5-native-tool (Windows) | PS5 Longshot Plus Builder (GPL-3.0) | GPL-3.0 |
| FFmpeg, dav1d, zstd, libopus | projetos respectivos | LGPL-2.1+ / BSD |
| Python embutido + tkinter/Tcl/Tk | [python.org](https://www.python.org) | PSF / BSD |
| glslang | [KhronosGroup/glslang](https://github.com/KhronosGroup/glslang) | BSD-3 e outras |
| Dear ImGui, stb, FidelityFX | [ocornut/imgui](https://github.com/ocornut/imgui), [nothings/stb](https://github.com/nothings/stb), [AMD FidelityFX](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK) | MIT / domínio público / MIT |

Os textos completos das licenças vão na pasta `licencas/` do pacote e em [recomp/licences](recomp/licences).

## Referências e inspiração
- Builders do PS5 para Zelda (Longshot) e Donkey Kong Bananza ([Cloudiny/dkb-ps5-recomp](https://github.com/Cloudiny/dkb-ps5-recomp)).
- Comunidade de homebrew do PS5 (carregadores como o ShadowMount).

## Marcas
Star Fox e Nintendo Switch são marcas da Nintendo. PlayStation e PS5 são marcas da Sony Interactive Entertainment.
Este projeto não é afiliado, endossado nem patrocinado por nenhuma delas. Nenhum arquivo do jogo é distribuído.
