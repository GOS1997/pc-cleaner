"""python -m pc_cleaner          open the app
python -m pc_cleaner --scan   dry run: print what would be cleaned, delete nothing"""
import sys


def fmt(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024


def dry_run(show_items):
    from .scanner import scan
    from .store import load_settings
    r = scan(load_settings(), lambda t, f: print("scanning", t, file=sys.stderr))
    one_tap = 0
    for c in r["categories"]:
        if c.get("off"):
            print(f"[opt ] {c['name']:<24} (optional tool, switched off)")
            continue
        mark = "view" if c.get("view") else "on " if c["enabled"] else ("pick" if c["pick"] == "manual" else "off")
        print(f"[{mark}] {c['name']:<24} {fmt(c['size']):>10}  {c['files']} files")
        one_tap += sum(i["size"] for i in c["items"] if i["checked"])
        if show_items:
            for i in c["items"][:show_items]:
                print(f"        {fmt(i['size']):>10}  {i['label']}   [{i['path']}]")
    d = r["disk"]
    print(f"\nOne-tap Clean would free about {fmt(one_tap)}.  Disk free {fmt(d['free'])} of {fmt(d['total'])}.")


def main():
    if "--scan" in sys.argv:
        n = 0
        if "--items" in sys.argv:
            n = int(sys.argv[sys.argv.index("--items") + 1])
        dry_run(n)
        return
    from .app import run
    run()


if __name__ == "__main__":
    main()
