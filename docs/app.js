(function () {
  const root = document.documentElement;
  const themeBtn = document.getElementById("themeToggle");
  const themeLabel = document.getElementById("themeLabel");
  const sunIcon = document.getElementById("themeIconSun");
  const moonIcon = document.getElementById("themeIconMoon");
  const langBtn = document.getElementById("langToggle");
  const langLabel = document.getElementById("langLabel");

  const previewImg = document.getElementById("previewImage");
  const lightbox = document.getElementById("lightbox");
  const lightboxImg = document.getElementById("lightboxImg");
  const lightboxClose = document.getElementById("lightboxClose");

  // English comes from the page itself; these are the texts that are not in
  // the markup, plus the Portuguese translation.
  const extra = {
    en: {
      themeLight: "Light",
      themeDark: "Dark",
      btnCopied: "Copied",
      alt: {
        main: "KRest with collections in the sidebar, a GET request and its highlighted JSON response",
        body: "A POST request with a JSON body and the 201 Created response",
        environments: "The environments dialog with the variables of the Local environment"
      }
    },
    pt: {
      themeLight: "Claro",
      themeDark: "Escuro",
      btnCopied: "Copiado",
      alt: {
        main: "KRest com as coleções na barra lateral, uma requisição GET e a resposta JSON destacada",
        body: "Uma requisição POST com corpo JSON e a resposta 201 Created",
        environments: "A janela de ambientes com as variáveis do ambiente Local"
      }
    }
  };

  const pt = {
    panelBadge: "KDE Plasma 6",
    navFeatures: "Recursos",
    navFormats: "Formatos",
    navPrivacy: "Privacidade",
    navReq: "Requisitos",
    navInstall: "Instalar",
    navApps: "Mais apps",
    heroKicker: "Cliente de API HTTP/REST · nativo no KDE Plasma",
    heroTitle: "Teste suas APIs em um cliente que parece parte do Plasma",
    heroLead: "Organize requisições em coleções, alterne entre ambientes, reaproveite valores com {{variáveis}} e importe ou exporte coleções do Bruno, do Postman e OpenAPI. O KRest usa o tema, os ícones e as fontes do seu Plasma, em Breeze Claro e Breeze Escuro. Sem conta e sem telemetria.",
    ctaInstall: "Instalar",
    ctaSource: "Código-fonte",
    chipPrivacy: "Sem conta nem telemetria",
    chipLang: "Português e English",
    tabRequest: "Requisição",
    tabBody: "Corpo",
    tabEnvs: "Ambientes",
    zoomHint: "Clique para ampliar",
    featEyebrow: "O que ele faz",
    featTitle: "Tudo o que você precisa para criar, enviar e organizar requisições",
    featSub: "Inspirado na usabilidade do Bruno, feito em Python e PySide6 para o desktop Plasma. O KRest é um projeto independente, sem vínculo com o Bruno nem endossado por ele.",
    f1Title: "Cada Detalhe da Requisição",
    f1Desc: "GET, POST, PUT, DELETE, PATCH, HEAD e OPTIONS. Parâmetros de URL em uma tabela que acompanha a URL, e cabeçalhos com modelos para JSON, token Bearer, formulário codificado e CORS.",
    f2Title: "Corpo & Autenticação",
    f2Desc: "JSON com destaque de sintaxe, validação e Formatar JSON, campos de formulário ou texto puro. Token Bearer, Basic ou chave de API, tempo limite por requisição e a opção Validar SSL para certificados autoassinados.",
    f3Title: "Respostas Claras",
    f3Desc: "Status, tempo e tamanho de relance. JSON formatado com busca, quebra de linha e cópia, além dos cabeçalhos da resposta, cookies e uma aba Diagnóstico / Bruto com a URL final e os cabeçalhos que foram realmente enviados.",
    f4Title: "Coleções & Pastas",
    f4Desc: "Pastas aninhadas em uma barra lateral com o método em destaque e um filtro por nome ou método. Clique com o botão direito para adicionar, duplicar, renomear, excluir ou exportar.",
    f5Title: "Ambientes & Variáveis",
    f5Desc: "Local, Homologação, Produção: cada ambiente tem as próprias variáveis. Escreva {{nome}} na requisição e o KRest coloca o valor do ambiente ativo na hora do envio.",
    f6Title: "Nativo no Plasma",
    f6Desc: "Estilo Breeze com os seus ícones e fontes, no claro e no escuro. Layout lado a lado ou empilhado, atalhos de teclado e requisições que rodam em segundo plano e podem ser canceladas.",
    varEyebrow: "Ambientes e variáveis",
    varTitle: "Escreva uma vez e troque de ambiente na barra de ferramentas",
    varSub: "Crie ambientes em Ambientes → Gerenciar Ambientes… (Ctrl+E), cada um com as próprias variáveis, e escolha o ativo na barra de ferramentas.",
    v1Title: "Em Qualquer Parte da Requisição",
    v1Desc: "Use <code>{{nome}}</code> na URL, nos parâmetros, nos nomes e valores dos cabeçalhos, nos campos de autenticação e no corpo. Os nomes podem ter letras, números, <code>_</code>, <code>-</code> e <code>.</code>.",
    v2Title: "Fácil de Depurar",
    v2Desc: "Variáveis desativadas ou não definidas são enviadas como foram escritas, então uma variável faltando aparece logo na aba Diagnóstico / Bruto.",
    v3Title: "Prontas Depois de Importar",
    v3Desc: "As variáveis de uma coleção do Postman viram um ambiente, e a URL do servidor de um OpenAPI vira <code>baseUrl</code>, então as requisições importadas já funcionam.",
    varDemo: "GET {{baseUrl}}/users?page=1\nAuthorization: Bearer {{token}}\n\n# Enviada com o ambiente \"Local\" ativo:\nGET http://127.0.0.1:8080/users?page=1\nAuthorization: Bearer demo-token-123",
    fmtEyebrow: "Importação e exportação",
    fmtTitle: "Traga suas coleções do Bruno, do Postman e OpenAPI",
    fmtSub: "Arquivo → Importar Coleção… (Ctrl+I) detecta o formato sozinho. As coleções e os ambientes importados são somados aos que você já tem.",
    fColFormat: "Formato",
    fColImport: "Importação",
    fColExport: "Exportação",
    yes: "Sim",
    no: "Não",
    fRow1: "Pasta de coleção do <strong>Bruno</strong> em <code>.zip</code> (arquivos <code>.bru</code> ou YAML, incluindo <code>environments/</code>)",
    fRow1Exp: "Sim, com os ambientes",
    fRow2: "Requisição avulsa do <strong>Bruno</strong> (<code>.bru</code>)",
    fRow3: "YAML do <strong>Bruno / OpenCollection</strong>",
    fRow4: "Coleção do <strong>Postman</strong> v2.0 / v2.1 (<code>.json</code>)",
    fRow4Imp: "Sim; as variáveis da coleção viram um ambiente",
    fRow4Exp: "Sim (v2.1)",
    fRow5: "<strong>OpenAPI</strong> 3.x / <strong>Swagger</strong> 2.0 (<code>.json</code>, <code>.yaml</code>)",
    fRow5Imp: "Sim; a URL do servidor vira um ambiente com <code>baseUrl</code>, os corpos de exemplo são montados a partir dos schemas e os esquemas de segurança viram autenticação com <code>{{token}}</code> / <code>{{apiKey}}</code>",
    fRow5Exp: "Sim (OpenAPI 3.0, YAML ou JSON)",
    fRow6: "JSON do <strong>KRest</strong>",
    fmtNote: "Arquivo → Exportar Coleções… (Ctrl+Shift+E) exporta tudo; clique com o botão direito em uma coleção para exportar só ela.",
    kbEyebrow: "Atalhos de teclado",
    kbTitle: "Rápido pelo teclado",
    kColKey: "Atalho",
    kColAction: "Ação",
    k1: "Nova requisição / nova coleção",
    k2Key: "<code>Enter</code> no campo da URL",
    k2: "Enviar a requisição",
    k3: "Gerenciar ambientes",
    k4: "Importar / exportar coleções",
    k5: "Salvar tudo",
    k6: "Buscar no corpo da resposta",
    k7: "Trocar o layout / mostrar ou ocultar as coleções / expandir a resposta",
    privEyebrow: "Privacidade e segurança",
    privTitle: "Suas requisições só vão para onde você as envia",
    privSub: "Veja exatamente onde ficam os seus dados e o que isso significa para os seus tokens e senhas.",
    p1Title: "Sem Conta, Sem Telemetria",
    p1Desc: "Não há login, rastreamento de uso nem verificação de atualizações. O KRest só se conecta aos endereços das requisições que você envia.",
    p2Title: "Arquivos Simples na Sua Pasta",
    p2Desc: "Os dados ficam em JSON simples em <code>~/.local/share/krest</code> (<code>$XDG_DATA_HOME/krest</code>): coleções, ambientes e sessão. A pasta é criada com <code>0700</code> e os arquivos são gravados com permissão <code>0600</code>.",
    p3Title: "Segredos Não São Criptografados",
    p3Desc: "Tokens, senhas e chaves de API são salvos como foram digitados. Prefira guardá-los em variáveis de ambiente como <code>{{token}}</code> em vez de repetir em cada requisição, e proteja sua pasta pessoal, por exemplo com criptografia de disco.",
    p4Title: "Exportações Incluem Segredos",
    p4Desc: "Os campos de autenticação são exportados em todos os formatos, e o ZIP do Bruno também leva todos os valores dos ambientes. Confira a exportação antes de compartilhar.",
    p5Title: "SSL Validado por Padrão",
    p5Desc: "Os certificados são verificados em toda requisição. Desative Validar SSL só para servidores em que você confia, como um servidor local com certificado autoassinado.",
    p6Title: "Desinstalar Mantém Seus Dados",
    p6Desc: "Suas coleções e ambientes ficam, a menos que você confirme a remoção ou execute a desinstalação com <code>--purge</code>.",
    reqEyebrow: "Requisitos",
    reqTitle: "Python 3.9 ou mais novo com PySide6, requests e PyYAML",
    reqSub: "Se faltar alguma coisa, o instalador mostra o comando exato para a sua distribuição.",
    rColReq: "Requisito",
    rColDetails: "Detalhes",
    rDeskLabel: "Ambiente gráfico",
    rDeskVal: "Feito para o KDE Plasma 6. Com os pacotes do sistema, o KRest usa o Qt do seu sistema e ganha o estilo Breeze e a integração com o Plasma.",
    rVenvLabel: "Sem os pacotes do sistema",
    rVenvVal: "Com <code>--venv</code>, só os módulos que faltam vêm do pip, num ambiente privado dentro de <code>~/.local/lib/krest</code>. Um PySide6 instalado pelo pip traz o próprio Qt e fica com uma aparência menos nativa.",
    rLangLabel: "Idioma",
    rLangVal: "Inglês e português do Brasil. A interface segue o idioma do sistema.",
    rLicLabel: "Licença",
    rLicVal: "Proprietária, gratuita para baixar, instalar e usar, por qualquer pessoa, inclusive empresas, em quantos computadores quiser. Redistribuir, vender ou modificar depende de autorização por escrito. Veja a <a href=\"https://github.com/MarleyS439/krest/blob/main/LICENSE\" target=\"_blank\" rel=\"noopener noreferrer\">LICENSE</a>.",
    instEyebrow: "Instalação",
    instTitle: "Um comando, e ele pergunta antes de alterar qualquer coisa",
    instSub: "Só para o usuário atual, nunca com <code>sudo</code>: o aplicativo vai para <code>~/.local/lib/krest</code>, o comando <code>krest</code> para <code>~/.local/bin</code>, e o atalho no menu, o ícone e as traduções para <code>~/.local/share</code>. Para atualizar, execute de novo.",
    tabScript: "Script de instalação",
    tabOptions: "Opções",
    tabSource: "Pelo código",
    scriptTitle: "Instalar com curl",
    scriptNote: "Ele mostra o que vai fazer e pede confirmação. As opções vão no fim: | bash -s -- --dry-run",
    btnReadScript: "Ler o script",
    optionsTitle: "Opções do instalador",
    optionsNote: "<code>--yes</code> pula a confirmação, <code>--uninstall --purge</code> também apaga seus dados, <code>--prefix DIR</code> instala em outra pasta e <code>--ref REF</code> escolhe um branch ou uma tag.",
    cmdOptions: "# Mostra cada passo sem alterar nada\ncurl -fsSL https://raw.githubusercontent.com/MarleyS439/krest/main/install.sh | bash -s -- --dry-run\n\n# Instala os módulos Python que faltam com o pip, num ambiente privado\ncurl -fsSL https://raw.githubusercontent.com/MarleyS439/krest/main/install.sh | bash -s -- --venv\n\n# Remove o KRest (seus dados ficam, a menos que você confirme)\ncurl -fsSL https://raw.githubusercontent.com/MarleyS439/krest/main/install.sh | bash -s -- --uninstall",
    sourceTitle: "Pelo repositório",
    sourceNote: "Rode direto do código-fonte ou instale essa cópia com o mesmo instalador. A licença permite rodar o código oficial, sem modificações, para uso próprio.",
    cmdSource: "git clone https://github.com/MarleyS439/krest.git\ncd krest\npython3 main.py           # roda sem instalar\n./install.sh --dry-run    # mostra o que a instalação desta cópia faria\n./install.sh",
    btnCopy: "Copiar",
    footLicense: "Proprietário, gratuito para baixar e usar",
    footRepo: "Repositório",
    footLicenseLink: "Licença",
    footApps: "Todos os apps",
    footNote: "O KRest é um projeto independente, não feito pelo KDE e sem vínculo com o Bruno. KDE® e Plasma® são marcas registradas da KDE e.V. Bruno, Postman e OpenAPI são marcas de seus respectivos donos."
  };

  // Snapshot of the English texts that ship in the markup.
  const en = {};
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    en[el.getAttribute("data-i18n")] = el.textContent.trim();
  });
  document.querySelectorAll("[data-i18n-html]").forEach((el) => {
    en[el.getAttribute("data-i18n-html")] = el.innerHTML.trim();
  });
  const strings = { en: en, pt: pt };

  let currentLang = "en";
  let currentScreen = "main";

  function resolvedDark() {
    const mode = root.getAttribute("data-theme");
    if (mode === "dark") return true;
    if (mode === "light") return false;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  }

  function shotSrc(name) {
    return "screenshots/" + name + (resolvedDark() ? "-dark" : "") + ".png";
  }

  function syncShots() {
    document.querySelectorAll("img[data-shot]").forEach((img) => {
      const src = shotSrc(img.getAttribute("data-shot"));
      if (img.getAttribute("src") !== src) img.setAttribute("src", src);
    });
    previewImg.alt = extra[currentLang].alt[currentScreen] || "";
  }

  function syncThemeUI() {
    const isDark = resolvedDark();
    sunIcon.style.display = isDark ? "block" : "none";
    moonIcon.style.display = isDark ? "none" : "block";
    themeLabel.textContent = isDark ? extra[currentLang].themeLight : extra[currentLang].themeDark;
    syncShots();
  }

  function applyLang(lang) {
    currentLang = lang;
    root.setAttribute("data-lang", lang);
    root.lang = lang === "pt" ? "pt-BR" : "en";
    langLabel.textContent = lang === "pt" ? "EN" : "PT";
    const dict = strings[lang];
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (dict[key] !== undefined) el.textContent = dict[key];
    });
    document.querySelectorAll("[data-i18n-html]").forEach((el) => {
      const key = el.getAttribute("data-i18n-html");
      if (dict[key] !== undefined) el.innerHTML = dict[key];
    });
    syncThemeUI();
  }

  themeBtn.addEventListener("click", () => {
    root.setAttribute("data-theme", resolvedDark() ? "light" : "dark");
    syncThemeUI();
  });

  if (window.matchMedia) {
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", syncThemeUI);
  }

  langBtn.addEventListener("click", () => {
    applyLang(currentLang === "pt" ? "en" : "pt");
  });

  document.querySelectorAll(".win-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentScreen = btn.getAttribute("data-screen");
      document.querySelectorAll(".win-tab").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", active ? "true" : "false");
      });
      previewImg.setAttribute("data-shot", currentScreen);
      syncShots();
    });
  });

  document.querySelectorAll(".inst-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.getAttribute("data-install");
      document.querySelectorAll(".inst-tab").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", active ? "true" : "false");
      });
      document.querySelectorAll(".install-pane").forEach((pane) => {
        pane.classList.toggle("active", pane.id === "pane-" + target);
      });
    });
  });

  document.querySelectorAll(".copy-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const codeEl = document.getElementById(btn.getAttribute("data-copy"));
      if (!codeEl) return;
      try {
        await navigator.clipboard.writeText(codeEl.textContent.trim());
        btn.textContent = extra[currentLang].btnCopied;
        setTimeout(() => {
          btn.textContent = strings[currentLang].btnCopy;
        }, 1600);
      } catch (_) {}
    });
  });

  document.querySelectorAll(".viewport-zoom").forEach((btn) => {
    btn.addEventListener("click", () => {
      const img = btn.querySelector("img");
      lightboxImg.src = img.src;
      lightboxImg.alt = img.alt;
      lightbox.hidden = false;
    });
  });

  lightboxClose.addEventListener("click", () => {
    lightbox.hidden = true;
  });

  lightbox.addEventListener("click", (e) => {
    if (e.target === lightbox) lightbox.hidden = true;
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !lightbox.hidden) lightbox.hidden = true;
  });

  const preferred = (navigator.languages && navigator.languages[0]) || navigator.language || "en";
  applyLang(preferred.toLowerCase().startsWith("pt") ? "pt" : "en");
})();
