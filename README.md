# KRest

Cliente de API HTTP/REST nativo para KDE Plasma, escrito em Python com PyQt6, inspirado na usabilidade do Bruno e integrado ao tema e ícones Breeze do ambiente.

---

## Funcionalidades

* **Organização por coleções:** gerenciamento de pastas e requisições via barra lateral (`Sidebar`).
* **Construtor de requisições (`RequestPanel`):** suporte a métodos HTTP, parâmetros chave/valor, cabeçalhos, corpo da requisição e autenticação (incluindo HTTP Basic Auth).
* **Visualizador de respostas (`ResponsePanel`):** exibição do status, tempo de resposta, cabeçalhos e corpo com destaque de sintaxe (`highlighter.py`).
* **Variáveis de ambiente (`EnvironmentEngine` / `EnvironmentDialog`):** substituição de variáveis em URLs, cabeçalhos e payloads por ambiente.
* **Execução assíncrona (`HttpWorker`):** requisições executadas em `QThread` com `requests`, mantendo a interface responsiva.
* **Persistência local (`StorageManager`):** salvamento e carregamento de coleções, requisições e ambientes em JSON.

---

## Requisitos

* Python 3
* `PyQt6`
* `requests`

---

## Como executar

Na raiz do projeto (`krest`):

```bash
python3 main.py
```

---

## Estrutura do projeto

```text
krest/
├── main.py                  # Ponto de entrada da aplicação PyQt6
├── assets/
│   └── krest.svg            # Ícone da aplicação
├── core/
│   ├── models.py            # Modelos (CollectionFolder, RequestItem, Environment, ResponseData)
│   ├── http_engine.py       # Worker HTTP assíncrono baseado em QThread e requests
│   ├── env_engine.py        # Resolução de variáveis de ambiente
│   ├── storage.py           # Persistência em JSON das coleções e ambientes
│   └── highlighter.py       # Syntax highlighter para o editor/visualizador
└── ui/
    ├── main_window.py       # Janela principal e coordenação da interface
    ├── sidebar.py           # Barra lateral de coleções e requisições
    ├── request_panel.py     # Painel de edição da requisição
    ├── response_panel.py    # Painel de visualização da resposta
    ├── key_value_table.py   # Tabela reutilizável para parâmetros/headers/variáveis
    ├── env_dialog.py        # Diálogo de gerenciamento de ambientes
    └── theme.py             # Helpers de tema e ícones Breeze
```
## Licença

Copyright © 2026 MarleyS439. Todos os direitos reservados.

O KRest é **software proprietário**. Qualquer pessoa ou empresa pode baixar, instalar e usar gratuitamente para fins pessoais ou profissionais. **Não** é permitido redistribuir, vender, modificar, criar versões derivadas ou reaproveitar o código em outros projetos sem autorização prévia por escrito. O código-fonte está disponível apenas para consulta e auditoria. Os termos completos estão em [LICENSE](LICENSE).
