"""Python 3.9 에서 도는 코드(tools·hooks·second-brain 스크립트)에 3.10 이후에만 있는 문법·호출 인자가 없는지 정적으로 본다.
CI 의 3.9 잡은 실제로 실행한 경로만 잡는다. Path.write_text(newline=) 처럼 그 경로를 돌 때만 터지는 것은 여기서 먼저 잡는다."""
import ast
from pathlib import Path
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1]
ROOTS = ("tools", "hooks", "skills/second-brain/scripts")
# (함수·메서드 이름, 키워드) -> 그 키워드가 생긴 Python 버전. 이름은 호출식의 마지막 이름(x.write_text -> write_text)
NEW_KEYWORDS = {
    ("write_text", "newline"): "3.10",
    ("read_text", "newline"): "3.13",
    ("TemporaryDirectory", "ignore_cleanup_errors"): "3.10",
    ("NamedTemporaryFile", "delete_on_close"): "3.12",
    ("zip", "strict"): "3.10",
    ("dataclass", "slots"): "3.10",
    ("dataclass", "kw_only"): "3.10",
    ("dataclass", "match_args"): "3.10",
    ("field", "kw_only"): "3.10",
    ("rmtree", "onexc"): "3.12",
    ("glob", "root_dir"): "3.10",
    ("glob", "include_hidden"): "3.11",
    ("glob", "case_sensitive"): "3.12",
    ("rglob", "case_sensitive"): "3.12",
    ("exists", "follow_symlinks"): "3.12",
    ("connect", "autocommit"): "3.12",
    ("add_argument", "deprecated"): "3.13",
}


def python_files():
    for root in ROOTS:
        yield from sorted(p for p in (KIT / root).rglob("*.py") if "__pycache__" not in p.parts)


def problems(path: Path):
    """path 의 3.9 비호환 목록(빈 목록이면 통과)."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=(3, 9))
    except SyntaxError as e:  # match 문, except* 처럼 3.10+ 문법
        return [f"{path}:{e.lineno}: Python 3.9 문법이 아님: {e.msg}"]
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
        for kw in node.keywords:
            since = NEW_KEYWORDS.get((name, kw.arg))
            if since:
                found.append(f"{path}:{node.lineno}: {name}({kw.arg}=...) 는 Python {since} 부터 있다")
    return found


class Py39CompatTests(unittest.TestCase):
    def test_no_python_310_plus_calls_or_syntax(self):
        files = list(python_files())
        self.assertGreater(len(files), 5)
        found = [p for f in files for p in problems(f)]
        self.assertEqual(found, [], "\n".join(found))

    def test_checker_catches_known_patterns(self):
        samples = {
            'p.write_text("x", encoding="utf-8", newline="\\n")\n': "write_text(newline=",
            "tempfile.TemporaryDirectory(ignore_cleanup_errors=True)\n": "ignore_cleanup_errors",
            "list(zip(a, b, strict=True))\n": "zip(strict=",
            "@dataclass(slots=True)\nclass A:\n    x: int = 0\n": "dataclass(slots=",
            "match x:\n    case 1:\n        pass\n": "3.9 문법이 아님",
        }
        with tempfile.TemporaryDirectory(prefix="py39-guard-") as tmp:
            for i, (src, want) in enumerate(samples.items()):
                with self.subTest(src=src):
                    path = Path(tmp) / f"s{i}.py"
                    path.write_bytes(src.encode("utf-8"))
                    self.assertTrue(any(want in p for p in problems(path)), problems(path))
            ok = Path(tmp) / "ok.py"
            ok.write_bytes(b'open(p, "w", encoding="utf-8", newline="\\n")\np.write_bytes(b"x")\nzip(a, b)\n')
            self.assertEqual(problems(ok), [])


if __name__ == "__main__":
    unittest.main()
