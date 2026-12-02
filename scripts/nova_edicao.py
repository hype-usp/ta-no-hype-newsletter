#!/usr/bin/env python3
"""Cria uma edição nova da newsletter a partir de editions/0.template.

Uso:
    python scripts/nova_edicao.py 2026-12
    python scripts/nova_edicao.py 2026-12 --dry-run
    python scripts/nova_edicao.py 2026-12 --numero 6 --push

Usa apenas a biblioteca padrão do Python.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

MESES = {
    1: "JANEIRO", 2: "FEVEREIRO", 3: "MARÇO", 4: "ABRIL",
    5: "MAIO", 6: "JUNHO", 7: "JULHO", 8: "AGOSTO",
    9: "SETEMBRO", 10: "OUTUBRO", 11: "NOVEMBRO", 12: "DEZEMBRO",
}

# Arquivos de compilação que nunca devem ir para a edição nova
IGNORAR = ("*.aux", "*.log", "*.pdf", "*.xdv", "*.out", "*.toc", "*.fls",
           "*.fdb_latexmk", "*.synctex.gz", "*.lock", ".DS_Store", "Thumbs.db")

RE_ANO_MES = re.compile(r"^(\d{4})-(\d{2})$")
RE_PASTA_EDICAO = re.compile(r"^\d{4}-\d{2}$")


class ErroEdicao(Exception):
    """Erro de uso, com mensagem pronta para o usuário."""


def validar_ano_mes(texto):
    """Valida 'AAAA-MM' e devolve (ano, mes) como inteiros."""
    m = RE_ANO_MES.match(texto)
    if not m:
        raise ErroEdicao(f"Formato inválido: '{texto}'. Use AAAA-MM, por exemplo 2026-12.")
    ano, mes = int(m.group(1)), int(m.group(2))
    if mes not in MESES:
        raise ErroEdicao(f"Mês inválido: {mes:02d}. Use um valor de 01 a 12.")
    return ano, mes


def calcular_numero(editions_dir):
    """Número da edição = pastas AAAA-MM existentes (sem o template) + 1."""
    existentes = [p for p in editions_dir.iterdir()
                  if p.is_dir() and RE_PASTA_EDICAO.match(p.name)]
    return len(existentes) + 1


def preencher_main(texto, mes_nome, ano, numero):
    """Troca os placeholders de main.tex e comenta o \\input do artigo de exemplo."""
    for antigo, novo in (("{MÊS}", "{" + mes_nome + "}"),
                         ("{ANO}", "{" + str(ano) + "}"),
                         ("{NN}", "{" + f"{numero:02d}" + "}")):
        if antigo not in texto:
            raise ErroEdicao(f"Placeholder {antigo} não encontrado no main.tex do template.")
        texto = texto.replace(antigo, novo, 1)
    # O artigo de exemplo é removido da edição nova, então o \input vira comentário
    texto = re.sub(r"^(\\input\{\.\./sections/artigo1/artigo1\.tex\})",
                   r"%\1", texto, flags=re.MULTILINE)
    return texto


def comentar_sumario_exemplo(texto):
    """Comenta o \\summaryitem de exemplo do capa.tex (5 linhas). Devolve (texto, ok)."""
    linhas = texto.split("\n")
    for i, linha in enumerate(linhas):
        if linha.strip() == "\\summaryitem":
            bloco = linhas[i:i + 5]
            if len(bloco) == 5 and bloco[4].strip().startswith("{02}"):
                for j in range(i, i + 5):
                    linhas[j] = "%" + linhas[j]
                return "\n".join(linhas), True
            break
    return texto, False


def ler(caminho):
    """Lê preservando as quebras de linha originais."""
    return caminho.read_bytes().decode("utf-8")


def escrever(caminho, texto):
    caminho.write_bytes(texto.encode("utf-8"))


def git(root, *args, check=True):
    return subprocess.run(["git", *args], cwd=root, capture_output=True,
                          text=True, encoding="utf-8", check=check)


def tem_git(root):
    return (root / ".git").exists() and shutil.which("git") is not None


def criar_edicao(root, ano, mes, numero, dry_run=False, log=print):
    """Cria editions/AAAA-MM. Devolve (destino, aviso_sumario_ok)."""
    template = root / "editions" / "0.template"
    destino = root / "editions" / f"{ano}-{mes:02d}"
    if not template.is_dir():
        raise ErroEdicao(f"Template não encontrado: {template}")
    if destino.exists():
        raise ErroEdicao(f"A edição {destino.name} já existe em {destino}. Nada foi alterado.")

    mes_nome = MESES[mes]
    log(f"Edição {destino.name}: mês {mes_nome}, ano {ano}, número {numero:02d}")
    if dry_run:
        log(f"[dry-run] copiaria {template} para {destino} (sem artefatos de build)")
        log("[dry-run] removeria sections/artigo1 e criaria sections/.gitkeep")
        log("[dry-run] preencheria main/main.tex e comentaria o sumário de exemplo")
        return destino, True

    shutil.copytree(template, destino, ignore=shutil.ignore_patterns(*IGNORAR))
    shutil.rmtree(destino / "sections" / "artigo1", ignore_errors=True)
    (destino / "sections").mkdir(exist_ok=True)
    (destino / "sections" / ".gitkeep").write_text("", encoding="utf-8")

    main = destino / "main" / "main.tex"
    escrever(main, preencher_main(ler(main), mes_nome, ano, numero))

    capa = destino / "styles" / "capa.tex"
    sumario_ok = True
    if capa.exists():
        novo, sumario_ok = comentar_sumario_exemplo(ler(capa))
        escrever(capa, novo)
    log(f"Pasta criada: {destino}")
    return destino, sumario_ok


def fluxo_git(root, nome_edicao, push, log=print):
    """Cria a branch edicao/AAAA-MM, commita só a edição nova e, se pedido, envia."""
    branch = f"edicao/{nome_edicao}"
    if git(root, "rev-parse", "--verify", "--quiet", branch, check=False).returncode == 0:
        raise ErroEdicao(f"A branch {branch} já existe. Apague-a ou escolha outra edição.")
    sujo = git(root, "status", "--porcelain").stdout.strip()
    if sujo:
        log("Aviso: há alterações não commitadas na árvore. Só a edição nova entrará no commit.")
    git(root, "checkout", "-b", branch)
    git(root, "add", f"editions/{nome_edicao}")
    git(root, "commit", "-m", f"Cria edição {nome_edicao} a partir do template")
    log(f"Branch {branch} criada e commit feito.")
    if push:
        r = git(root, "push", "-u", "origin", branch, check=False)
        if r.returncode != 0:
            raise ErroEdicao("Falha no push:\n" + r.stderr)
        log(f"Branch enviada. Abra o PR: gh pr create --fill --base master --head {branch}")
    return branch


def checklist(nome_edicao, sumario_ok):
    itens = [
        "Trocar styles/capa.png pela capa da edição",
        "Preencher (ou apagar) o bloco \\paginaanuncios em styles/capa.tex",
        "Preencher 'Editores' e 'Capa' em main/main.tex",
        "Conferir o link do \\hypefeedback em main/main.tex",
        "Adicionar os \\input dos artigos no main.tex, à medida que os PRs chegam",
        "Criar um \\summaryitem em styles/capa.tex para cada artigo (o NN segue a ordem dos \\input)",
    ]
    if not sumario_ok:
        itens.append("ATENÇÃO: o sumário de exemplo não foi comentado sozinho. Revise styles/capa.tex")
    return f"\nChecklist da edição {nome_edicao}:\n" + "\n".join(f"  [ ] {i}" for i in itens)


def main(argv=None):
    p = argparse.ArgumentParser(description="Cria uma edição nova a partir de editions/0.template")
    p.add_argument("ano_mes", help="edição no formato AAAA-MM, ex.: 2026-12")
    p.add_argument("--numero", type=int, help="número da edição (padrão: calculado pela contagem de pastas)")
    p.add_argument("--dry-run", action="store_true", help="mostra o que faria, sem alterar nada")
    p.add_argument("--sem-branch", action="store_true", help="não cria branch nem commit")
    p.add_argument("--push", action="store_true", help="envia a branch para o origin")
    args = p.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    root = Path(__file__).resolve().parent.parent
    try:
        ano, mes = validar_ano_mes(args.ano_mes)
        numero = args.numero or calcular_numero(root / "editions")
        usar_git = not args.sem_branch and not args.dry_run
        if usar_git and not tem_git(root):
            raise ErroEdicao("Git não encontrado (ou pasta sem .git). Use --sem-branch para só criar a pasta.")
        destino, sumario_ok = criar_edicao(root, ano, mes, numero, dry_run=args.dry_run)
        if usar_git:
            fluxo_git(root, destino.name, args.push)
        print(checklist(destino.name, sumario_ok))
        print(f"\nPara compilar: cd editions/{destino.name}/main && xelatex main.tex (duas vezes)")
    except ErroEdicao as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())