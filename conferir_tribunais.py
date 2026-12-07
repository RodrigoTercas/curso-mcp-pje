#!/usr/bin/env python3
"""Confere, SEM LOGIN, se cada endereço de PJe tem as rotas que o servidor usa.

Para cada endereço: abre a página de login pública e faz duas chamadas anônimas
às rotas do painel e dos autos. Nada de usuário, senha ou formulário: a única
coisa observada é para onde o PJe redireciona quem não está logado.

  compativel     login leva a um formulário de usuário e senha, e as duas rotas
                 existem (pedem login em vez de responder "não encontrado")
  incompativel   alguma rota responde 404: é outra versão do PJe (ex.: PJe-JT)
  indisponivel   o endereço não respondeu (fora do ar, bloqueio de rede)

Uso: python3 conferir_tribunais.py candidatos.json tribunais.json
  candidatos.json: [{"sigla", "nome", "rotulo", "base", "fonte"}, ...]
  tribunais.json sai pronto para o instalador: compatíveis e não conferidos,
  com os rótulos de um mesmo endereço agrupados.
"""
import json
import re
import sys
import time
from urllib.parse import urlparse

import requests

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
REST = "/seam/resource/rest/pje-legacy/painelUsuario/tarefas"
AUTOS = "/Processo/ConsultaProcesso/Detalhe/listAutosDigitais.seam"


def pede_login(r) -> bool:
    destino = (r.headers.get("location") or "").lower()
    return r.status_code in (301, 302, 303, 307, 308, 401, 403) or "login" in destino


def conferir(base: str) -> dict:
    s = requests.Session()
    s.headers["User-Agent"] = UA
    out = {"situacao": "indisponivel"}
    try:
        r = s.get(base + "/login.seam", timeout=25, allow_redirects=True)
    except Exception as e:
        out["erro"] = f"{type(e).__name__}"
        return out
    final = urlparse(r.url)
    html = r.text.lower()
    out["login_http"] = r.status_code
    out["login_host"] = (final.hostname or "").lower()
    m = re.search(r"/realms/([^/]+)/", final.path)
    out["realm"] = m.group(1) if m else ""
    out["formulario"] = ('name="password"' in html or "name='password'" in html)
    rotas = {}
    for nome, caminho, metodo in (("painel", REST, "post"), ("autos", AUTOS, "get")):
        try:
            rr = s.request(metodo, base + caminho, timeout=25, allow_redirects=False,
                           headers={"Accept": "application/json", "Content-Type": "application/json",
                                    "X-pje-legacy-app": "pje"},
                           data="{}" if metodo == "post" else None)
            rotas[nome] = rr.status_code if not pede_login(rr) else f"{rr.status_code}->login"
        except Exception as e:
            rotas[nome] = type(e).__name__
    out["rotas"] = rotas
    if any(str(v).startswith("404") for v in rotas.values()):
        out["situacao"] = "incompativel"
    elif r.status_code < 400 and out["formulario"] and all("login" in str(v) for v in rotas.values()):
        out["situacao"] = "compativel"
    else:
        out["situacao"] = "duvidoso"
    return out


ORDEM = ("1g", "2g", "turma_recursal", "jef", "outro")
NOMES = {"1g": "1º grau", "2g": "2º grau", "turma_recursal": "turmas recursais",
         "jef": "juizados especiais federais", "outro": ""}
# Não são PJe de processo judicial (PJe da corregedoria).
FORA = ("CNJ", "CJF")


def motivo(x: dict) -> str:
    if x["situacao"] == "indisponivel":
        return "o endereço não respondeu à conferência automática"
    if str(x.get("login_http")) in ("403", "405", "503"):
        return "o servidor do tribunal recusou a conferência automática"
    return "a rota do painel responde de um jeito diferente do PJe conferido"


def montar(conferidos: list) -> list:
    """Agrupa os rótulos de um mesmo endereço e guarda só o que pode servir."""
    grupos = {}
    for x in conferidos:
        if x["sigla"] in FORA or x["situacao"] == "incompativel":
            continue
        grupos.setdefault((x["sigla"], x["base"]), []).append(x)
    catalogo = []
    for (sigla, base), xs in grupos.items():
        rotulos = sorted({x["rotulo"] for x in xs}, key=lambda r: ORDEM.index(r) if r in ORDEM else 9)
        eleitoral = sigla.startswith("TRE-")
        nomes = [("1º grau (zonas eleitorais)" if eleitoral and r == "1g" else NOMES.get(r, r))
                 for r in rotulos]
        nomes = [n for n in nomes if n]
        x = xs[0]
        item = {"sigla": sigla, "nome": x.get("nome", ""),
                "rotulo": rotulos[0] if rotulos[0] != "outro" else "unico",
                "aliases": rotulos[1:],
                "nome_rotulo": f"{sigla} - " + " e ".join(nomes) if nomes else sigla,
                "base": base, "login_host": x.get("login_host", ""), "fonte": x.get("fonte", ""),
                "conferido_em": x.get("conferido_em", "")}
        if x["situacao"] == "compativel":
            item["situacao"] = "compativel"
        else:
            item["situacao"] = "nao_conferido"
            item["motivo"] = motivo(x)
        catalogo.append(item)
    por_sigla = {}
    for c in catalogo:
        por_sigla[c["sigla"]] = por_sigla.get(c["sigla"], 0) + 1
    for c in catalogo:
        if c["rotulo"] == "unico" and por_sigla[c["sigla"]] > 1:
            c["rotulo"], c["nome_rotulo"] = "outro", f"{c['sigla']} - outro endereço"
    return sorted(catalogo, key=lambda c: (c["sigla"], ORDEM.index(c["rotulo"]) if c["rotulo"] in ORDEM else 9))


def main() -> int:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    candidatos = json.load(open(sys.argv[1], encoding="utf-8"))
    resultado = []
    for c in candidatos:
        base = c["base"].strip().rstrip("/")
        if base.endswith("/login.seam"):
            base = base[: -len("/login.seam")]
        r = conferir(base)
        resultado.append({**c, "base": base, **r, "conferido_em": time.strftime("%Y-%m-%d")})
        print(f"{r['situacao']:13} {c['sigla']:8} {c['rotulo']:15} {base}  "
              f"[{r.get('login_host', '')} {r.get('realm', '')} {r.get('rotas', r.get('erro', ''))}]",
              flush=True)
        time.sleep(0.5)
    json.dump(montar(resultado), open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
