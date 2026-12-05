<div align="center">
  <img src="data/io.github.marleys439.krest.svg" width="96" height="96" alt="Ícone do KRest" />
  <h1>KRest</h1>
  <p><strong>Um cliente de API HTTP/REST nativo para o KDE Plasma</strong></p>
  <p>
    <img src="https://img.shields.io/badge/vers%C3%A3o-1.0.0-1D99F3.svg" alt="Versão 1.0.0" />
    <img src="https://img.shields.io/badge/Desktop-KDE%20Plasma%206-1D99F3.svg" alt="KDE Plasma 6" />
    <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB.svg" alt="Python 3.9+" />
    <img src="https://img.shields.io/badge/Qt-PySide6-41CD52.svg" alt="PySide6" />
    <a href="LICENSE"><img src="https://img.shields.io/badge/Licen%C3%A7a-Propriet%C3%A1ria%2C%20uso%20gratuito-lightgrey.svg" alt="Licença: proprietária, uso gratuito" /></a>
  </p>
  <p>
    <a href="https://marleys439.github.io/krest/"><strong>Site</strong></a> ·
    <a href="https://marleys439.github.io/">Mais apps</a> ·
    <a href="#instalar"><strong>Instalar</strong></a> ·
    <a href="README.md">English</a>
  </p>
</div>

---

O **KRest** é um cliente de API leve para o **KDE Plasma** (**Python / PySide6 / Breeze**). Organize requisições em coleções, alterne entre ambientes, reaproveite valores com variáveis `{{nome}}` e importe ou exporte coleções do Bruno, do Postman e OpenAPI. Ele usa o tema, os ícones e as fontes do seu Plasma, em Breeze Claro e Breeze Escuro.

