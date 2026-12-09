import pathlib, re, sys, shutil, xml.etree.ElementTree as ET
root=pathlib.Path(sys.argv[1])
activity=sys.argv[2]
repo=pathlib.Path(sys.argv[3])
path=root/(activity.replace(".","/")+".smali")
if not path.is_file():
    raise SystemExit("Launcher class not in primary dex: "+str(path))
s=path.read_text()
method=re.search(r"(?ms)^\.method[^\n]*\bonCreate\(Landroid/os/Bundle;\)V[^\n]*\n.*?^\.end method\s*$",s)
if not method:
    raise SystemExit("Launcher has no onCreate override")
body=method.group()
call=re.search(r"(?m)^[ \t]*invoke-super(?:/range)?[^\n]*->onCreate\(Landroid/os/Bundle;\)V[^\n]*$",body)
if not call:
    raise SystemExit("Launcher onCreate has no superclass call")
inject="\n    invoke-static/range {p0 .. p0}, Lcom/eclipse/seed/SaveSeed;->seed(Landroid/content/Context;)V\n"
body=body[:call.end()]+inject+body[call.end():]
path.write_text(s[:method.start()]+body+s[method.end():])
helper=root/"com/eclipse/seed/SaveSeed.smali"
helper.parent.mkdir(parents=True,exist_ok=True)
shutil.copyfile(repo/"tools/SaveSeed.smali",helper)
warrior=ET.parse(repo/"users.xml").find(".//Warrior")
assert warrior is not None
assert all(warrior.get(k)==v for k,v in {"Money":"999999999","Bonus":"999999999","Level":"52"}.items())
print("Patched launcher",activity)
