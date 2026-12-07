#!/usr/bin/env python3
# /// script
# requires-python = ">=3.13,<3.14"
# dependencies = []
# ///
"""Instala o servidor MCP do PJe no Claude Desktop, para o tribunal escolhido: Windows e macOS.

O que faz, nesta ordem:
  1. copia o servidor para ~/mcp-pje (desta pasta ou baixando o pacote);
  2. prepara o ambiente Python com o uv e roda o autoteste (não faz login);
  3. registra o servidor "pje-<tribunal>" no claude_desktop_config.json, com backup;
  4. instala a skill pje-login em ~/.claude/skills e gera o zip para Chat/Cowork.

O tribunal vem do catálogo tribunais.json (endereços do PJe conferidos). Para
usar mais de um tribunal ou grau, rode de novo com outra escolha: cada um vira
um servidor, todos com o mesmo código e o mesmo cofre.

Não pede, não lê e não grava senha: isso é com a janela do cofre (cofre.py).
Pode ser executado de novo sem medo; cada alteração tem cópia de segurança.

Uso:
  uv run instalar.py --listar
  uv run instalar.py --tribunal TJMA [--grau 2g]
  uv run instalar.py --base https://pje.exemplo.jus.br/pje --nome "TJXX - 1º grau"
  opções: [--origem PASTA_OU_ZIP] [--orgao ID] [--substituir]
"""
import argparse
import glob
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

VERSAO = "v3"
ORIGEM_PADRAO = f"https://github.com/RodrigoTercas/pje-tjma-curso/archive/refs/tags/{VERSAO}.zip"
# >>> integridade: SHA-256 de cada arquivo instalado; gerado por selar.py, não edite à mão.
INTEGRIDADE = {
    "servidor/server.py": "270a71bae05921b150b2f7accb1086ff00b5c1ef0060ed7bccc5b9da3b9f4cb7",
    "servidor/pje_web_client.py": "c5602d11c47cfc65e68367eb5718a6c683471d010c3786cc0cb32010592eb7cf",
    "servidor/config.py": "e514a3976c2b4dc4b6675ae6fb2911669efa512cb03a4bca597e84a7a2aebc4c",
    "servidor/models.py": "56aadc2f6ab0d05c66b856dc6d74a2e577324b0b855b6a7bff1be249a6df114b",
    "servidor/cofre.py": "9450b3504013740b4af1d355d9d4b4e582cba0784999109890e92cd0c92dff84",
    "servidor/pyproject.toml": "4bf714c2620803075deed2b4dd514cfa092fb4618d074aec8b4e62c6960d4ba5",
    "servidor/uv.lock": "f91c11d4c641596b0c3835544ae1eb82c7be4e23e35a8e42749e8d84b1382fdb",
    "servidor/.python-version": "02e735b3dfe1c32833eb550b7ff8ffa17f5f2bc3fa1e7bae61a8f5a3883ce398",
    "skill/pje-login/SKILL.md": "0599b6dda0f4d4d8e6fe9f50abbae175af8fa9238f0add34a576b717ba3cbbe0",
    "tribunais.json": "4a6bde926ff2f5a65eef0e29b1465681ba493fa058dc6aeda8de9ae4b35fd21f"
}
CODIGO = ("server.py", "pje_web_client.py", "config.py", "models.py", "cofre.py",
          "pyproject.toml", "uv.lock", ".python-version")
WINDOWS = sys.platform.startswith("win")
HOME = os.path.expanduser("~")
DESTINO = os.path.join(HOME, "mcp-pje")
# Pasta das versões v1 e v2 (só TJMA): o que estiver nela é deste pacote e migra.
DESTINO_ANTIGO = os.path.join(HOME, "mcp-pje-tjma")
CATALOGO = "tribunais.json"
# Prova de que ~/mcp-pje é deste pacote: sem ele, a pasta não é tocada.
MARCADOR = ".pacote-pje-curso"
BASE_PADRAO_TJMA = "https://pje.tjma.jus.br/pje"
CARIMBO = time.strftime("%Y%m%d-%H%M%S")


