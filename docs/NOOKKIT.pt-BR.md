# Como fazer um mod NookKit

[English](NOOKKIT.md)

O [NookKit](https://github.com/acnhmodding/nookkit) é um formato de mods para Animal Crossing: New Horizons em que um
mod é um conjunto de arquivos JSON que **descrevem mudanças** nos dados do jogo: o texto de uma mensagem, uma linha de
uma tabela, um arquivo de parâmetros. O Project Dodo lê esses patches quando o jogo começa e os aplica **na memória**:
os arquivos do jogo no seu disco nunca mudam, e desligar o mod no launcher desfaz tudo.

Como um patch guarda só nomes e os seus valores novos, e não os arquivos do jogo, os mods NookKit são exatamente o que
esta loja aceita. A documentação do próprio NookKit é a referência para todos os detalhes:
<https://github.com/acnhmodding/nookkit>.

## Os três tipos de patch

Um arquivo de patch é um patch (um objeto JSON) ou uma lista deles. Ele vai na pasta `NookKit/<tipo>/` do seu mod.

### Message: mudar um texto

`NookKit/Message/<qualquer-nome>.json`:

```json
[
  {
    "file": "Version",
    "archive": "LayoutMsg",
    "messages": [
      { "label": "0001", "text": { "default": "Project Dodo · 3.0.3", "USes": "Project Dodo · 3.0.3" } }
    ]
  }
]
```

- `file`: o arquivo de mensagens (MSBT) onde está o texto, sem `.msbt`.
- `archive`: o arquivo de mensagens que o contém (`LayoutMsg`, `String`, `TalkSys`…).
- `messages`: cada uma com o seu `label` e o seu `text` por idioma (`USen`, `EUen`, `EUes`, `USes`, `JPja`…).
  `default` vale para todos os idiomas que você não listar.
- As tags de texto se escrevem `{{Tag ...}}`, como no NookKit; `{{{{` é um `{{` literal.
- Um `"attributes": { "like": "<label>" }` opcional dá a uma mensagem nova os atributos de uma existente.

Este é o mod de exemplo [`title-version-note`](../mods/title-version-note/).

### Bcsv: mudar uma linha de tabela

`NookKit/Bcsv/<qualquer-nome>.json`:

```json
{
  "file": "SomeTable",
  "rows": [
    { "UniqueID u16": 1234, "SomeValue": 5 }
  ]
}
```

- `file`: a tabela (o nome do arquivo `.bcsv` em `Bcsv/`, sem a extensão).
- `rows`: cada linha pelas suas colunas. Uma linha com a mesma chave (`UniqueID`, …) de uma linha existente a
  substitui; senão, ela é adicionada. As colunas têm os nomes que o NookKit usa, ou o hash delas (`"0xA54F92FD"`); um
  valor é um número, um texto, ou `{"crc32": "..."}` / `{"mmh3": "..."}` para valores com hash.
- Liste só as linhas (e colunas) que você muda.

### Pack: mudar um arquivo de parâmetros

`NookKit/Pack/<qualquer-nome>.json`:

```json
{ "file": "Param/Some/File.byml", "archive": "StaticParam", "data": { "SomeKey": 1 } }
```

- `archive`: o `.pack` em `Pack/` (sem a extensão); `file`: o arquivo BYML dentro dele; `data`: o conteúdo novo, em
  JSON. O arquivo é substituído inteiro, então use patches Pack só para arquivos de parâmetros pequenos.

## De onde vêm os nomes?

Os nomes de arquivos, archives, labels, tabelas e colunas vêm dos dados do jogo. Você os procura na **sua própria**
cópia do jogo com as ferramentas que a comunidade do NookKit usa (veja a documentação do NookKit). A loja nunca
hospeda esses arquivos, e você não deve colar arquivos inteiros do jogo num patch: só o que você muda.

## Testar o seu mod

1. Coloque os patches numa pasta: `meu-mod/NookKit/Message/meu-patch.json`.
2. No launcher do Project Dodo, abra **Mods → Importar pasta** e escolha `meu-mod`. Ele mostra uma etiqueta
   **NookKit**.
3. Jogue. Se um patch não puder ser lido, o log do jogo (em `logs/` na pasta do jogo) diz qual e por quê.

Quando funcionar, [publique](../CONTRIBUTING.pt-BR.md).
