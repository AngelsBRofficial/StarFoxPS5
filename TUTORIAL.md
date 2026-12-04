# Tutorial — StarFox PS5

## 1. Antes de começar
- **PC:** Windows 10 ou 11 (64 bits), ~8 GB livres no disco.
- **Jogo:** a **sua** cópia de Star Fox (Nintendo Switch 2) com a **atualização 2.0.0**, em um único `.nup`
  (`StarFox [0400E88025B1A000][v131072].nup`). Outras versões não funcionam.
- **PS5:** com homebrew funcionando (apps em `/data/homebrew`, como no ShadowMount) e um jeito de copiar
  arquivos para o console (FTP ou gerenciador de arquivos).

## 2. Gerar a pasta do jogo no PC
1. Baixe o `StarFoxPS5Builder-vX.Y.Z.zip` em **Releases**.
2. Extraia num caminho **sem acentos e sem espaços estranhos**, fora de "Arquivos de Programas"
   (ex.: `C:\StarFoxPS5Builder`).
3. Dê dois cliques em **`StarFoxPS5Builder.cmd`**.
4. Escolha:
   - **Cópia do jogo:** o seu `.nup`;
   - **Pasta de saída:** onde a pasta `PPSA99201` será criada;
   - **Idioma** (dá para trocar depois, no menu do jogo).
5. Clique em **Iniciar Builder**. Leva de 10 a 60 minutos, dependendo do PC.
6. No fim, clique em **Abrir pasta gerada**.

> A pasta `PPSA99201` é feita da sua cópia do jogo: **não compartilhe**.

## 3. Copiar para o PS5
1. Copie a pasta **`PPSA99201`** inteira para **`/data/homebrew/`** no PS5
   (fica `/data/homebrew/PPSA99201/eboot.bin`, `sce_sys/`, etc.).
2. Coloque o seu `.nup` em **um** destes lugares — o jogo encontra sozinho:

   | Lugar | Exemplo | Nome do arquivo |
   |---|---|---|
   | Pasta do jogo | `/data/homebrew/PPSA99201/game.nup` | qualquer nome `.nup` |
   | Pasta `starfox-ps5` no SSD interno | `/data/starfox-ps5/game.nup` | qualquer nome `.nup` |
   | Pasta `starfox-ps5` na unidade M.2 | `/mnt/ext1/starfox-ps5/game.nup` | qualquer nome `.nup` |
   | Pasta `starfox-ps5` no HD/pendrive USB | `/mnt/usb0/starfox-ps5/game.nup` | qualquer nome `.nup` |
   | Solto na raiz de um disco | `/mnt/usb0/StarFox [0400E88025B1A000][v131072].nup` | começando com `StarFox` ou contendo `0400E88025B1A000` |

   - O nome da pasta é exatamente **`starfox-ps5`** (minúsculo, com hífen), na **raiz** do disco.
   - **Subpastas não são procuradas** (ex.: `Jogos/starfox-ps5` não funciona).
   - HD/pendrive formatado no PC: use **exFAT**.
   - Deixe **só uma** cópia do jogo nesses lugares.

## 4. Jogar
1. Abra o **StarFox** pela lista de homebrew.
2. **1ª abertura:** aparece a raposa com uma barra de progresso enquanto os shaders são preparados (~40 s).
   É normal; nas próximas aberturas a barra não aparece.
3. **Menu do port:** **Options + touchpad** — idioma e outras opções (salvo em `recomp.ini`).

## 5. Problemas comuns
| Problema | Solução |
|---|---|
| Notificação "game.nup não encontrado" | O `.nup` não está em nenhum lugar da tabela acima, ou o disco não está conectado. |
| O jogo fecha logo depois de abrir | Confira se o `.nup` é da atualização 2.0.0 e se é o mesmo usado no Builder. |
| Builder parou com erro | Veja `starfox-ps5-build.log` na pasta de saída (ao lado da `PPSA99201`); confirme espaço livre e caminho sem acentos. |
| Quero refazer a preparação dos shaders | Apague `pipelines.cache`, `pipelines.ok`, `pipelines_fundo.ok` e a pasta `radv-shader-cache` em `/data/homebrew/PPSA99201/`. |

Para pedir ajuda, abra uma **Issue** no GitHub e anexe o `/data/homebrew/PPSA99201/starfox.log`
(**nunca** anexe arquivos do jogo).