def diga(marca: str, texto: str) -> None:
    # Só ASCII: no Windows a saída redirecionada sai em cp1252 e acento vira lixo.
    print(f"{marca:<5} {texto}", flush=True)


def falhar(texto: str) -> "NoReturn":
    diga("ERRO", texto)
    raise SystemExit(1)


def baixar(url: str) -> bytes:
    if not url.lower().startswith("https://"):
        falhar(f"origem recusada (so https ou pasta local): {url}")
    try:
        with urllib.request.urlopen(url, timeout=120) as r:
            return r.read()
    except Exception as e:
        diga("AVISO", f"download direto falhou ({type(e).__name__}); tentando com o curl do sistema")
    curl = shutil.which("curl")
    if curl:
        r = subprocess.run([curl, "-fsSL", "--max-time", "180", url], capture_output=True)
        if r.returncode == 0 and r.stdout:
            return r.stdout
    falhar("nao consegui baixar o pacote. Baixe o zip manualmente e rode: "
           "uv run instalar.py --origem CAMINHO_DO_ZIP")


def extrair(zip_bytes: bytes, pasta: str) -> str:
    """Extrai só a árvore que contém servidor/server.py e devolve essa raiz."""
    base = os.path.abspath(pasta)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        marca = "servidor/server.py"
        raiz = next((n[:-len(marca)] for n in z.namelist() if n.endswith(marca)), None)
        if raiz is None:
            falhar("o zip nao contem servidor/server.py")
        for nome in z.namelist():
            if not nome.startswith(raiz) or nome.endswith("/"):
                continue
            alvo = os.path.abspath(os.path.join(base, nome[len(raiz):]))
            if not alvo.startswith(base + os.sep):
                continue  # entrada do zip tentando sair da pasta
            os.makedirs(os.path.dirname(alvo), exist_ok=True)
            with z.open(nome) as origem, open(alvo, "wb") as destino:
                shutil.copyfileobj(origem, destino)
    return base


def obter_pacote(origem: str) -> str:
    aqui = os.path.dirname(os.path.abspath(__file__))
    if not origem and os.path.isfile(os.path.join(aqui, "servidor", "server.py")):
        return aqui
    origem = origem or ORIGEM_PADRAO
    if os.path.isdir(origem):
        if not os.path.isfile(os.path.join(origem, "servidor", "server.py")):
            falhar(f"a pasta {origem} nao contem servidor/server.py")
        return os.path.abspath(origem)
    if os.path.isfile(origem):
        with open(origem, "rb") as f:
            dados = f.read()
    else:
        diga("...", f"baixando o pacote de {origem}")
        dados = baixar(origem)
    return extrair(dados, tempfile.mkdtemp(prefix="pje-pacote-"))


def conferir_integridade(pacote: str) -> None:
    """O pacote baixado tem de ser, byte a byte, o da versão publicada."""
    if not INTEGRIDADE:
        diga("AVISO", "este instalador nao esta selado (sem tabela de integridade); "
                      "o pacote baixado nao foi conferido")
        return
    for relativo, esperado in INTEGRIDADE.items():
        caminho = os.path.join(pacote, *relativo.split("/"))
        obtido = ""
        if os.path.isfile(caminho):
            with open(caminho, "rb") as f:
                obtido = hashlib.sha256(f.read()).hexdigest()
        if obtido != esperado:
            falhar(f"integridade: {relativo} nao confere com a versao {VERSAO} publicada. "
                   "Nada foi instalado. Avise o professor do curso")
    diga("OK", f"integridade conferida ({len(INTEGRIDADE)} arquivos, versao {VERSAO})")


