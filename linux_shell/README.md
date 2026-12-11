# linux_shell — commandes Linux dans JupyterLite

Pyodide (le Python de JupyterLite) tourne dans le navigateur et ne peut pas lancer de
processus : `subprocess.run(...)` y échoue avec `OSError: emscripten does not support processes`.

`linux_shell.py` réimplémente en Python pur les commandes vues en cours
(echo, pwd, ls, cd, mkdir, rmdir, rm, cp, mv, touch, cat, head, tail, wc, grep, sort,
uniq, cut, find, date, whoami) et remplace `subprocess.run/call/check_output/Popen`,
`os.system` et `os.popen`. Avec `shell=True`, le globbing (`*`), les tubes (`|`),
les redirections (`>`, `>>`) et `;`, `&&`, `||` fonctionnent.

Chargement automatique : la wheel installe `/etc/ipython/ipython_config.py`
(`exec_lines = ['import linux_shell']`), lu par le noyau Pyodide au démarrage.
Les étudiants n'ont rien à importer.

Reconstruire la wheel après modification :

    cd linux_shell && python build_wheel.py   # -> ../wheels/linux_shell-0.1.0-py3-none-any.whl
