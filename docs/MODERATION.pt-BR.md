# Moderação e remoções

[English](MODERATION.md)

## Antes de um mod ser publicado

Todo mod passa pela **verificação automática** no pull request ([as regras](RULES.pt-BR.md)) antes que alguém
possa baixá-lo: tipos de arquivo, tamanhos, só texto, nenhum arquivo do jogo, patches NookKit que podem ser lidos, o
autor e a versão.

- Um mod que passa e só adiciona ou atualiza a própria pasta **entra sozinho** e é publicado em poucos minutos.
- **Um mantenedor** lê o resto antes de entrar ([o checklist dos mantenedores](MAINTAINERS.pt-BR.md)): mods com
  scripts Luau, mods `link`, mods sendo removidos e tudo que fica fora da pasta de um mod. Ele faz o merge, pede
  mudanças ou fecha explicando o motivo.

Por isso as denúncias importam: um mod que quebra as regras sai da loja assim que um mantenedor vê a denúncia.

## Denunciar um mod

Se um mod está quebrado, é nocivo, contém arquivos do jogo ou não é trabalho de quem o enviou, abra uma issue com o
formulário [**Report a mod**](https://github.com/Nycolazs/ProjectDodo-Mods/issues/new?template=report-mod.yml)
(denunciar um mod). Para algo que você prefere não dizer em público, escreva aos mantenedores no
[Discord do Project Dodo](https://discord.gg/VJW9Dtdu7a).

## Direitos autorais e pedidos de remoção (DMCA)

Se você tem os direitos sobre algo nesta loja e quer que seja removido:

- Abra uma issue **Report a mod** ("It isn't the uploader's work"), dizendo o mod e o que é seu. Os mantenedores
  retiram um mod denunciado de boa-fé enquanto verificam, normalmente em poucos dias.
- Você também pode mandar uma notificação ao GitHub pelo [processo de DMCA](https://docs.github.com/en/site-policy/content-removal-policies/dmca-takedown-policy)
  dele: o GitHub então age diretamente sobre o repositório.

O autor de um mod que acha que ele foi removido por engano pode responder na issue da denúncia (ou mandar ao GitHub
uma contranotificação).

## O que os mantenedores fazem para remover um mod

1. Abrem um pull request apagando `mods/<id>/`. Depois do merge, o workflow de publicação fecha a página do mod (a
   issue) e o índice de cada hora o tira da loja (no máximo uma hora).
2. Apagam os releases e as tags dele (`<id>-v*`) na página Releases, para que os arquivos não possam mais ser baixados.
3. Se precisar, põem o id em `blocked_ids` no `store.json` para que ele não volte com o mesmo id, e trancam a issue.
4. Para arquivos do jogo ou trabalho de outra pessoa: considerem também pedir ao suporte do GitHub que apague os
   arquivos do histórico do repositório (as refs dos pull requests os guardam).

Os jogadores que instalaram o mod ficam com a cópia deles; o launcher o mostra como um mod instalado que não está mais
na loja.

## Quem quebra as regras de novo

Quem envia arquivos do jogo, malware ou trabalho de outras pessoas de propósito é bloqueado no repositório
(configuração da organização ou do usuário **Moderation → Blocked users**).