def ler_catalogo(pacote: str) -> list:
    caminho = os.path.join(pacote, CATALOGO)
    if not os.path.isfile(caminho):
        falhar(f"pacote incompleto: falta {CATALOGO}")
    with open(caminho, encoding="utf-8") as f:
        return [t for t in json.load(f) if t.get("situacao") in ("compativel", "nao_conferido")]


def listar(catalogo: list, sigla: str = "") -> None:
    if sigla:
        catalogo = [t for t in catalogo if t["sigla"].upper() == sigla.strip().upper()]
        if not catalogo:
            diga("AVISO", f"{sigla} nao esta no catalogo: o tribunal nao usa PJe do CNJ "
                          "(usa PJe-JT, e-SAJ, eproc ou Projudi) ou o endereco nao foi encontrado")
    for situacao, titulo in (("compativel", "conferidos (sigla, --grau, nome, endereco):"),
                             ("nao_conferido", "endereco oficial, NAO conferido (pode nao funcionar):")):
        grupo = [t for t in catalogo if t["situacao"] == situacao]
        if not grupo:
            continue
        diga("...", titulo)
        for t in grupo:
            print(f"      {t['sigla']:<9} {t['rotulo']:<15} {t['nome_rotulo']:<48} {t['base']}", flush=True)
    diga("...", "fora da lista: use --base com o endereco do PJe (o da barra do navegador "
                "antes de /login.seam) e --nome")


def slug(texto: str) -> str:
    import re
    import unicodedata
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")


def escolher(catalogo: list, args) -> dict:
    """Devolve {servidor, base, tribunal, sso} para a escolha do aluno."""
    if args.base:
        import re
        base = args.base.strip().rstrip("/")
        corte = base.lower().find("/login.seam")
        if corte > 0:
            base = base[:corte]
        if "/auth/realms/" in base or "openid-connect" in base or "/login-actions/" in base \
                or base.lower().startswith("https://sso."):
            falhar("esse e o endereco da tela de login do SSO, nao o do PJe. Use o link do PJe "
                   "no site do tribunal (o que termina em /login.seam) ou o endereco depois de "
                   "logado, cortado antes de /Painel, /ng2 ou /home.seam")
        # Mesma regra do servidor: https, host .jus.br e caminho simples.
        if not re.fullmatch(r"https://[a-z0-9.-]+\.jus\.br(:\d+)?(/[A-Za-z0-9._~/-]*)?", base):
            falhar("--base precisa ser um endereco https de tribunal (host terminado em .jus.br), "
                   "sem espacos, barra invertida, '?' ou '#'")
        if not args.nome or not slug(args.nome):
            falhar('com --base, informe tambem --nome, por exemplo --nome "TJXX - 1o grau"')
        diga("AVISO", "endereco fora do catalogo: nao foi conferido se esse PJe tem as mesmas rotas")
        return {"servidor": "pje-" + slug(args.nome), "base": base, "tribunal": args.nome, "sso": ""}
    if not args.tribunal:
        falhar("escolha o tribunal: --tribunal SIGLA (veja a lista com --listar)")
    sigla = args.tribunal.strip().upper()
    grau = (args.grau or "1g").strip().lower()
    do_tribunal = [t for t in catalogo if t["sigla"].upper() == sigla]
    achados = [t for t in do_tribunal
               if grau == t["rotulo"].lower() or grau in [a.lower() for a in t.get("aliases", [])]]
    if not achados and grau == "1g" and len(do_tribunal) == 1:
        achados = do_tribunal  # tribunal de endereço único (ex.: TSE)
    if not achados:
        opcoes = sorted({t["rotulo"] for t in do_tribunal})
        if opcoes:
            falhar(f"{sigla} nao tem '{grau}' no catalogo; opcoes: {', '.join(opcoes)}")
        falhar(f"{sigla} nao esta no catalogo de PJe compativel (veja --listar). "
               "Se o seu tribunal usa PJe, informe o endereco com --base e --nome")
    t = achados[0]
    if t["situacao"] != "compativel":
        diga("AVISO", f"endereco oficial do {sigla}, mas nao conferido ({t.get('motivo', '')}); "
                      "a conexao pode nao funcionar")
    rotulo = t.get("nome_rotulo") or f"{t['sigla']} - {t['rotulo']}"
    sufixo = "" if t["rotulo"].lower() in ("1g", "unico") else "-" + slug(t["rotulo"])
    return {"servidor": "pje-" + slug(t["sigla"]) + sufixo, "base": t["base"],
            "tribunal": rotulo, "sso": t.get("login_host", "")}


