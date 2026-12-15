# Como publicar o seu mod

[English](CONTRIBUTING.md)

Dá para fazer tudo no navegador, no github.com. Você não precisa de Git, de terminal nem de programação. Leva uns dez
minutos na primeira vez. (O site do GitHub é em inglês: os nomes dos botões estão em inglês, com a tradução ao lado.)

**Antes de começar**

- Uma [conta do GitHub](https://github.com/signup) (gratuita).
- O seu mod, **sem arquivos do jogo** ([as regras](docs/RULES.pt-BR.md)). Para um mod NookKit: os seus patches
  `.json`.
- Opcional: uma imagem para a loja, `thumbnail.png` (ou `.jpg`), quadrada, 256×256 pixels é um bom tamanho, no máximo
  1 MB. Use uma imagem sua ou uma captura de tela que você tirou; não arte tirada dos arquivos do jogo.

## 1. Escolha o id do seu mod

O id é o nome curto do mod na loja: letras minúsculas, números e hífens, de 3 a 48 caracteres. Por exemplo
`saudacoes-aconchegantes`. Ele não pode mudar depois, então escolha um de que goste. Ele não pode estar em uso: olhe
em [`mods/`](mods/).

## 2. Prepare a pasta no seu computador

Crie uma pasta com o nome do id e coloque os arquivos do mod nela assim:

```text
saudacoes-aconchegantes/
├── mod.json             ← a descrição do seu mod (passo 3)
├── thumbnail.png        ← opcional
├── README.md            ← opcional: notas para os jogadores
└── NookKit/
    ├── Message/         ← patches de mensagens do NookKit (.json)
    ├── Bcsv/            ← patches de tabelas do NookKit (.json)
    └── Pack/            ← patches de packs do NookKit (.json)
```

- **Mods NookKit:** os patches vão em `NookKit/Message/`, `NookKit/Bcsv/` ou `NookKit/Pack/`. Se o seu mod os tinha
  em `romfs/NookKit/...` ou `atmosphere/contents/01006F8002326000/romfs/NookKit/...`, tire a pasta `NookKit` de lá e
  coloque aqui. O Skyline e o runtime do próprio NookKit não são necessários: deixe-os de fora.
- **Mods de configuração:** coloque os arquivos em `config/`.
- **Mods Luau:** coloque os scripts (`.luau`) em `scripts/`.
- **Mods link** (um mod feito de arquivos do jogo, hospedado em outro lugar): só o `mod.json`, uma miniatura e notas.

## 3. Escreva o mod.json

Copie [`templates/nookkit-mod.json`](templates/nookkit-mod.json) (ou [`templates/link-mod.json`](templates/link-mod.json)
para um mod link) para a sua pasta com o nome `mod.json`, abra com qualquer editor de texto (o Bloco de Notas serve)
e preencha:

| Campo | O que escrever |
| --- | --- |
| `id` | O id do mod: exatamente o nome da pasta. |
| `name` | O nome que os jogadores veem. |
| `author.github` | **O seu login do GitHub** (o nome no endereço do seu perfil). Só esta conta pode atualizar o mod. |
| `author.name` | O nome mostrado como autor. |
| `version` | `1.0.0` na primeira versão. |
| `description` | O que o mod faz, em uma ou duas frases. |
| `tags` | Algumas palavras para encontrá-lo, em minúsculas: `["texto", "moradores"]`. |
| `kind` | `nookkit`, `config`, `luau` ou `link`. |
| `game_version` | `3.0.3` |
| `min_dodo_version` | O Project Dodo mais antigo com que ele funciona: `0.12.0` para mods NookKit. |
| `license` | Como outras pessoas podem usá-lo. `CC-BY-4.0` se estiver em dúvida ([licenças](docs/RULES.pt-BR.md#licenças)). |
| `thumbnail` | `"thumbnail.png"` se tiver uma; senão, apague a linha. |
| `homepage` | Opcional: uma página sobre o mod (https). |
| `external_url` | Só mods link: a página onde estão os arquivos (https). |
| `changelog` | Opcional: o que mudou nesta versão. |
| `files` | Deixe como `[]`. A verificação do passo 6 diz o que colocar aqui. |

Mantenha as aspas e vírgulas como no modelo. Veja [`mods/title-version-note/mod.json`](mods/title-version-note/mod.json)
pronto.

## 4. Faça um fork da loja

Abra <https://github.com/Nycolazs/ProjectDodo-Mods> e clique em **Fork** (no alto, à direita) e depois em
**Create fork** (criar fork). Agora você tem a sua própria cópia da loja, em
`https://github.com/<seu-login>/ProjectDodo-Mods`.

## 5. Envie a sua pasta

1. No **seu fork**, clique na pasta `mods`.
2. Clique em **Add file → Upload files** (adicionar arquivo → enviar arquivos).
3. **Arraste a pasta do seu mod** (a pasta `saudacoes-aconchegantes` inteira) do computador para a página. As pastas de
   dentro vêm junto.
4. Embaixo, escreva uma mensagem curta como "Adiciona saudacoes-aconchegantes", escolha
   **Commit directly to the main branch** e clique em **Commit changes** (salvar as mudanças).

Confira se os arquivos ficaram em `mods/saudacoes-aconchegantes/` (e não direto em `mods/`). Se o navegador enviou os
arquivos sem as pastas, use **Add file → Create new file** (criar arquivo) e digite o caminho, por exemplo
`saudacoes-aconchegantes/NookKit/Message/` antes do nome do arquivo: digitar `/` cria uma pasta.

## 6. Abra o pull request

1. No alto do seu fork, clique em **Contribute → Open pull request** e depois em **Create pull request**.
2. Preencha o formulário curto (marque as caixas) e clique em **Create pull request** de novo.

Uma verificação chamada **Mod check** roda sozinha, em cerca de um minuto. Clique em **Details** ao lado dela (ou abra
a aba **Checks**) e depois em **Summary** para ler o resultado:

- **✅ Mod check passed**: pronto. O seu pull request **entra sozinho** em poucos minutos. Scripts Luau,
  mods `link`, mods sendo removidos e pull requests que mudam algo fora de `mods/<id>/` esperam um mantenedor: eles
  ganham o rótulo `needs-review`.
- **❌ Some things need fixing**: o resumo diz o que corrigir, em palavras simples (em inglês). Na primeira vez ele
  sempre pede a lista `files`: ele **mostra a lista exata para colar** no `mod.json` (cada arquivo com a sua
  impressão digital SHA-256). No seu fork, abra `mods/<id>/mod.json`, clique no lápis (✏️ Edit), troque
  `"files": []` pelas linhas mostradas e clique em **Commit changes**. O pull request se atualiza sozinho e a
  verificação roda de novo.

Depois do merge do seu pull request, em poucos minutos o mod ganha o zip, a página (uma Issue)
e o lugar na loja. 🎉

## Atualizar o seu mod

1. No seu fork, primeiro pegue os arquivos mais novos da loja: na página do fork clique em
   **Sync fork → Update branch**.
2. Mude ou envie os arquivos novos em `mods/<seu-id>/` (o lápis para editar, **Add file → Upload files** para
   substituir; apague um arquivo pelo menu **⋯** → **Delete file**).
3. No `mod.json`, **aumente a `version`**: `1.0.0` → `1.0.1` para uma correção, `1.1.0` para algo novo, `2.0.0` para
   uma grande mudança. Toda mudança precisa de uma versão maior, mesmo um erro de digitação na descrição. Escreva o
   que mudou em `changelog`.
4. Atualize a lista `files` (a verificação mostra de novo) e use **Contribute → Open pull request** como antes.

Só a conta em `author.github` (e os `collaborators` que você listar, pelo login do GitHub) pode atualizar um mod. Para
tirar o seu mod da loja, apague a pasta dele num pull request.

## Não quer fazer o pull request?

Abra uma issue com o formulário [**Submit a mod**](https://github.com/Nycolazs/ProjectDodo-Mods/issues/new?template=submit-mod.yml)
(enviar um mod) e anexe os arquivos: um mantenedor faz o pull request no seu nome. Demora mais.

## Com Git e Python (opcional)

Se você usa Git, clone o seu fork, adicione `mods/<id>/` e rode a mesma verificação no seu computador (Python 3.10+,
nada para instalar):

```sh
python3 tools/store.py check mods/<id>
```

Ela mostra os problemas e a lista `files`.
