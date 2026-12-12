#!/usr/bin/env python3
# Diff two WPSD baseline snapshots and emit a decompile-based changelog skeleton.
# Usage: python3 -I baseline_diff.py <old_snapshot_dir> <new_snapshot_dir> [--out changelog.md]
# Prints a Markdown changelog scaffold: added/removed functions grouped by package,
# endpoint/asset/package/egress/dependency deltas, and a decompile TODO list
# (the added + removed WPSD functions are the targets to feed to run_decomp.sh).
import sys, os, json, argparse

def load(d,n):
    p=os.path.join(d,n)
    return [l.rstrip("\n") for l in open(p)] if os.path.exists(p) else []
def setf(d,n): return set(load(d,n))
def pkg_of(name):
    slash=name.rfind('/'); head=name[:slash+1] if slash>=0 else ''
    return head+name[slash+1:].split('.',1)[0]

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("old"); ap.add_argument("new"); ap.add_argument("--out",default="")
    a=ap.parse_args(); O,N=a.old,a.new
    mo=json.load(open(os.path.join(O,"manifest.json"))) if os.path.exists(os.path.join(O,"manifest.json")) else {}
    mn=json.load(open(os.path.join(N,"manifest.json"))) if os.path.exists(os.path.join(N,"manifest.json")) else {}
    out=[]
    out.append(f"# WPSD decompile-based changelog — {mo.get('label','?')} → {mn.get('label','?')}\n")
    out.append(f"- Go toolchain: {mo.get('go_toolchain')} → {mn.get('go_toolchain')}")
    out.append(f"- Binary SHA-256: `{mo.get('binary_sha256')}` → `{mn.get('binary_sha256')}`")
    oc,nc=mo.get("counts",{}),mn.get("counts",{})
    out.append("\n| metric | old | new | Δ |\n|---|---:|---:|---:|")
    for k in sorted(set(oc)|set(nc)):
        o,n=oc.get(k,0),nc.get(k,0); out.append(f"| {k} | {o} | {n} | {n-o:+d} |")

    def section(title,fn,grouped=False,budget=400):
        o,n=setf(O,fn),setf(N,fn); add,rem=sorted(n-o),sorted(o-n)
        out.append(f"\n## {title}  (+{len(add)} / -{len(rem)})")
        if not add and not rem: out.append("_no change_"); return add,rem
        if grouped:
            import collections
            for lbl,s in (("Added",add),("Removed",rem)):
                if not s: continue
                by=collections.defaultdict(list)
                for x in s: by[pkg_of(x)].append(x)
                out.append(f"\n**{lbl}** ({len(s)}) — by package:")
                for p in sorted(by):
                    out.append(f"- `{p}` ({len(by[p])}): "+", ".join(f"`{x.split('/')[-1]}`" for x in sorted(by[p])[:12])+(" …" if len(by[p])>12 else ""))
        else:
            if add: out.append("**Added:**\n"+"\n".join(f"- `{x}`" for x in add[:budget]))
            if rem: out.append("**Removed:**\n"+"\n".join(f"- `{x}`" for x in rem[:budget]))
        return add,rem

    section("WPSD packages","wpsd_packages.txt")
    section("Third-party packages (dependency changes)","thirdparty_packages.txt")
    fadd,frem=section("Functions (by name)","function_names.txt",grouped=True)
    section("API endpoints","endpoints.txt")
    section("Embedded assets (SPA/fonts/guide — content-hashed names)","asset_inventory.txt")
    section("Egress hosts","egress_hosts.txt")

    # decompile TODO: WPSD-internal added/changed funcs are the targets
    wadd=[x for x in fadd if x.startswith("wpsd/")]
    out.append("\n## Decompile TODO (feed to run_decomp.sh)")
    out.append(f"The {len(wadd)} ADDED wpsd/* functions below are the new/renamed behaviour to decompile and document. "
               "Resolve each to an address in the NEW wpsd.functions.json, append `addr<TAB>name` to targets.txt, and run run_decomp.sh.")
    out.append("```")
    out.extend(wadd[:600])
    out.append("```")
    out.append("\n_Removed wpsd/* functions indicate deleted/renamed features — confirm against the guide + endpoints delta above._")

    text="\n".join(out)+"\n"
    if a.out: open(a.out,"w").write(text); print("wrote",a.out,f"({len(text)} bytes)")
    else: print(text)

if __name__=="__main__": main()