def valor_da_trava(caminho: str) -> float:
    try:
        with open(caminho) as f:
            return float(f.read().strip() or 0)
    except Exception:
        return 0.0


def copiar_servidor(pacote: str) -> None:
    if os.path.isdir(DESTINO) and os.listdir(DESTINO) \
            and not os.path.exists(os.path.join(DESTINO, MARCADOR)):
        falhar(f"a pasta {DESTINO} ja existe e nao e deste pacote; nada foi alterado. "
               "Renomeie ou mova essa pasta e rode de novo")
    os.makedirs(DESTINO, exist_ok=True)
    open(os.path.join(DESTINO, MARCADOR), "a").close()
    # Travas de credencial: da pasta antiga (v1/v2) e da pasta do usuário, onde
    # o desinstalador as guarda. Perder uma trava faria uma senha já recusada
    # voltar ao PJe; vale a de prazo maior. copy2/replace preservam a data,
    # que é o que diz se o cofre foi regravado depois da trava.
    for origem in glob.glob(os.path.join(DESTINO_ANTIGO, ".pje_cred_cooldown*")) + \
            glob.glob(os.path.join(HOME, ".pje_cred_cooldown*")):
        novo = os.path.join(DESTINO, os.path.basename(origem))
        if valor_da_trava(origem) > valor_da_trava(novo):
            shutil.copy2(origem, novo)
        if os.path.dirname(origem) == HOME:
            os.remove(origem)
    for antigo in glob.glob(os.path.join(DESTINO_ANTIGO, ".pje_session*.pkl")):
        novo = os.path.join(DESTINO, os.path.basename(antigo))
        if not os.path.exists(novo):
            shutil.copy2(antigo, novo)
    for nome in CODIGO:
        origem = os.path.join(pacote, "servidor", nome)
        if not os.path.isfile(origem):
            falhar(f"pacote incompleto: falta servidor/{nome}")
        shutil.copyfile(origem, os.path.join(DESTINO, nome))
    if WINDOWS:
        # Em Windows ARM o uv prefere Python nativo, e nem toda dependencia tem
        # pacote pronto para ARM: fixa o Python x64, que la roda emulado.
        with open(os.path.join(DESTINO, ".python-version"), "w", encoding="ascii", newline="\n") as f:
            f.write("cpython-3.13-windows-x86_64-none\n")
    diga("OK", f"servidor copiado para {DESTINO}")


def achar_uv():
    exe = "uv.exe" if WINDOWS else "uv"
    candidatos = [os.environ.get("UV"), shutil.which("uv"),
                  os.path.join(HOME, ".local", "bin", exe),
                  os.path.join(HOME, ".cargo", "bin", exe)]
    if WINDOWS:
        local = os.environ.get("LOCALAPPDATA") or os.path.join(HOME, "AppData", "Local")
        candidatos.append(os.path.join(local, "Microsoft", "WinGet", "Links", exe))
    else:
        candidatos += ["/opt/homebrew/bin/uv", "/usr/local/bin/uv"]
    for c in candidatos:
        if c and os.path.isfile(c):
            return os.path.abspath(c)
    return None


