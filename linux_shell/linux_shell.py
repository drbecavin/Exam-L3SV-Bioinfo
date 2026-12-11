"""linux_shell : émulation des commandes Linux de base pour JupyterLite (Pyodide).

Pyodide tourne dans le navigateur : il ne peut pas lancer de processus, donc
`subprocess.run(...)` échoue normalement. Ce module remplace `subprocess.run`,
`call`, `check_call`, `check_output`, `getoutput`, `Popen` (minimal), ainsi que
`os.system` et `os.popen`, par une version qui exécute en Python pur les
commandes Linux vues en cours :

    echo pwd ls cd mkdir rmdir rm cp mv touch cat head tail wc grep sort uniq
    cut find date whoami true false

Le globbing (*, ?, [..]), les tubes (|) et les redirections (>, >>) sont
gérés lorsqu'une chaîne est passée avec shell=True (comme un vrai shell).
Sur un vrai Linux, rien de tout ceci n'est nécessaire : le module ne fait rien
hors de Pyodide.
"""
import fnmatch
import glob as _glob
import io
import os
import shlex
import shutil
import subprocess as _sp
import sys
import time

__all__ = ["install", "run_command", "COMMANDS"]


class _Err(Exception):
    def __init__(self, msg, code=1):
        super().__init__(msg)
        self.code = code


