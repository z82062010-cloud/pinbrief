"""Read narrow, explicitly named evidence. Never import the target project."""
import ast
import hashlib
import json
import math
import re
import stat
import unicodedata
from decimal import Decimal
from pathlib import Path

MANIFEST = "pinbrief.json"
LOCK = "pinbrief.lock.json"
LIMIT = 1_048_576
DENY = re.compile(
    r"(?i)(?:password|credential|secret|token|private[_-]?key|api[_-]?key|"
    r"(?:^|[./_-])(?:env|auth|cookie|logs?|state|node_modules|id_rsa|id_ed25519)"
    r"(?:[./_-]|$)|\.(?:key|p12|pem|pfx|kdbx|sqlite3?|db)$)"
)
CREDENTIAL = re.compile(
    r"(?i)(?:sk-|gh[pousr]_|github_pat_|AIza|eyJ|AKIA|xox[baprs]-)[a-z0-9_.-]{12,}"
    r"|(?:密码|口令|验证码|access.token|api.key|password|secret|authorization|bearer)"
    r"""['"]?\s*(?:[:=：]|\s)\s*\S+|-----BEGIN .{0,35}PRIVATE KEY-----"""
    r"|://[^\s/]+:[^\s/]+@"
)


class Invalid(ValueError):
    """Safe to show to the operator. Never include source contents."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


def safe_string(value, size):
    return (isinstance(value, str) and 0 < len(value) <= size
            and value == value.strip() and not CREDENTIAL.search(value)
            and all(not unicodedata.category(c).startswith("C") and c not in "\u2028\u2029"
                    for c in value))


def parse_json(text):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON key")
        return result

    def number(raw):
        value = float(raw)
        require(math.isfinite(value) and Decimal(str(value)) == Decimal(raw), "unsafe number")
        return value

    try:
        value = json.loads(text, object_pairs_hook=unique, parse_constant=number,
                           parse_float=number)
        CANONICAL.encode(value).encode("utf-8")
        return value
    except (ValueError, RecursionError, OverflowError, ArithmeticError) as exc:
        raise Invalid("invalid or ambiguous JSON") from exc


def read(root: Path, name: str):
    path = root
    parts = name.split("/")
    require(len(parts) <= 32, "too many path components")
    for part in parts:
        require(part and not part.startswith(".") and not part.endswith((" ", ".")) and "~" not in part
                and not re.search(r'[\\:*?"<>|]', part)
                and not re.match(r"(?i)^(?:con|prn|aux|nul|com\d|lpt\d)(?:\.|$)", part),
                "unsafe relative path")
    for i, part in enumerate(parts):
        path = path / part
        info = path.lstat()
        require(not stat.S_ISLNK(info.st_mode)
                and not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
                "link or reparse point")
        if i < len(parts) - 1:
            require(stat.S_ISDIR(info.st_mode), "not a directory")
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "not a single regular file")
    require(path.resolve(strict=True).is_relative_to(root), "outside project")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    require(len(raw) <= LIMIT and b"\0" not in raw, "oversize or binary")
    try:
        return raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeError as exc:
        raise Invalid("not UTF-8") from exc


def pointer(text, selector):
    obj = parse_json(text)
    for part in selector[1:].split("/"):
        require(not re.search(r"~(?![01])", part), "bad pointer escape")
        key = part.replace("~1", "/").replace("~0", "~")
        if isinstance(obj, list) and re.fullmatch(r"0|[1-9][0-9]*", key):
            require(int(key) < len(obj), "missing array item")
            obj = obj[int(key)]
        else:
            require(isinstance(obj, dict) and key in obj, "missing JSON key")
            obj = obj[key]
    return obj


def symbol(text, selector):
    try:
        body = ast.parse(text).body
    except (SyntaxError, ValueError, RecursionError, OverflowError) as exc:
        raise Invalid("invalid Python") from exc
    for part in selector.split("."):
        matches = [n for n in body if isinstance(n, (ast.ClassDef, ast.FunctionDef,
                    ast.AsyncFunctionDef)) and n.name == part]
        require(len(matches) == 1, "missing or ambiguous Python definition")
        node = matches[0]
        body = node.body
    start = min([node.lineno] + [d.lineno for d in node.decorator_list])
    return "\n".join(text.split("\n")[start - 1:node.end_lineno])


def fingerprint(root, ref, cache):
    name, sep, selector = ref.partition("#")
    require(name and name.lower() not in (LOCK, MANIFEST) and not DENY.search(name),
            "restricted evidence name")
    if name not in cache:
        require(len(cache) < 64, "too many evidence files")
        cache[name] = read(root, name)
    value = cache[name]
    if sep:
        if selector.startswith("/") and name.endswith(".json"):
            value = pointer(value, selector)
        elif selector.startswith("py:") and name.endswith(".py"):
            value = symbol(value, selector[3:])
        else:
            raise Invalid("unknown selector")
    return digest(value)


CANONICAL = json.JSONEncoder(allow_nan=False, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"))


def digest(value):
    checksum = hashlib.sha256()
    for part in CANONICAL.iterencode(value):
        checksum.update(part.encode())
    return checksum.hexdigest()