def rodar(cmd: list, limite: int):
    # Certificados do sistema: rede de tribunal costuma inspecionar o TLS. As
    # duas variaveis dizem o mesmo; cada versao do uv le a que conhece.
    amb = {**os.environ, "UV_PYTHON_PREFERENCE": "only-managed",
           "UV_NATIVE_TLS": "1", "UV_SYSTEM_CERTS": "1"}
    amb.pop("VIRTUAL_ENV", None)  # o do proprio instalador confundiria o uv
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=limite, env=amb)
    except subprocess.TimeoutExpired:
        return 124, f"passou de {limite} s"
    saida = (r.stdout + b"\n" + r.stderr).decode("utf-8", "replace").strip()
    return r.returncode, saida


def preparar_ambiente(uv: str) -> None:
    diga("...", "preparando o Python e as dependencias (na primeira vez pode levar alguns minutos)")
    rc, saida = rodar([uv, "sync", "--directory", DESTINO], 1200)
    if rc != 0:
        falhar("uv sync falhou:\n" + saida[-1500:])
    diga("OK", "ambiente Python pronto")
    rc, saida = rodar([uv, "run", "--directory", DESTINO, "python", "cofre.py", "--autoteste"], 300)
    if rc != 0 or "janela (tkinter): ok" not in saida:
        falhar("autoteste do cofre falhou:\n" + saida[-1500:])
    diga("OK", "autoteste do cofre e da janela")
    rc, saida = rodar([uv, "run", "--directory", DESTINO, "python", "-c",
                       "import server; print('servidor-importa-ok')"], 300)
    if rc != 0 or "servidor-importa-ok" not in saida:
        falhar("o servidor nao carregou:\n" + saida[-1500:])
    diga("OK", "servidor carrega sem erro (nenhum login foi feito)")


def pastas_do_claude_desktop():
    if WINDOWS:
        roaming = os.environ.get("APPDATA") or os.path.join(HOME, "AppData", "Roaming")
        local = os.environ.get("LOCALAPPDATA") or os.path.join(HOME, "AppData", "Local")
        pastas = [os.path.join(roaming, "Claude")]
        # Instalacao pela Microsoft Store: o AppData e virtualizado dentro do pacote.
        pastas += glob.glob(os.path.join(local, "Packages", "Claude_*", "LocalCache", "Roaming", "Claude"))
    elif sys.platform == "darwin":
        pastas = [os.path.join(HOME, "Library", "Application Support", "Claude")]
    else:
        pastas = [os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "Claude")]
    existentes = [p for p in pastas if os.path.isdir(p)]
    return (existentes or pastas[:1]), bool(existentes)


SSO_PADRAO = ("sso.cloud.pje.jus.br", "cloud.pje.jus.br", "pje.jus.br")


def entrada_do_servidor(uv: str, orgao, anterior, escolha: dict) -> dict:
    amb = dict((anterior or {}).get("env") or {})
    amb["PJE_BASE_URL"] = escolha["base"]
    amb["PJE_TRIBUNAL"] = escolha["tribunal"]
    sso = escolha.get("sso", "")
    if sso and not any(sso == d or sso.endswith("." + d) for d in SSO_PADRAO) \
            and not sso.endswith(".jus.br"):
        amb["PJE_SSO_HOSTS"] = sso
    # PJE_SEM_COOKIES: o servidor entra so pelo cofre e nao toca no navegador.
    # No Windows nao ha alternativa; no macOS, ler o Chrome faria o sistema
    # pedir a senha do computador e permissao para controlar o navegador.
    amb.update({"PYTHONUTF8": "1", "UV_PYTHON_PREFERENCE": "only-managed",
                "PJE_SEM_COOKIES": "1"})
    if orgao is not None or "PJE_ORGAO_ALVO" not in amb:
        amb["PJE_ORGAO_ALVO"] = orgao or ""
    if WINDOWS:
        amb["USERPROFILE"] = HOME
    return {"command": uv, "args": ["--directory", DESTINO, "run", "python", "server.py"], "env": amb}