# --------------------------------------------------------------------------- utils
def _flags(args, known=""):
    """Sépare options courtes (-la, -n 5) et arguments."""
    opts, rest, i = {}, [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            rest += args[i + 1:]
            break
        if a.startswith("-") and len(a) > 1 and not a[1:].lstrip("-").isdigit():
            if a.startswith("--"):
                k, _, v = a[2:].partition("=")
                opts[k] = v or True
            else:
                j = 1
                while j < len(a):
                    c = a[j]
                    if c in known:  # option avec valeur : -n 5 ou -n5
                        v = a[j + 1:] or (args[i + 1] if i + 1 < len(args) else "")
                        if not a[j + 1:]:
                            i += 1
                        opts[c] = v
                        break
                    opts[c] = True
                    j += 1
        elif a.startswith("-") and a[1:].isdigit():  # head -5
            opts["n"] = a[1:]
        else:
            rest.append(a)
        i += 1
    return opts, rest


def _read(paths, stdin):
    if not paths:
        return [("-", stdin or "")]
    out = []
    for p in paths:
        if p == "-":
            out.append(("-", stdin or ""))
            continue
        if os.path.isdir(p):
            raise _Err(f"{p}: Is a directory")
        if not os.path.exists(p):
            raise _Err(f"{p}: No such file or directory")
        with open(p, encoding="utf-8", errors="replace") as f:
            out.append((p, f.read()))
    return out


def _lines(text):
    return text.splitlines(keepends=True)


# --------------------------------------------------------------------- commandes
def c_echo(a, stdin):
    n = False
    while a and a[0] in ("-n", "-e", "-ne", "-en"):
        n = n or "n" in a[0]
        a = a[1:]
    return " ".join(a) + ("" if n else "\n")


def c_pwd(a, stdin):
    return os.getcwd() + "\n"


def c_cd(a, stdin):
    os.chdir(os.path.expanduser(a[0]) if a else os.path.expanduser("~"))
    return ""


def _ls_long(p, name):
    st = os.stat(p)
    kind = "d" if os.path.isdir(p) else "-"
    t = time.strftime("%b %d %H:%M", time.localtime(st.st_mtime))
    return f"{kind}rw-r--r-- 1 user user {st.st_size:>8} {t} {name}"


def c_ls(a, stdin):
    o, paths = _flags(a)
    paths = paths or ["."]
    allf, long_, rec = o.get("a") or o.get("A"), o.get("l"), o.get("R")
    out, files, dirs = [], [], []
    for p in paths:
        if not os.path.exists(p):
            raise _Err(f"ls: cannot access '{p}': No such file or directory", 2)
        (dirs if os.path.isdir(p) else files).append(p)

    def listing(d):
        names = sorted(n for n in os.listdir(d) if allf or not n.startswith("."))
        if long_:
            return [f"total {len(names)}"] + [_ls_long(os.path.join(d, n), n) for n in names]
        return names

    for f in sorted(files):
        out.append(_ls_long(f, f) if long_ else f)
    multi = len(paths) > 1 or rec
    todo = sorted(dirs)
    while todo:
        d = todo.pop(0)
        if multi:
            if out:
                out.append("")
            out.append(f"{d}:")
        out += listing(d)
        if rec:
            subs = sorted(os.path.join(d, n) for n in os.listdir(d)
                          if os.path.isdir(os.path.join(d, n)) and (allf or not n.startswith(".")))
            todo = subs + todo
    return "\n".join(out) + ("\n" if out else "")


def c_mkdir(a, stdin):
    o, paths = _flags(a)
    if not paths:
        raise _Err("mkdir: missing operand")
    for p in paths:
        if o.get("p") or o.get("parents"):
            os.makedirs(p, exist_ok=True)
        elif os.path.exists(p):
            raise _Err(f"mkdir: cannot create directory '{p}': File exists")
        elif not os.path.isdir(os.path.dirname(p) or "."):
            raise _Err(f"mkdir: cannot create directory '{p}': No such file or directory")
        else:
            os.mkdir(p)
    return ""


def c_rmdir(a, stdin):
    _, paths = _flags(a)
    for p in paths:
        try:
            os.rmdir(p)
        except OSError:
            raise _Err(f"rmdir: failed to remove '{p}': Directory not empty or not found")
    return ""


def c_rm(a, stdin):
    o, paths = _flags(a)
    rec, force = o.get("r") or o.get("R") or o.get("recursive"), o.get("f") or o.get("force")
    errs = []
    for p in paths:
        if os.path.isdir(p) and not os.path.islink(p):
            if not rec:
                errs.append(f"rm: cannot remove '{p}': Is a directory")
            else:
                shutil.rmtree(p)
        elif os.path.exists(p):
            os.remove(p)
        elif not force:
            errs.append(f"rm: cannot remove '{p}': No such file or directory")
    if errs:
        raise _Err("\n".join(errs))
    return ""


def c_cp(a, stdin):
    o, paths = _flags(a)
    if len(paths) < 2:
        raise _Err("cp: missing file operand")
    *srcs, dst = paths
    for s in srcs:
        d = os.path.join(dst, os.path.basename(s.rstrip("/"))) if os.path.isdir(dst) else dst
        if os.path.isdir(s):
            if not (o.get("r") or o.get("R")):
                raise _Err(f"cp: -r not specified; omitting directory '{s}'")
            shutil.copytree(s, d, dirs_exist_ok=True)
        elif os.path.exists(s):
            shutil.copy(s, d)
        else:
            raise _Err(f"cp: cannot stat '{s}': No such file or directory")
    return ""


def c_mv(a, stdin):
    _, paths = _flags(a)
    if len(paths) < 2:
        raise _Err("mv: missing file operand")
    *srcs, dst = paths
    for s in srcs:
        if not os.path.exists(s):
            raise _Err(f"mv: cannot stat '{s}': No such file or directory")
        shutil.move(s, dst)
    return ""


def c_touch(a, stdin):
    _, paths = _flags(a)
    for p in paths:
        with open(p, "a"):
            pass
        os.utime(p, None)
    return ""


def c_cat(a, stdin):
    o, paths = _flags(a)
    txt = "".join(t for _, t in _read(paths, stdin))
    if o.get("n"):
        txt = "".join(f"{i:>6}\t{l}" for i, l in enumerate(_lines(txt), 1))
    return txt


def _headtail(a, stdin, head):
    o, paths = _flags(a, "n")
    n = str(o.get("n", 10))
    files = _read(paths, stdin)
    out = []
    for name, t in files:
        if len(files) > 1:
            out.append(("\n" if out else "") + f"==> {name} <==\n")
        L = _lines(t)
        if head:
            k = int(n)
            out.append("".join(L[:k] if k >= 0 else L[:k]))
        elif n.startswith("+"):
            out.append("".join(L[int(n[1:]) - 1:]))
        else:
            k = int(n)
            out.append("".join(L[-k:] if k else []))
    return "".join(out)


def c_head(a, stdin):
    return _headtail(a, stdin, True)


def c_tail(a, stdin):
    return _headtail(a, stdin, False)


def c_wc(a, stdin):
    o, paths = _flags(a)
    sel = [k for k in "lwc" if o.get(k)] or list("lwc")
    rows, tot = [], [0, 0, 0]
    for name, t in _read(paths, stdin):
        v = [t.count("\n"), len(t.split()), len(t.encode())]
        tot = [x + y for x, y in zip(tot, v)]
        rows.append((v, "" if name == "-" else name))
    if len(rows) > 1:
        rows.append((tot, "total"))
    return "".join(" ".join(str(v["lwc".index(k)]) for k in sel) + (f" {n}" if n else "") + "\n"
                   for v, n in rows)


def c_grep(a, stdin):
    import re
    o, rest = _flags(a, "e")
    pat = o.get("e") or (rest.pop(0) if rest else None)
    if pat is None:
        raise _Err("grep: missing pattern", 2)
    flags = re.I if o.get("i") else 0
    rx = re.compile(re.escape(pat) if o.get("F") else pat.replace(r"\|", "|"), flags)
    files = _read(rest, stdin)
    out, found = [], False
    for name, t in files:
        cnt = 0
        for i, l in enumerate(_lines(t), 1):
            hit = bool(rx.search(l))
            if o.get("w"):
                hit = bool(re.search(r"\b(?:%s)\b" % rx.pattern, l, flags))
            if hit != bool(o.get("v")):
                cnt += 1
                found = True
                if not (o.get("c") or o.get("l")):
                    pre = (f"{name}:" if len(files) > 1 else "") + (f"{i}:" if o.get("n") else "")
                    out.append(pre + (l if l.endswith("\n") else l + "\n"))
        if o.get("c"):
            out.append((f"{name}:" if len(files) > 1 else "") + f"{cnt}\n")
        elif o.get("l") and cnt:
            out.append(name + "\n")
    if not found and not o.get("c"):
        raise _Err("", 1)
    return "".join(out)


def c_sort(a, stdin):
    o, paths = _flags(a, "kt")
    L = [l.rstrip("\n") for _, t in _read(paths, stdin) for l in _lines(t)]
    key = lambda s: s
    if o.get("k"):
        k = int(str(o["k"]).split(",")[0]) - 1
        sep = o.get("t") or None
        key = lambda s, k=k, sep=sep: (s.split(sep)[k] if len(s.split(sep)) > k else "")
    if o.get("n"):
        def numkey(s, base=key):
            import re
            m = re.match(r"\s*(-?\d+(?:\.\d+)?)", base(s))
            return float(m.group(1)) if m else 0.0
        k2 = numkey
    else:
        k2 = key
    L.sort(key=k2, reverse=bool(o.get("r")))
    if o.get("u"):
        L = list(dict.fromkeys(L))
    return "".join(l + "\n" for l in L)


def c_uniq(a, stdin):
    o, paths = _flags(a)
    L = [l.rstrip("\n") for _, t in _read(paths, stdin) for l in _lines(t)]
    groups = []
    for l in L:
        if groups and groups[-1][0] == l:
            groups[-1][1] += 1
        else:
            groups.append([l, 1])
    if o.get("d"):
        groups = [g for g in groups if g[1] > 1]
    if o.get("u"):
        groups = [g for g in groups if g[1] == 1]
    return "".join((f"{c:>7} {l}\n" if o.get("c") else l + "\n") for l, c in groups)


def c_cut(a, stdin):
    o, paths = _flags(a, "dfc")
    sep = o.get("d", "\t")
    def sel(spec, n):
        idx = []
        for part in str(spec).split(","):
            if "-" in part:
                x, y = part.split("-")
                idx += range(int(x or 1), (int(y) if y else n) + 1)
            else:
                idx.append(int(part))
        return idx
    out = []
    for _, t in _read(paths, stdin):
        for l in _lines(t):
            l = l.rstrip("\n")
            if o.get("c"):
                out.append("".join(l[i - 1] for i in sel(o["c"], len(l)) if i <= len(l)))
            else:
                f = l.split(sep)
                out.append(sep.join(f[i - 1] for i in sel(o.get("f", "1"), len(f)) if i <= len(f)))
    return "".join(x + "\n" for x in out)


def c_find(a, stdin):
    roots = []
    while a and not a[0].startswith("-"):
        roots.append(a.pop(0))
    roots = roots or ["."]
    name = typ = None
    while a:
        k = a.pop(0)
        v = a.pop(0) if a else ""
        if k in ("-name", "-iname"):
            name = (v, k == "-iname")
        elif k == "-type":
            typ = v
    out = []
    for r in roots:
        for d, ds, fs in os.walk(r):
            ds.sort()
            entries = [(d, True)] if d == r else []
            entries += [(os.path.join(d, x), True) for x in ds] + [(os.path.join(d, x), False) for x in sorted(fs)]
            for p, isd in entries:
                if typ == "d" and not isd or typ == "f" and isd:
                    continue
                if name:
                    b = os.path.basename(p)
                    if not (fnmatch.fnmatch(b.lower(), name[0].lower()) if name[1] else fnmatch.fnmatchcase(b, name[0])):
                        continue
                if p not in out:
                    out.append(p)
    return "".join(p + "\n" for p in out)


def c_date(a, stdin):
    return time.strftime("%a %b %d %H:%M:%S %Z %Y") + "\n"


def c_whoami(a, stdin):
    return "pyodide\n"


def c_true(a, stdin):
    return ""


def c_false(a, stdin):
    raise _Err("", 1)


COMMANDS = {k[2:]: v for k, v in globals().items() if k.startswith("c_")}


# ------------------------------------------------------------- mini-interpréteur
def _expand(tokens):
    """tokens bruts (avec guillemets) -> arguments ; globbing seulement hors guillemets."""
    out = []
    for raw in tokens:
        quoted = "'" in raw or '"' in raw
        t = (shlex.split(raw) or [""])[0] if quoted else raw
        t = os.path.expanduser(t) if t.startswith("~") and not quoted else t
        if not quoted and any(ch in t for ch in "*?["):
            m = sorted(_glob.glob(t))
            out += m or [t]
        else:
            out.append(t)
    return out


def _run_argv(argv, stdin):
    if not argv:
        return 0, "", ""
    cmd, args = argv[0], list(argv[1:])
    f = COMMANDS.get(os.path.basename(cmd))
    if f is None:
        return 127, "", f"{cmd}: command not found (non disponible dans JupyterLite)\n"
    try:
        return 0, f(args, stdin), ""
    except _Err as e:
        msg = str(e)
        return e.code, "", (msg + "\n") if msg else ""
    except OSError as e:
        return 1, "", f"{cmd}: {e.strerror or e}\n"


def run_command(cmd, shell=False, stdin_text=None):
    """Exécute une commande (liste d'arguments, ou chaîne si shell=True).
    Renvoie (code_retour, stdout, stderr)."""
    if not shell or not isinstance(cmd, str):
        argv = shlex.split(cmd) if isinstance(cmd, str) else [str(x) for x in cmd]
        if shell:  # liste + shell=True : seul le 1er élément est la commande shell
            return run_command(argv[0], True, stdin_text)
        return _run_argv(argv, stdin_text)
    code, out, err = 0, "", ""
    for seq in _split(cmd, {";", "&&", "||"}, keep=True):
        text, op = seq
        if op == "&&" and code != 0 or op == "||" and code == 0:
            continue
        data = stdin_text
        stage_err = ""
        stages = _split(text, {"|"})
        for i, (st, _) in enumerate(stages):
            lex = shlex.shlex(st, posix=False, punctuation_chars=">")
            lex.whitespace_split = True
            toks = list(lex)
            redir = None
            if ">" in toks or ">>" in toks:
                k = toks.index(">>") if ">>" in toks else toks.index(">")
                redir = (toks[k], toks[k + 1] if k + 1 < len(toks) else None)
                toks = toks[:k]
            argv = _expand(toks)
            code, data, e = _run_argv(argv, data)
            stage_err += e
            if redir and redir[1]:
                with open(redir[1], "a" if redir[0] == ">>" else "w") as fh:
                    fh.write(data)
                data = ""
        out += data or ""
        err += stage_err
    return code, out, err


def _split(s, seps, keep=False):
    """Découpe une ligne shell sur ; && || | en respectant les guillemets."""
    parts, cur, q, i, prev = [], "", None, 0, None
    while i < len(s):
        c = s[i]
        if q:
            cur += c
            if c == q:
                q = None
        elif c in "'\"":
            q = c
            cur += c
        else:
            two = s[i:i + 2]
            if two in seps and two in ("&&", "||"):
                parts.append((cur, prev)); prev, cur = two, ""; i += 2; continue
            if c in seps and two not in ("&&", "||"):
                parts.append((cur, prev)); prev, cur = c, ""; i += 1; continue
            cur += c
        i += 1
    parts.append((cur, prev))
    return [(p.strip(), op) for p, op in parts if p.strip()]


# ------------------------------------------------------------ API subprocess
_real = {}


def _decode(x, text):
    if x is None:
        return None
    return x if text else x.encode()


def run(args, *, stdin=None, input=None, stdout=None, stderr=None, capture_output=False,
        shell=False, cwd=None, check=False, text=None, universal_newlines=None,
        encoding=None, errors=None, timeout=None, env=None, **kw):
    text = bool(text or universal_newlines or encoding or errors)
    if isinstance(input, bytes):
        input = input.decode()
    old = os.getcwd()
    try:
        if cwd:
            os.chdir(cwd)
        code, out, err = run_command(args, shell=shell, stdin_text=input)
    finally:
        if cwd:
            os.chdir(old)
    cap_out = capture_output or stdout == _sp.PIPE
    cap_err = capture_output or stderr == _sp.PIPE
    if stderr == _sp.STDOUT:
        out, err, cap_err = out + err, "", False
        cap_out = cap_out
    if not cap_out and out and stdout != _sp.DEVNULL:
        sys.stdout.write(out)
    if not cap_err and err and stderr != _sp.DEVNULL:
        sys.stderr.write(err)
    cp = _sp.CompletedProcess(args, code, _decode(out, text) if cap_out else None,
                              _decode(err, text) if cap_err else None)
    if check and code:
        raise _sp.CalledProcessError(code, args, cp.stdout, cp.stderr)
    return cp


def call(args, **kw):
    kw.pop("check", None)
    return run(args, **kw).returncode


def check_call(args, **kw):
    run(args, check=True, **kw)
    return 0


def check_output(args, **kw):
    kw.setdefault("stdout", _sp.PIPE)
    return run(args, check=True, **kw).stdout


def getstatusoutput(cmd):
    code, out, err = run_command(cmd, shell=True)
    return code, (out + err).rstrip("\n")


def getoutput(cmd):
    return getstatusoutput(cmd)[1]


class Popen:
    """Version minimale : la commande s'exécute immédiatement."""
    def __init__(self, args, stdin=None, stdout=None, stderr=None, shell=False, cwd=None,
                 text=None, universal_newlines=None, encoding=None, **kw):
        self.args, self._kw = args, dict(stdout=stdout, stderr=stderr, shell=shell, cwd=cwd,
                                         text=text or universal_newlines or encoding)
        self.returncode = None
        self._res = None
        self.stdout = self.stderr = None
        if stdin != _sp.PIPE:
            self._go(None)

    def _go(self, input):
        self._res = run(self.args, input=input, **self._kw)
        self.returncode = self._res.returncode
        if self._res.stdout is not None:
            self.stdout = (io.StringIO if self._kw["text"] else io.BytesIO)(self._res.stdout)

    def communicate(self, input=None, timeout=None):
        if self._res is None:
            self._go(input)
        return self._res.stdout, self._res.stderr

    def wait(self, timeout=None):
        if self._res is None:
            self._go(None)
        return self.returncode

    def poll(self):
        return self.returncode

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _os_system(cmd):
    code, out, err = run_command(cmd, shell=True)
    sys.stdout.write(out)
    sys.stderr.write(err)
    return code << 8


def _os_popen(cmd, mode="r", buffering=-1):
    code, out, err = run_command(cmd, shell=True)
    sys.stderr.write(err)
    return io.StringIO(out)


def install(force=False):
    """Remplace subprocess.* / os.system / os.popen (uniquement sous Pyodide)."""
    if sys.platform != "emscripten" and not force:
        return False
    for name, fn in dict(run=run, call=call, check_call=check_call, check_output=check_output,
                         getoutput=getoutput, getstatusoutput=getstatusoutput, Popen=Popen).items():
        _real.setdefault(name, getattr(_sp, name, None))
        setattr(_sp, name, fn)
    os.system, os.popen = _os_system, _os_popen
    return True


install()
