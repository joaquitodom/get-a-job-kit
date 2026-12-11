from tools import match

CV = """# Ana Pérez
Analista de Gestión · Power BI y SAP

- Armé tableros de control de gestión en Power BI.

<!-- palabras-clave: Control de Gestión; power bi; SAP; forecast; SAP -->
<!-- Aviso: buscamos forecast, presupuesto y cierre -->
"""


def test_keywords_come_from_the_comment_without_repeats():
    assert match.keywords(CV) == ["Control de Gestión", "power bi", "SAP", "forecast"]


def test_comments_are_not_counted():
    hit, missing = match.coverage(CV, ["forecast", "presupuesto", "SAP"])
    assert hit == 1
    assert missing == ["forecast", "presupuesto"]


def test_matching_ignores_case_and_accents():
    hit, _ = match.coverage("Planificacion FINANCIERA", ["planificación financiera"])
    assert hit == 1


def test_main_reports_before_and_after(tmp_path, capsys):
    cv = tmp_path / "cv.md"
    cv.write_text(CV, encoding="utf-8")
    base = tmp_path / "master.md"
    base.write_text("Analista · SAP", encoding="utf-8")
    assert match.main([str(cv), "--base", str(base)]) == 0
    out = capsys.readouterr().out
    assert "Base (master.md): 1/4 (25%) -> CV a medida: 3/4 (75%)" in out
    assert "Faltan: forecast" in out


def test_main_asks_for_the_keywords_comment(tmp_path, capsys):
    cv = tmp_path / "cv.md"
    cv.write_text("# Ana", encoding="utf-8")
    assert match.main([str(cv)]) == 1
    assert "palabras-clave" in capsys.readouterr().out
