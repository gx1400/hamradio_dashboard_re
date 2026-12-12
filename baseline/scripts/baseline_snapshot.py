#!/usr/bin/env python3
# WPSD release-baseline snapshot generator (decompile-based changelog tooling).
# Produces version-stable, diffable inventories from the GoReSym/functions JSON,
# the OpenAPI spec, and `strings` of the main binary. Reads only metadata we
# already produced plus `strings` output; never executes the target binary.
#
# Usage:
#   python3 -I baseline_snapshot.py \
#     --label 2026.12.27 \
#     --binary  /path/extracted/wpsd \
#     --functions /path/wpsd.functions.json \
#     --openapi /path/apidoc/api_doc_*.json \
#     --image-xz /path/WPSD-Palisade-<v>-arm64.img.xz \
#     --out /opt/data/work/re-out/baseline/v<label>
import argparse, json, os, re, subprocess, hashlib, glob, sys

def sh(cmd): return subprocess.run(["bash","-c",cmd],capture_output=True,text=True).stdout
def sha256(p):
    if not p or not os.path.exists(p): return None
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()

def pkg_of(name):
    # Collapse any Go symbol to its import path/package. Go import paths use '/'
    # separators; the package name is the segment after the last '/', and the
    # first '.' after that introduces the symbol (handles methods, -fm, .func1,
    # generics, closures uniformly).
    slash=name.rfind('/')
    head=name[:slash+1] if slash>=0 else ''
    rest=name[slash+1:]
    return head+rest.split('.',1)[0]

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--label",required=True)
    ap.add_argument("--binary",required=True)
    ap.add_argument("--functions",required=True)
    ap.add_argument("--openapi",default="")
    ap.add_argument("--image-xz",default="")
    ap.add_argument("--out",required=True)
    a=ap.parse_args()
    os.makedirs(a.out,exist_ok=True)
    W=lambda n,lines: open(os.path.join(a.out,n),"w").write("\n".join(lines)+("\n" if lines else ""))

    # 1) functions + packages
    funcs=json.load(open(a.functions))
    if isinstance(funcs,dict):   # tolerate {name:addr} or {"functions":[...]}
        funcs=funcs.get("functions",[{"name":k,"start":v} for k,v in funcs.items()])
    rows=[]; pkgs={}
    for f in funcs:
        nm=f.get("name") or f.get("Name"); 
        if not nm: continue
        st=f.get("start",f.get("Start",0))
        rows.append((nm, st if isinstance(st,int) else int(str(st),0) if str(st).startswith("0x") else 0))
        pkgs[pkg_of(nm)]=pkgs.get(pkg_of(nm),0)+1
    rows.sort(key=lambda r:r[0])
    W("function_inventory.tsv",[f"{n}\t0x{addr:x}" for n,addr in rows])
    # names-only (address-independent; the stable diff key)
    W("function_names.txt",sorted({n for n,_ in rows}))
    wpsd_pkgs=sorted(p for p in pkgs if p.startswith("wpsd/"))
    third=sorted(p for p in pkgs if not p.startswith(("wpsd/","main","type.","go:","internal/","runtime","reflect","crypto","net","os","sync","time","fmt","encoding","bytes","strings","math","sort","io","bufio","context","syscall","unicode","hash","compress","vendor/")))
    W("package_inventory.txt",[f"{pkgs[p]:5d}  {p}" for p in sorted(pkgs,key=lambda p:(-pkgs[p],p))])
    W("wpsd_packages.txt",wpsd_pkgs)
    W("thirdparty_packages.txt",third)

    # 2) strings-derived: assets, egress hosts, go version, build id
    blob=sh(f"strings -n 4 {a.binary!r}")
    # assets are embedded mid-blob (Go concatenates rodata strings) -> substring regex, not startswith
    # non-greedy + explicit extension set so each match stops at the first real
    # extension instead of running across glued neighbours in Go's rodata blob
    assets=sorted(set(re.findall(r'embedded/(?:dist|portal)/[A-Za-z0-9_][A-Za-z0-9_./-]*?\.(?:js|css|woff2?|ttf|png|svg|ico|map|md|txt|json|webmanifest|html|wasm)(?:\.gz)?',blob)))
    W("asset_inventory.txt",assets)                      # content-hashed filenames: great churn signal
    # Raw host candidates (noisy: Go string packing glues neighbours). Kept for
    # diff-sensitivity; the authoritative egress list is doc 10 / egress_hosts_canonical.txt.
    raw=sorted(set(re.findall(r'(?:[a-z0-9-]+\.)+(?:wpsd\.(?:radio|direct)|ham-tak\.org|brandmeister\.network|tgif\.network|freestar\.network|telegram\.org|discord\.com|pushover\.net)',blob)))
    W("egress_hosts_raw.txt",raw)
    # Canonical: longest valid registrable-host suffix seen, de-glued to known zones.
    zones=("wpsd.radio","wpsd.direct","ham-tak.org","brandmeister.network","tgif.network","freestar.network","telegram.org","discord.com","pushover.net")
    canon=set()
    for h in raw:
        for z in zones:
            if h.endswith(z):
                sub=h[:-len(z)].rstrip(".")
                # keep only the last DNS label before the zone (strips glued prefixes)
                lastlabel=sub.split(".")[-1] if sub else ""
                canon.add((lastlabel+"." if lastlabel else "")+z)
                break
    hosts=sorted(canon)
    W("egress_hosts.txt",hosts)
    gov=sh(f"strings -n 4 {a.binary!r} | grep -aoE '^go1\\.[0-9]+(\\.[0-9]+)?$' | sort -u | head -1").strip()
    bid=sh(f"readelf -n {a.binary!r} 2>/dev/null | grep -A1 -i 'build id' | tail -1").strip()

    # 3) OpenAPI endpoints
    ep=[]
    opath=a.openapi
    if opath and ("*" in opath or "?" in opath):
        g=glob.glob(opath); opath=g[0] if g else ""
    if opath and os.path.exists(opath):
        try:
            spec=json.load(open(opath))
            for path,ops in (spec.get("paths") or {}).items():
                for method in ops:
                    if method.lower() in ("get","post","put","delete","patch","head","options"):
                        ep.append(f"{method.upper():7} {path}")
        except Exception as e: ep=[f"# openapi parse error: {e}"]
    ep.sort(key=lambda x:x.split(None,1)[-1] if " " in x else x)
    W("endpoints.txt",ep)

    # 4) manifest
    man={
        "label":a.label,
        "wpsd_version":a.label,
        "go_toolchain":gov,
        "go_build_id":bid,
        "arch":"arm64","os":"linux",
        "image_xz":os.path.basename(a.image_xz) if a.image_xz else None,
        "image_xz_sha256":sha256(a.image_xz),
        "binary":os.path.basename(a.binary),
        "binary_sha256":sha256(a.binary),
        "counts":{"functions":len(rows),"function_names":len({n for n,_ in rows}),
                  "packages":len(pkgs),"wpsd_packages":len(wpsd_pkgs),
                  "thirdparty_packages":len(third),"endpoints":len(ep),
                  "assets":len(assets),"egress_hosts":len(hosts)},
    }
    open(os.path.join(a.out,"manifest.json"),"w").write(json.dumps(man,indent=2)+"\n")
    print(json.dumps(man,indent=2))

if __name__=="__main__": main()
