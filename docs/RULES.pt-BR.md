# As regras da loja

[English](RULES.md)

Resumindo: **compartilhe o seu trabalho, nunca os arquivos do jogo.**

## O que pode

| Tipo (`kind`) | O que é | Onde vão os arquivos |
| --- | --- | --- |
| `nookkit` | [Patches JSON do NookKit](NOOKKIT.pt-BR.md): arquivos de texto que mudam os dados do jogo na memória | `NookKit/Message/`, `NookKit/Bcsv/`, `NookKit/Pack/` (`.json`) |
| `luau` | Scripts Luau (Project Dodo 0.13.0 ou mais novo, jogo 3.0.3) | `scripts/`, com `scripts/main.luau` (o script que inicia) e outros arquivos `.luau`. Nada além disso: coloque patches do NookKit num mod `nookkit` separado |
| `config` | Configurações e outros arquivos de texto | `config/` (`.ini`, `.toml`, `.yaml`, `.json`, `.cfg`, `.txt`, `.md`) |
| `link` | Um mod hospedado em outro lugar (por exemplo um mod de RomFS no GameBanana) | só o `mod.json`, uma miniatura e notas |

Todo mod também pode ter, no topo da pasta: `thumbnail.png` ou `thumbnail.jpg`, e notas como `README.md`,
`LICENSE.txt` ou `CHANGELOG.md`.

Limites: 1 MB por arquivo, 4 MB por mod, 200 arquivos, nomes de arquivos e pastas feitos de letras, números, `.`, `-`
e `_`. Miniaturas: PNG ou JPG, de 16 a 1024 pixels de lado, no máximo 1 MB. (Miniaturas PNG aparecem também no
launcher; as JPG só na página web.)

## O que não pode, e por quê

- **Arquivos do jogo, de qualquer forma**: qualquer coisa tirada do RomFS ou do ExeFS do jogo, editada ou não
  (`.sarc`, `.zs`, `.bfres`, `.bntx`, `.bcsv`, `.byml`, `.msbt`, `.pack`, texturas, modelos, sons, músicas…), os
  executáveis do jogo (`.nso`), dumps (`.nsp`, `.xci`, `.nca`) e chaves (`.keys`, `.tik`). Eles pertencem à editora
  do jogo. Hospedá-los seria ilegal e poderia fazer este repositório inteiro ser derrubado por uma notificação DMCA,
  junto com os mods de todos os outros autores. O próprio Project Dodo não distribui nenhum arquivo do jogo pelo mesmo
  motivo.
- **Arquivos inteiros do jogo convertidos em JSON.** Um patch NookKit deve conter as suas mudanças: um patch `Bcsv`
  só as linhas que você muda, um patch `Pack` só os arquivos de parâmetros pequenos que você edita. Não cole um
  arquivo completo do jogo como JSON.
- **Programas e scripts** que não sejam Luau: `.exe`, `.dll`, `.so`, `.sh`, `.bat`, `.ps1`, `.py`, `.js`, `.lua`…
  Ninguém consegue garantir que um programa é seguro, então a loja não aceita nenhum.
- **Arquivos compactados** (`.zip`, `.7z`, `.rar`…): envie os próprios arquivos, para a verificação poder lê-los.
- **Trabalho de outra pessoa** sem permissão dela, ou com uma licença que não permite compartilhar.
- **Conteúdo nocivo**: malware, qualquer coisa ilegal, conteúdo de ódio ou sexual, dados pessoais, e mods que
  estragam saves de propósito.
- **Imagens tiradas dos arquivos do jogo** como miniatura. Arte sua ou uma captura de tela que você tirou pode.

A verificação do pull request recusa arquivos do jogo pela extensão e pelos primeiros bytes (um arquivo do jogo
renomeado para `.json` também é pego), recusa o que não for texto UTF-8 e confere cada patch do NookKit. Um mod que passa é
publicado sozinho; mods com scripts e mods `link` são olhados por um mantenedor antes. Um mod de RomFS ainda pode estar na loja como **mod `link`**: o card
dele mostra um botão para a página do autor. A loja não confere esses arquivos; os jogadores os baixam do autor.

## Licenças

Cada mod indica a sua licença no `mod.json` (`license`), com um [id SPDX](https://spdx.org/licenses/):

- `CC-BY-4.0`: outros podem compartilhar e modificar, dando crédito a você (uma boa escolha padrão).
- `CC-BY-NC-4.0`: o mesmo, mas não por dinheiro.
- `CC0-1.0`: sem condição nenhuma.
- `MIT`: comum para código e scripts.
- `All-Rights-Reserved`: outros podem baixar e usar, nada mais. (Só para mods `link`, ou se tiver certeza.)

**Ao enviar um mod (um pull request ou o formulário de envio), você confirma que:**

1. você o fez, ou tem o direito de compartilhá-lo com a licença que indicou;
2. ele não contém arquivos do jogo nem nada que pertença a outra pessoa sem a permissão dela;
3. você permite que a loja hospede e redistribua os arquivos sem mudanças (na pasta dele, como zip nos Releases do
   GitHub e no launcher), e mostre o nome, a descrição, a miniatura e as estatísticas;
4. você pode tirá-lo da loja quando quiser (as cópias que as pessoas já baixaram ficam com elas);
5. os mantenedores podem recusar ou remover qualquer mod.

As ferramentas e a documentação da própria loja estão sob a licença MIT ([LICENSE](../LICENSE)).