O KRest se inspira na usabilidade do [Bruno](https://www.usebruno.com/). É um projeto independente, sem vínculo com o Bruno nem endossado por ele.

A interface está disponível em **inglês** e **português do Brasil** e segue o idioma do sistema.

## Capturas de tela

<p align="center">
  <img src="docs/screenshots/main.png" width="49%" alt="Uma requisição GET e sua resposta JSON" />
  <img src="docs/screenshots/body-dark.png" width="49%" alt="Uma requisição POST com corpo JSON, em Breeze Escuro" />
  <img src="docs/screenshots/environments.png" width="49%" alt="Ambientes e variáveis" />
  <img src="docs/screenshots/main-dark.png" width="49%" alt="A janela principal em Breeze Escuro" />
</p>

## Instalar

```bash
curl -fsSL https://raw.githubusercontent.com/MarleyS439/krest/main/install.sh | bash
```

O instalador trabalha só para o usuário atual e nunca usa `sudo`. Ele mostra o que vai fazer e pede confirmação antes de alterar qualquer coisa. Ele instala:

* o aplicativo em `~/.local/lib/krest` e o comando `krest` em `~/.local/bin`;
* o atalho no menu, o ícone e os metadados AppStream em `~/.local/share`;
* as traduções compiladas em `~/.local/share/locale`.

Rodar de novo atualiza a instalação existente. Opções (coloque depois de `bash -s --` ao usar o pipe):

| Opção | O que faz |
| --- | --- |
| `--dry-run` | Mostra cada passo sem alterar nada |
| `--yes` | Não pede confirmação |
| `--venv` | Instala os módulos Python que faltam com o pip, num ambiente privado dentro de `~/.local/lib/krest` |
| `--uninstall` | Remove o KRest; suas coleções e ambientes são mantidos, a menos que você confirme a remoção |
| `--uninstall --purge` | Também apaga seus dados em `~/.local/share/krest` |
| `--prefix DIR` | Instala em `DIR` em vez de `~/.local` |

```bash
curl -fsSL https://raw.githubusercontent.com/MarleyS439/krest/main/install.sh | bash -s -- --dry-run
curl -fsSL https://raw.githubusercontent.com/MarleyS439/krest/main/install.sh | bash -s -- --uninstall
```

### Requisitos

Python 3.9 ou mais novo, com **PySide6**, **requests** e **PyYAML**. Se faltar algo, o instalador mostra o comando exato para a sua distribuição:

| Distribuição | Comando |
| --- | --- |
| Arch Linux, CachyOS, EndeavourOS, Manjaro | `sudo pacman -S --needed pyside6 python-requests python-yaml` |
| Debian, Ubuntu, KDE neon | `sudo apt install python3-pyside6.qtwidgets python3-requests python3-yaml` |
| Fedora | `sudo dnf install python3-pyside6 python3-requests python3-pyyaml` |
| openSUSE | `sudo zypper install python3-pyside6 python3-requests python3-PyYAML` |

Os pacotes do sistema são a opção recomendada: eles usam o Qt do sistema, então o KRest ganha o estilo Breeze e a integração com o Plasma. Com `--venv`, os módulos que já estão instalados no sistema continuam sendo usados e só os que faltam vêm do pip; um PySide6 instalado pelo pip traz o próprio Qt e fica com aparência menos nativa.

## Recursos

1. **Requisições**
   * Métodos `GET`, `POST`, `PUT`, `DELETE`, `PATCH`, `HEAD` e `OPTIONS`.
   * Parâmetros de URL numa tabela sincronizada com a URL; cada linha pode ser ativada ou desativada.
   * Cabeçalhos, com predefinições para JSON, token Bearer, formulário URL-encoded e CORS.
   * Corpo: nenhum, JSON (com destaque de sintaxe, validação e **Formatar JSON**), formulário (linhas `chave=valor`, enviadas como URL-encoded) ou texto bruto.
   * Autenticação: token Bearer, Basic auth ou chave de API (enviada como cabeçalho ou parâmetro de URL).
   * Tempo limite por requisição (de 1 a 300 s) e a opção **Validar SSL** para certificados autoassinados.
   * As requisições rodam em segundo plano; uma requisição em andamento pode ser cancelada.
2. **Respostas**
   * Status, tempo e tamanho num relance.
   * Corpo com JSON formatado e destacado, busca (`Ctrl+F`), quebra de linhas e cópia.
   * Cabeçalhos e cookies da resposta, e uma aba **Diagnóstico / Bruto** com a URL final e os cabeçalhos que foram de fato enviados.
   * O painel de resposta pode ocupar a janela inteira (`Ctrl+Shift+R`).
3. **Coleções**
   * Coleções com pastas aninhadas numa barra lateral com etiquetas de método e filtro (por nome ou método).
   * Clique com o botão direito para adicionar, duplicar, renomear, excluir ou exportar.
   * Layout lado a lado ou empilhado (`Ctrl+L`); a barra lateral pode ser ocultada (`Ctrl+B`).

### Atalhos de teclado

| Atalho | Ação |
| --- | --- |
| `Ctrl+N` / `Ctrl+Shift+N` | Nova requisição / nova coleção |
| `Enter` no campo de URL | Envia a requisição |
| `Ctrl+E` | Gerenciar ambientes |
| `Ctrl+I` / `Ctrl+Shift+E` | Importar / exportar coleções |
| `Ctrl+S` | Salvar tudo |
| `Ctrl+F` | Localizar no corpo da resposta |
| `Ctrl+L` / `Ctrl+B` / `Ctrl+Shift+R` | Trocar o layout / mostrar ou ocultar coleções / expandir a resposta |

## Uso

### Ambientes e variáveis

Abra **Ambientes → Gerenciar Ambientes…** (`Ctrl+E`) para criar ambientes como *Local*, *Homologação* e *Produção*, cada um com suas variáveis. Escolha o ambiente ativo na barra de ferramentas.

Escreva `{{nome}}` em qualquer lugar da URL, dos parâmetros, dos cabeçalhos (nomes e valores), dos campos de autenticação ou do corpo, e o KRest troca pelo valor do ambiente ativo na hora de enviar. Os nomes podem ter letras, dígitos, `_`, `-` e `.`. Variáveis desativadas ou não definidas são enviadas como foram escritas, então é fácil perceber uma variável faltando na aba **Diagnóstico / Bruto**.

```text
GET {{baseUrl}}/users?page=1
Authorization: Bearer {{token}}
```

### Importar e exportar

**Arquivo → Importar Coleção…** (`Ctrl+I`) detecta o formato sozinho:

| Formato | Importar | Exportar |
| --- | --- | --- |
| Pasta de coleção do Bruno em `.zip` (arquivos `.bru` ou YAML, inclusive `environments/`) | Sim | Sim, com os ambientes |
| Requisição avulsa do Bruno (`.bru`) | Sim | Não |
| YAML do Bruno / OpenCollection | Sim | Sim |
| Postman Collection v2.0 / v2.1 (`.json`) | Sim; as variáveis da coleção viram um ambiente | Sim (v2.1) |
| OpenAPI 3.x / Swagger 2.0 (`.json`, `.yaml`) | Sim; a URL do servidor vira um ambiente com `baseUrl`, corpos de exemplo são gerados a partir dos schemas e os esquemas de segurança viram autenticação com `{{token}}` / `{{apiKey}}` | Sim (OpenAPI 3.0, YAML ou JSON) |
| KRest JSON | Sim | Sim |

Coleções e ambientes importados são somados aos que você já tem. **Arquivo → Exportar Coleções…** (`Ctrl+Shift+E`) exporta tudo; clique com o botão direito numa coleção para exportar só ela.

## Privacidade e segurança

* O KRest não tem conta, telemetria nem verificação de atualizações. Ele só se conecta aos endereços das requisições que você envia.
* Seus dados ficam em JSON simples em `$XDG_DATA_HOME/krest` (normalmente `~/.local/share/krest`): `collections.json`, `environments.json` e `session.json`. A pasta é criada com acesso só para você (`0700`) e os arquivos são gravados com permissão `0600`.
* **Os segredos não são criptografados.** Tokens, senhas e chaves de API digitados nos ambientes ou nos campos de autenticação são salvos como estão. Prefira guardá-los em variáveis de ambiente (`{{token}}`) em vez de repetir em cada requisição, e proteja sua pasta pessoal (por exemplo, com criptografia de disco).
* **As exportações incluem segredos.** Os campos de autenticação são exportados em todos os formatos, e o ZIP do Bruno também leva todos os valores dos ambientes. Confira a exportação antes de compartilhar.
* Os certificados SSL são verificados por padrão. Desative **Validar SSL** só para servidores em que você confia.
* Desinstalar mantém seus dados, a menos que você confirme a remoção.

## Compilar e desenvolver

```bash
git clone https://github.com/MarleyS439/krest.git
cd krest
python3 main.py                  # roda direto do código-fonte
python3 -m unittest              # roda os testes
./install.sh --dry-run           # mostra o que a instalação desta cópia faria
```

A licença permite executar o código-fonte oficial, sem alterações, para uso próprio.

* **Traduções:** o inglês é o idioma de origem. Marque os textos visíveis com `_()` de `core/i18n.py`, rode `python3 tools/update_po.py` para atualizar `po/krest.pot` e `po/pt_BR.po` e preencha os textos novos. `tools/compile_translations.py` gera os arquivos `.mo` (Python puro, executado pelo instalador); numa cópia do código-fonte, o KRest lê `po/*.po` diretamente. O idioma segue `LANGUAGE`, `LC_ALL`, `LC_MESSAGES` e `LANG`; experimente `LANG=pt_BR.UTF-8 python3 main.py`. Os testes conferem se todo texto tem tradução para o português do Brasil.
* **Capturas de tela:** `tools/screenshots.sh` gera de novo `docs/screenshots/` a partir da janela real, sem tela, em Breeze Claro e Breeze Escuro, com uma pasta pessoal temporária e uma API de exemplo servida em `127.0.0.1`.
* **Arquivos do desktop:** `data/io.github.marleys439.krest.desktop` e `data/io.github.marleys439.krest.metainfo.xml` (valide com `desktop-file-validate` e `appstreamcli validate --no-net`).

## Licença

Copyright © 2026 MarleyS439. Todos os direitos reservados.

O KRest é **software proprietário**. Qualquer pessoa ou empresa pode baixar, instalar e usar gratuitamente, em quantos computadores quiser. **Não** é permitido redistribuir (inclusive no AUR, no Flathub ou em lojas de aplicativos), vender, modificar, criar versões derivadas ou reaproveitar o código em outros projetos sem autorização por escrito. O código-fonte é público apenas para consulta e auditoria de segurança. Os termos completos estão em [LICENSE](LICENSE) (a versão em inglês prevalece); para pedir outras autorizações, abra uma issue.

Os componentes de terceiros usados pelo KRest (Qt, PySide6, requests, PyYAML) continuam sob suas próprias licenças. Veja [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Bruno, Postman e OpenAPI são marcas de seus respectivos donos e são citados apenas para descrever a compatibilidade.
