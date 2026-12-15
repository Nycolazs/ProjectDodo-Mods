# O checklist dos mantenedores

[English](MAINTAINERS.md)

Os mantenedores são as pessoas com acesso de escrita, listadas no `store.json` (`maintainers`). Eles podem atualizar
qualquer mod e enviar mods em nome de outras pessoas.

## O que entra sozinho

Quando o **Mod check** passa num pull request que só muda a pasta de um mod (`mods/<id>/`), não tem script Luau e
não é um mod `link`, o workflow **Auto-merge** aprova, faz o squash merge (preso ao commit que foi verificado) e
inicia a publicação. Você só revisa os pull requests com o rótulo **`needs-review`**: mods de script, mods
`link`, mods sendo removidos e tudo que fica fora da pasta de um mod. Ponha o rótulo **`hold`** para segurar um pull
request enquanto investiga (depois de tirá-lo, faça o merge à mão ou espere o próximo push). Os
arquivos da loja (`.github/`, `tools/`, `schema/`, `store.json`, `site/`) continuam precisando do Code Owner.
Se entrou algo que não devia estar na loja, siga [os passos de moderação](MODERATION.pt-BR.md).

## Revisar o pull request de um mod

- [ ] O **Mod check** está verde e **rodou com as regras da main**: o pull request só muda `mods/<id>/`. Um pull
      request de outra pessoa que mexe em `.github/`, `tools/`, `schema/`, `store.json` ou `site/` nunca entra como
      mod: a verificação usa o arquivo de workflow do próprio pull request, então ele poderia falsificar o resultado.
      (Code owners são obrigatórios nesses caminhos.)
- [ ] Os arquivos são o que o `kind` diz, e são trabalho do autor. Abra-os: patches NookKit guardam nomes e valores
      novos, não arquivos inteiros do jogo colados como JSON. Um patch `Pack` é um arquivo BYML inteiro: deve ser um
      arquivo de parâmetros pequeno, não um pedaço grande do jogo.
- [ ] Nada nocivo, ofensivo ou ilegal no nome, na descrição, nos arquivos ou na miniatura. A miniatura não é arte
      tirada do jogo.
- [ ] Um mod `link` aponta para a página do próprio autor (https), e a descrição diz o que ele é.
- [ ] `author.github` é quem abriu o pull request (a verificação exige isso, menos para mantenedores). Para um mod
      enviado pelo formulário **Submit a mod**: o autor da issue está em `author.github` e o pull request cita a issue.
- [ ] A licença permite que a loja o compartilhe.
- [ ] Numa atualização: a versão subiu e o `changelog` diz o que mudou.
- [ ] Faça o merge com **Squash and merge**. O workflow de publicação cria o release e a issue do mod; confira o
      resumo dele na aba Actions.

## Transformar uma issue "Submit a mod" em pull request

1. Baixe os arquivos anexados e confira como acima.
2. Crie `mods/<id>/` com um `mod.json` cujo `author.github` seja o autor da issue; rode
   `python3 tools/store.py check mods/<id>` e cole a lista `files` que ele mostra.
3. Abra o pull request com "Closes #<issue>" e faça o merge depois que a verificação passar.

## Mudanças na própria loja

- Rode os testes: `python3 -m unittest discover -s tests` e, se tiver, o `actionlint`.
- Mantenha as permissões dos workflows mínimas e as actions fixadas num commit (o Dependabot propõe atualizações).
- Nunca use `pull_request_target` ou `workflow_run` com os arquivos do pull request: eles rodariam com acesso de
  escrita.
- Para renomear a loja: `python3 tools/store.py set-repo DONO/NOME` e depois mude o padrão de `store.index_url` no
  launcher do Project Dodo para o novo endereço do Pages.

## Quando algo dá errado

- **A publicação falhou no meio:** rode de novo (Actions → Publish → Run workflow). Ela é idempotente: o que existe
  fica, o que falta é criado.
- **Uma versão mudou sem subir o número:** o resumo da publicação diz "already published with other files". Peça um
  aumento de versão; o zip antigo fica como estava.
- **O índice está velho:** Actions → Index → Run workflow. O GitHub desliga workflows agendados depois de 60 dias sem
  atividade no repositório: ligue de novo lá.
- **Uma remoção:** [Moderação](MODERATION.pt-BR.md).
