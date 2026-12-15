# Loja de Mods do Project Dodo

[English](README.md)

Mods para o [Project Dodo](https://github.com/Nycolazs/ProjectDodo), compartilhados pela comunidade. Qualquer pessoa
pode publicar um mod, qualquer pessoa pode baixar, e cada mod mostra quantas pessoas curtiram e baixaram.

- **Ver os mods:** no launcher do Project Dodo (**Mods → Loja de Mods**), ou na web em
  <https://nycolazs.github.io/ProjectDodo-Mods/>.
- **Publicar o seu mod:** [passo a passo, direto no navegador](CONTRIBUTING.pt-BR.md). Não precisa saber Git nem
  programar.
- **Regras:** [o que a loja aceita, e por quê](docs/RULES.pt-BR.md).

A loja não tem servidor próprio: ela é este repositório do GitHub. Os mods são pastas em [`mods/`](mods/), cada
versão é um zip num [Release](https://github.com/Nycolazs/ProjectDodo-Mods/releases), cada mod tem uma
[Issue](https://github.com/Nycolazs/ProjectDodo-Mods/issues?q=label%3Amod) como página, e a lista que o launcher lê
(`index.json`) fica no GitHub Pages.

## O que a loja aceita

**Só mods sem arquivos do jogo.** Ou seja:

- **Patches JSON do NookKit**: arquivos de texto pequenos que mudam os dados do jogo (textos, linhas de tabelas,
  parâmetros) na memória enquanto você joga. Os arquivos do jogo no seu disco nunca mudam.
  [Como fazer um](docs/NOOKKIT.pt-BR.md).
- **Scripts Luau** (o Project Dodo 0.13.0 e mais novos os executam). Um mod de script é instalado desligado, e o
  launcher pergunta antes de ligá-lo.
- **Arquivos de configuração e de texto**, como um preset de configurações.
- **Uma miniatura** (PNG ou JPG) para a loja.

Um mod feito de **arquivos do jogo** (arquivos de RomFS: texturas, modelos, `.sarc`, `.zs`, `.bfres`, `.bntx`,
`.bcsv`, `.byml`…) nunca fica hospedado aqui: esses arquivos pertencem à editora do jogo, e compartilhá-los poderia
derrubar a loja inteira (DMCA). Um mod assim ainda pode ser **listado** como mod "link": a loja mostra o mod com um
botão para a página onde o autor o hospeda (por exemplo o GameBanana). Leia mais nas [regras](docs/RULES.pt-BR.md).

## Como funcionam os downloads e as curtidas

- **Downloads** são contados pelo GitHub: cada vez que alguém baixa o zip de um mod (pelo launcher ou pela web), o
  GitHub soma um ao contador daquele arquivo. Os downloads de um mod são o total de todas as versões. Os números são
  atualizados a cada hora.
- **Curtidas** são reações 👍 na página do mod (a Issue dele). Para curtir um mod, abra a página (o botão
  **Curtir / comentar** do launcher faz isso) e clique em 👍 no primeiro post. Você precisa de uma conta gratuita do
  GitHub; cada conta conta uma vez. A página também é o lugar para comentários, perguntas e relatos de bugs para o
  autor.
- **Atualizado** é quando a versão mais nova foi publicada.

## Instalar um mod

No launcher do Project Dodo, abra **Mods** e depois **Loja de Mods**. Escolha um mod e clique em **Instalar**: o
launcher baixa, confere se é exatamente o arquivo que a loja publicou (tamanho e SHA-256) e adiciona aos seus mods,
já ligado. As atualizações aparecem lá também.

Sem o launcher: baixe o zip no Release do mod e importe na página Mods do launcher (**Importar zip**).

## Para autores de mods

- [Como publicar o seu mod](CONTRIBUTING.pt-BR.md) (e como atualizar)
- [Como fazer um mod NookKit](docs/NOOKKIT.pt-BR.md)
- [O que pode e o que não pode](docs/RULES.pt-BR.md)
- [Moderação e remoções](docs/MODERATION.pt-BR.md)
- [A licença do que você envia](docs/RULES.pt-BR.md#licenças)

Para mantenedores: [o checklist dos mantenedores](docs/MAINTAINERS.pt-BR.md).

## Licença

As ferramentas, workflows e a documentação da loja estão sob a [licença MIT](LICENSE). Cada mod tem a sua própria
licença, indicada no `mod.json` (`license`); veja [Licenças](docs/RULES.pt-BR.md#licenças). O Project Dodo e esta loja
são projetos de fãs, sem afiliação nem aprovação da Nintendo. Animal Crossing é uma marca da Nintendo.
