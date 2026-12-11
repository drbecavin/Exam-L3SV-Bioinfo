import zipfile, hashlib, base64, os, sys
V="0.1.0"; name="linux_shell"; out=f"../wheels/{name}-{V}-py3-none-any.whl"
os.makedirs("../wheels",exist_ok=True)
files={f"{name}.py":open(f"{name}.py","rb").read(),
       f"{name}-{V}.data/data/etc/ipython/ipython_config.py":b"# linux_shell : commandes Linux (subprocess, os.system) dans JupyterLite\nc.InteractiveShellApp.exec_lines.append('import linux_shell')\n",
       f"{name}-{V}.dist-info/METADATA":f"Metadata-Version: 2.1\nName: {name.replace('_','-')}\nVersion: {V}\nSummary: Emulation of basic Linux commands (subprocess, os.system) for JupyterLite/Pyodide\n".encode(),
       f"{name}-{V}.dist-info/WHEEL":b"Wheel-Version: 1.0\nGenerator: handmade\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
rec=[]
with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
    for k,v in files.items():
        z.writestr(k,v); h=base64.urlsafe_b64encode(hashlib.sha256(v).digest()).rstrip(b"=").decode()
        rec.append(f"{k},sha256={h},{len(v)}")
    rec.append(f"{name}-{V}.dist-info/RECORD,,"); z.writestr(f"{name}-{V}.dist-info/RECORD","\n".join(rec)+"\n")
print(out)
