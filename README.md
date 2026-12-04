# StarFox PS5

**Port de Star Fox (Nintendo Switch 2, atualização 2.0.0) para o PlayStation 5 por recompilação estática.**
Feito por **AngelsBR**, a partir do [SpaceAnimalsRecomp](https://github.com/SerenityG4K/SpaceAnimalsRecomp) de SerenityG4K.

> [!IMPORTANT]
> **Este repositório não contém nada do jogo.** O programa (StarFox PS5 Builder) recompila o jogo no seu PC
> a partir da **sua própria cópia**. A pasta gerada é feita da sua cópia: **nunca a compartilhe**.
> Pirataria não é apoiada aqui — não peça nem distribua arquivos do jogo.

> [!NOTE]
> Projeto feito em grande parte com IA (Claude, da Anthropic, via Claude Code), dirigido, testado e revisado
> por um humano (AngelsBR), assim como o projeto original.

---

## Download

Baixe o **StarFoxPS5Builder** na aba **[Releases](../../releases)** (arquivo `.zip`).
O código-fonte (este repositório) é só para quem quer estudar ou modificar.

## O que você precisa

- PC com **Windows 10/11 64 bits**, ~8 GB livres e 10 a 60 minutos.
- **Sua cópia** de Star Fox (Nintendo Switch 2) com a **atualização 2.0.0**, em `.nup`
  (`StarFox [0400E88025B1A000][v131072].nup`).
- **PS5 com homebrew** (carregador de apps em `/data/homebrew`, como o ShadowMount) e um jeito de copiar
  arquivos para o console (FTP, etc.).

## Como usar (resumo)

1. Extraia o zip num caminho sem acentos (ex.: `C:\StarFoxPS5Builder`).
2. Abra `StarFoxPS5Builder.cmd`, escolha a sua cópia (`.nup`), a pasta de saída e o idioma → **Iniciar Builder**.
3. Copie a pasta **`PPSA99201`** gerada para **`/data/homebrew/`** no PS5.
4. Coloque o seu `.nup` em **um** destes lugares — o jogo acha sozinho, sem editar nada:
   | Onde | Nome do arquivo |
   |---|---|
   | dentro de `/data/homebrew/PPSA99201/` | qualquer nome `.nup` |
   | pasta **`starfox-ps5`** na raiz do SSD interno (`/data`), da unidade M.2 ou do HD/pendrive USB | qualquer nome `.nup` |
   | solto na raiz do disco | começando com `StarFox` ou contendo `0400E88025B1A000` |
5. Abra o jogo. A **1ª abertura** prepara os shaders (~40 s com barra de progresso); as seguintes são rápidas.

Passo a passo completo, com dicas e problemas comuns: **[TUTORIAL.md](TUTORIAL.md)**.

## Recursos do port

- Roda nativo no PS5 (código ARM64 do jogo traduzido para x86-64; NVN → Vulkan/RADV).
- Tela de carregamento com a raposa animada, em 6 idiomas (pt, en, es, fr, de, it).
- Menu dentro do jogo (**Options + touchpad**): idioma e opções, salvos em `recomp.ini`.
- Busca automática do jogo no SSD interno, unidade M.2 e HD/pendrive USB.
- Cache de shaders: só a 1ª abertura demora.

## Estrutura do repositório

| Pasta | Conteúdo |
|---|---|
| `builder/` | Programa do usuário (janela, pipeline) e `make_kit.py`, que monta o pacote da release |
| `recomp/` | Recompilador (Python) e runtime (C++): base SpaceAnimalsRecomp + partes do PS5 |
| `ps5_port/` | Scripts de build/link para o PS5 e modelo do `sce_sys` |
| `tools/` | Leitura de `.nup` / `.nso` |
| `arte_original/` | Arte própria da tela de carregamento |
| `docs/` | Documentação do projeto original |

## Créditos e licença

Licença **GPL-3.0** (ver [LICENSE](LICENSE)), herdada do SpaceAnimalsRecomp.
Lista completa de créditos e licenças de terceiros: **[CREDITOS.md](CREDITOS.md)**.

Star Fox é marca da Nintendo. Este projeto não é afiliado, endossado nem patrocinado pela Nintendo ou pela Sony.
