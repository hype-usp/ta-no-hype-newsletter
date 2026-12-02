"""Testes de nova_edicao.py. Rode: python scripts/test_nova_edicao.py"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nova_edicao as ne

MAIN = (
    "\\newcommand{\\edicaoMes}{MÊS}\r\n\\newcommand{\\edicaoAno}{ANO}\r\n"
    "\\newcommand{\\edicaoNumero}{NN}\r\n"
    "\\input{../sections/artigo1/artigo1.tex}\r\n"
)
CAPA = "antes\n\\summaryitem\n{01}\n{Título}\n{Prévia}\n{02}\n\n\\pagebreak\n"


def monta_repo(raiz):
    t = raiz / "editions" / "0.template"
    for d in ("main", "styles", "sections/artigo1"):
        (t / d).mkdir(parents=True)
    ne.escrever(t / "main" / "main.tex", MAIN)
    ne.escrever(t / "styles" / "capa.tex", CAPA)
    (t / "sections" / "artigo1" / "artigo1.tex").write_text("x")
    (t / "main" / "main.pdf").write_text("lixo")
    (t / "main" / "main.aux").write_text("lixo")
    for nome in ("2025-09", "2026-10"):
        (raiz / "editions" / nome).mkdir()


class TestMeses(unittest.TestCase):
    def test_todos_os_meses(self):
        esperado = ["JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO", "JULHO",
                    "AGOSTO", "SETEMBRO", "OUTUBRO", "NOVEMBRO", "DEZEMBRO"]
        self.assertEqual([ne.MESES[i] for i in range(1, 13)], esperado)

    def test_validacao(self):
        self.assertEqual(ne.validar_ano_mes("2026-12"), (2026, 12))
        for ruim in ("2026-13", "2026-00", "26-12", "2026/12", "dezembro"):
            with self.assertRaises(ne.ErroEdicao):
                ne.validar_ano_mes(ruim)


class TestPlaceholders(unittest.TestCase):
    def test_substituicao_e_crlf(self):
        out = ne.preencher_main(MAIN, "DEZEMBRO", 2026, 6)
        self.assertIn("{DEZEMBRO}", out)
        self.assertIn("{2026}", out)
        self.assertIn("{06}", out)
        self.assertIn("%\\input{../sections/artigo1/artigo1.tex}", out)
        self.assertIn("\r\n", out)

    def test_sem_placeholder_falha(self):
        with self.assertRaises(ne.ErroEdicao):
            ne.preencher_main("nada aqui", "MAIO", 2026, 1)

    def test_sumario_comentado(self):
        out, ok = ne.comentar_sumario_exemplo(CAPA)
        self.assertTrue(ok)
        self.assertIn("%\\summaryitem\n%{01}", out)
        self.assertIn("%{02}", out)
        self.assertIn("\n\\pagebreak", out)


class TestCriacao(unittest.TestCase):
    def test_cria_e_recusa_repetir(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            monta_repo(raiz)
            self.assertEqual(ne.calcular_numero(raiz / "editions"), 3)
            destino, ok = ne.criar_edicao(raiz, 2026, 12, 3, log=lambda *_: None)
            self.assertTrue(ok)
            self.assertFalse((destino / "sections" / "artigo1").exists())
            self.assertTrue((destino / "sections" / ".gitkeep").exists())
            self.assertFalse((destino / "main" / "main.pdf").exists())
            self.assertFalse((destino / "main" / "main.aux").exists())
            self.assertIn("{DEZEMBRO}", ne.ler(destino / "main" / "main.tex"))
            with self.assertRaises(ne.ErroEdicao):
                ne.criar_edicao(raiz, 2026, 12, 3, log=lambda *_: None)

    def test_dry_run_nao_cria(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            monta_repo(raiz)
            ne.criar_edicao(raiz, 2026, 12, 3, dry_run=True, log=lambda *_: None)
            self.assertFalse((raiz / "editions" / "2026-12").exists())


if __name__ == "__main__":
    unittest.main()