def nosso(entrada) -> bool:
    if not isinstance(entrada, dict):
        return False
    args = entrada.get("args") or []
    return DESTINO_ANTIGO in args or (
        DESTINO in args and os.path.exists(os.path.join(DESTINO, MARCADOR)))


def registrar(pasta: str, uv: str, orgao, substituir: bool, escolha: dict) -> bool:
    nome = escolha["servidor"]
    arquivo = os.path.join(pasta, "claude_desktop_config.json")
    os.makedirs(pasta, exist_ok=True)
    config = {}
    if os.path.exists(arquivo) and os.path.getsize(arquivo):
        try:
            with open(arquivo, encoding="utf-8-sig") as f:
                config = json.load(f)
        except Exception as e:
            diga("ERRO", f"{arquivo} tem JSON invalido ({e}); nao alterei")
            return False
        if not isinstance(config, dict) or not isinstance(config.get("mcpServers", {}), dict):
            diga("ERRO", f"{arquivo} tem formato inesperado; nao alterei")
            return False
    servidores = config.setdefault("mcpServers", {})
    anterior = servidores.get(nome)
    if anterior is not None and not isinstance(anterior, dict):
        anterior = {}
    if anterior and not substituir and not nosso(anterior):
        diga("ERRO", f"{arquivo} ja tem um servidor '{nome}' apontando para outra pasta; "
                     "mantive como estava. Para trocar, rode de novo com --substituir")
        return False
    base_anterior = ((anterior or {}).get("env") or {}).get("PJE_BASE_URL") \
        or (BASE_PADRAO_TJMA if anterior else "")
    if anterior and base_anterior != escolha["base"]:
        if not substituir:
            diga("ERRO", f"{arquivo} ja tem um servidor '{nome}' para {base_anterior}; "
                         "mantive como estava. Escolha outro --nome, ou rode com --substituir")
            return False
        # Outro endereço: nada da configuração anterior do PJe é herdado.
        anterior = {**anterior, "env": {k: v for k, v in (anterior.get("env") or {}).items()
                                        if not k.startswith("PJE_")}}
    nova = entrada_do_servidor(uv, orgao, anterior, escolha)
    # Servidores das versões só-TJMA passam a usar a pasta nova (mesmo código).
    migrados = [k for k, v in servidores.items()
                if k != nome and isinstance(v, dict) and DESTINO_ANTIGO in (v.get("args") or [])]
    if anterior == nova and not migrados:
        diga("OK", f"servidor '{nome}' ja estava registrado em {arquivo}")
        return True
    if os.path.exists(arquivo):
        shutil.copy2(arquivo, f"{arquivo}.antes-do-pje-{CARIMBO}")
    for k in migrados:
        servidores[k] = {**servidores[k], "command": uv,
                         "args": ["--directory", DESTINO, "run", "python", "server.py"]}
        diga("OK", f"servidor '{k}' da versao anterior passou a usar {DESTINO}")
    servidores[nome] = nova
    provisorio = arquivo + ".tmp"
    with open(provisorio, "w", encoding="utf-8", newline="\n") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(provisorio, arquivo)
    diga("OK", f"servidor '{nome}' registrado em {arquivo}")
    return True


def instalar_skill(pacote: str, substituir: bool) -> None:
    origem = os.path.join(pacote, "skill", "pje-login", "SKILL.md")
    if not os.path.isfile(origem):
        falhar("pacote incompleto: falta skill/pje-login/SKILL.md")
    with open(origem, "rb") as f:
        novo = f.read()

    pacote_zip = os.path.join(DESTINO, "pje-login.zip")
    with zipfile.ZipFile(pacote_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("pje-login/SKILL.md", novo)
    diga("OK", f"zip da skill para Chat e Cowork: {pacote_zip}")

    destino = os.path.join(HOME, ".claude", "skills", "pje-login", "SKILL.md")
    if os.path.isfile(destino):
        with open(destino, "rb") as f:
            atual = f.read()
        if atual == novo:
            diga("OK", "skill pje-login ja estava instalada na aba Code")
            return
        if b"pacote-pje-tjma" not in atual and not substituir:
            diga("AVISO", f"ja existe outra skill pje-login em {destino}; mantive a sua. "
                          "Para trocar, rode de novo com --substituir")
            return
        shutil.copy2(destino, f"{destino}.antes-do-pje-{CARIMBO}")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "wb") as f:
        f.write(novo)
    diga("OK", f"skill pje-login instalada em {destino}")


