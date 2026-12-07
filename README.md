# PJe no Claude Desktop — pacote de instalação

Liga o Claude Desktop ao PJe do seu tribunal por um servidor MCP local, com
login automático a partir de um cofre preenchido pelo próprio usuário numa
janela com campos velados. Material do curso Nova Prática Jurídica com IA.

Vale para os tribunais que usam o PJe do CNJ (versão 2), listados na seção
[Tribunais](#tribunais). Cada tribunal e grau instalado vira um servidor
próprio (`pje-tjma`, `pje-trf1`, `pje-trf1-2g`...), com as mesmas ferramentas.

## Tribunais

Catálogo de 96 endereços em 48 tribunais, levantado em fonte oficial e conferido sem login em 2026-12-07. Conferido quer dizer: a página de login leva ao formulário de usuário e senha, e as rotas do painel e dos autos existem. O instalador mostra as opções de um tribunal com `uv run instalar.py --listar --tribunal SIGLA`.

**Conferidos:** TJAP (1º grau; 2º grau e turmas recursais); TJBA (1º grau; 2º grau e turmas recursais); TJES (2º grau e turmas recursais); TJMA (1º grau; 2º grau e turmas recursais); TJMG (1º grau; turmas recursais); TJMT (1º grau; 2º grau); TJPA (1º grau; 2º grau e turmas recursais); TJPB (1º grau; 2º grau e turmas recursais); TJPE (1º grau; 2º grau e turmas recursais); TJPI (1º grau; 2º grau e turmas recursais); TJRJ (1º grau); TJRO (1º grau; 2º grau e turmas recursais); TRF1 (1º grau e juizados especiais federais; 2º grau e turmas recursais); TSE (endereço único); TJMSP (1º grau; 2º grau); Justiça Eleitoral: os 27 TREs (1º grau, isto é, zonas eleitorais, e 2º grau).

**Endereço oficial, não conferido** (o tribunal recusou a consulta automática ou a rota do painel responde de outro jeito; pode não funcionar): TJCE (1º grau; 2º grau e turmas recursais); TJDFT (1º grau; 2º grau e turmas recursais); TJES (1º grau); TJRN (1º grau; 2º grau); TRF3 (1º grau e juizados especiais federais; 2º grau e turmas recursais; outro endereço); TRF5 (1º grau e juizados especiais federais; 2º grau; turmas recursais); TRF6 (1º grau; 2º grau).

**Fora do pacote:** a Justiça do Trabalho (TST e os 24 TRTs), que usa o PJe-JT, uma versão própria sem as rotas do painel usadas aqui; e os tribunais que não usam o PJe do CNJ: TJAC (esaj/eproc), TJAL (esaj/eproc), TJAM (projudi/esaj), TJGO (projudi), TJMS (esaj/eproc), TJPR (projudi/eproc), TJRR (projudi), TJRS (eproc), TJSC (eproc), TJSE (outro/eproc), TJSP (esaj/eproc), TJTO (eproc), TRF2 (eproc), TRF4 (eproc), STF (outro), STJ (outro), STM (eproc), TJMMG (eproc), TJMRS (eproc).

## Pré-requisitos

- Claude Desktop com um plano que inclua a aba **Code**, em sessão **Local**.
- Entrar no PJe com **usuário e senha** (quem só usa certificado ou token não
  consegue) e, se o tribunal exigir, ter o **aplicativo autenticador**.
- Ser usuário interno do PJe (magistrado ou servidor). As ferramentas de fila e
  de minuta usam o painel interno; o painel do advogado não foi implementado.
- Computador pessoal, com senha de acesso e disco criptografado.

## O que o pacote instala

| Peça | Onde fica | Para quê |
|---|---|---|
| Servidor MCP `pje-<tribunal>` | `~/mcp-pje` | fila, capa, autos, peças e preparo de minuta |
| Registro no Claude Desktop | `claude_desktop_config.json` | disponibiliza o servidor no aplicativo |
| Janela do cofre (`cofre.py`) | junto do servidor | o usuário digita usuário, senha e chave do autenticador |
| Skill `pje-login` | `~/.claude/skills/pje-login` e `pje-login.zip` | ensina o assistente a conduzir o login sem pedir senha no chat |

No Windows, `~` é `C:\Users\<nome>`.

## Como instalar

Cole no chat da aba Code o texto de [COMANDO-WINDOWS.md](COMANDO-WINDOWS.md) ou
de [COMANDO-MAC.md](COMANDO-MAC.md). Depois, encerre o Claude Desktop por
completo, abra de novo e peça "teste a conexão com o PJe".

Para trocar a senha ou cadastrar a chave mais tarde, peça "abra o cofre do PJe".

## Guias em PDF

Um ebook por sistema, com o passo a passo da instalação, o texto completo do
comando de instalação e do de desinstalação (com link e QR code), o cofre, os
primeiros pedidos ao Claude e o que fazer se algo der errado:

- [Guia para Windows](ebooks/Guia-Claude-PJe-Windows.pdf)
- [Guia para Mac](ebooks/Guia-Claude-PJe-Mac.pdf)

O texto do comando copiado do PDF é idêntico ao destas páginas. Se o leitor de
PDF partir alguma palavra ao colar, copie o comando da página publicada.

## Segurança: leia antes de usar

- O cofre são arquivos de texto na pasta do usuário (`.pje_usuario`,
  `.pje_senha`, `.pje_totp.secret`), e a pasta do servidor guarda a sessão
  aberta (`.pje_session*.pkl`, um por tribunal e grau) e a trava de segurança (`.pje_cred_cooldown*`). Tudo protegido apenas pela conta do sistema
  operacional. Nunca copie, sincronize em nuvem nem envie esses arquivos.
- Guardar a chave do autenticador no mesmo computador da senha reduz a
  proteção do segundo fator: quem tiver acesso à sua conta do computador
  entra no PJe. Avalie se isso é compatível com as regras do seu tribunal.
- O PJe admite uma sessão por usuário. O login do servidor derruba a sessão
  aberta no navegador, e o login no navegador derruba a do servidor.
- O PJe bloqueia a conta depois de poucas senhas recusadas. Por isso o
  servidor tenta uma vez e trava; a trava cai quando a credencial é regravada
  no cofre.
- O comando confere a impressão digital do instalador, e o instalador confere
  a de cada arquivo que instala. Se algo não conferir, nada é instalado.
- O servidor nunca assina nem protocola. Esses atos são pessoais.

## O que foi e o que não foi testado

- Windows: instalação e conexão testadas pelo professor em máquina real, com
  a versão v1.
- macOS: instalação do zero em pasta de usuário vazia a partir dos endereços
  publicados, conversa MCP com o servidor instalado, janela do cofre e login
  real. Falta o ensaio no Mac de um aluno, com o Claude Desktop recém-instalado.
- Chat e aba Code (sessão Local): é o que a documentação do Claude garante
  para servidores do `claude_desktop_config.json`. Para o **Cowork** não há
  garantia; verifique no seu aplicativo.
- Outros tribunais: cada endereço do catálogo foi conferido sem login (a página
  de login leva ao formulário de usuário e senha, e as rotas do painel e dos
  autos existem). O login e a leitura de autos só foram testados de verdade no
  TJMA. Se algo falhar no seu tribunal, avise o professor com a mensagem exata.

## Limitações

Valem no Windows e no Mac: o servidor instalado por este pacote entra só pelo
cofre e não toca no navegador.

- Ele não aproveita a sessão aberta no Chrome. No Windows não há como (o
  Chrome cifra os cookies de um modo que não se lê de fora); no Mac seria
  possível, mas faria o sistema pedir a senha do computador e permissão para
  controlar o navegador.
- `processos_abertos` e o modo "processo aberto no Chrome" ficam desligados.
  Informe o CNJ de um processo da fila ou o idProcesso.
- `preparar_minuta_no_pje` copia o texto e devolve o endereço do editor, mas
  não abre o navegador: entrar no PJe por ele derrubaria a sessão do servidor.

## Se o servidor não aparecer

1. Encerre o Claude Desktop por completo (no Windows, pelo ícone da bandeja;
   no Mac, Cmd+Q) e abra de novo.
2. Em Configurações > Desenvolvedor deve constar o servidor `pje-<tribunal>`.
3. O motivo de uma falha fica em `mcp-server-pje-<tribunal>.log`, na pasta de logs
   do Claude (`%APPDATA%\Claude\logs` no Windows, `~/Library/Logs/Claude` no Mac).
4. Se a entrada sumiu da configuração, rode o instalador de novo e encerre o
   aplicativo em seguida.

## Para gravar a aula sem expor dados

- Preencha o cofre antes, fora da gravação. Com tudo gravado, a janela só
  mostra "já gravado em ..." e os campos podem ficar em branco.
- Nunca filme a tela do QR code do autenticador: a chave não expira.
- Na demonstração, prefira `listar_conclusos`, que só mostra quantidades;
  `listar_processos_bucket` e as leituras mostram partes e números reais.

## Publicar (para o professor)

O comando baixa o pacote de `github.com/RodrigoTercas/curso-mcp-pje`, numa
versão fixa. Para publicar ou atualizar:

1. `./atualizar.sh` (copia do servidor de produção só o código) e, se as
   dependências mudaram, `uv lock` dentro de `servidor/`.
2. `python3 selar.py v1` (use `v2`, `v3`... nas próximas). Ele grava as
   impressões digitais em `instalar.py` e nos dois `COMANDO-*.md`.
3. Commit, tag com o mesmo nome e push para um repositório **público**.
4. De uma máquina sem login no GitHub, confira que o endereço do `instalar.py`
   citado no comando responde, e só então ensaie.

Depois de selar, não altere nenhum arquivo sem selar de novo: a conferência
de integridade recusaria a instalação. Para o vídeo, a versão fica congelada;
versões novas ganham um comando novo neste README.

## Desinstalar

Cole no chat da aba Code o texto de
[COMANDO-DESINSTALAR.md](COMANDO-DESINSTALAR.md). Ele tira da configuração do
Claude Desktop todos os servidores deste pacote (com cópia de segurança),
remove a skill e as pastas `~/mcp-pje` e `~/mcp-pje-tjma`. O cofre só é apagado
se você pedir; sem isso, a trava de segurança fica guardada na pasta do usuário
e volta numa reinstalação. No Windows são duas passadas, com o Claude Desktop
reiniciado entre elas.