def main() -> int:
    p = argparse.ArgumentParser(description="Instala o servidor MCP do PJe no Claude Desktop.")
    p.add_argument("--listar", action="store_true", help="mostra os tribunais do catalogo e sai")
    p.add_argument("--tribunal", default="", help="sigla do tribunal, ex.: TJMA, TRF1, TRE-MA")
    p.add_argument("--grau", default="1g", help="rotulo do endereco no catalogo (padrao: 1g)")
    p.add_argument("--base", default="", help="endereco do PJe fora do catalogo")
    p.add_argument("--nome", default="", help="nome para o endereco informado em --base")
    p.add_argument("--origem", default="", help="pasta ou zip do pacote (padrao: esta pasta ou o repositorio)")
    p.add_argument("--orgao", default=None, help="id do orgao julgador preferido (padrao: qualquer)")
    p.add_argument("--substituir", action="store_true",
                   help="troca um servidor pje-<tribunal> ou uma skill pje-login que ja existam")
    args = p.parse_args()
    # As mensagens de erro do uv trazem simbolos que o cp1252 do Windows nao tem.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    diga("...", f"sistema: {sys.platform} | pasta do usuario: {HOME}")
    uv = achar_uv()
    if not uv:
        falhar("nao encontrei o uv. Instale-o (https://docs.astral.sh/uv/) e rode de novo")
    diga("OK", f"uv em {uv}")

    pacote = obter_pacote(args.origem)
    if pacote == os.path.dirname(os.path.abspath(__file__)):
        diga("...", "instalando a partir desta pasta (copia local, sem conferencia de integridade)")
    else:
        conferir_integridade(pacote)
    catalogo = ler_catalogo(pacote)
    if args.listar:
        listar(catalogo, args.tribunal)
        return 0
    escolha = escolher(catalogo, args)
    diga("OK", f"tribunal: {escolha['tribunal']} | servidor: {escolha['servidor']} | {escolha['base']}")
    copiar_servidor(pacote)
    preparar_ambiente(uv)

    pastas, desktop_existe = pastas_do_claude_desktop()
    if not desktop_existe:
        diga("AVISO", "nao achei a pasta do Claude Desktop; criei a configuracao no local padrao. "
                      "Se o aplicativo nao estiver instalado, instale-o e abra uma vez")
    feitos = {os.path.join(pasta, "claude_desktop_config.json"):
              registrar(pasta, uv, args.orgao, args.substituir, escolha) for pasta in pastas}
    instalar_skill(pacote, args.substituir)

    # Com duas pastas candidatas (instalacao pela loja), basta uma: a outra
    # pode ser um arquivo esquecido que o aplicativo nem le.
    instalado = any(feitos.values())
    print(json.dumps({
        "instalado": instalado,
        "servidor": escolha["servidor"],
        "tribunal": escolha["tribunal"],
        "endereco": escolha["base"],
        "pasta_do_servidor": DESTINO,
        "registrado_em": [a for a, ok in feitos.items() if ok],
        "nao_alterado": [a for a, ok in feitos.items() if not ok],
        "comando_do_cofre": [uv, "run", "--directory", DESTINO, "python", "cofre.py"],
        "zip_da_skill": os.path.join(DESTINO, "pje-login.zip"),
    }, indent=2))
    if not instalado:
        return 1
    diga("FIM", "instalado. Proximos passos: preencher o cofre e reabrir o Claude Desktop por completo")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
