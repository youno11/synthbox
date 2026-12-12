#!/usr/bin/env python3
"""Adds or removes a "Synthbox" system (its own icon) in EmulationStation on ArkOS.

    sudo python3 es_system.py on     add the system and put the logo into the active theme
    sudo python3 es_system.py off    remove the system again
    python3 es_system.py check FILE  dry run on a copy of es_systems.cfg (prints the result)

Safety: the original es_systems.cfg is kept as es_systems.cfg.synthbox.bak, the new file is
written only if it still parses as XML, and our block sits between two comment markers so
"off" removes exactly what "on" added. Needs only Python 3.5+.
"""
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET

MARK_START = "<!-- synthbox start -->"
MARK_END = "<!-- synthbox end -->"
LAUNCH_DIR = "/roms/synthbox/launch"
ICON_DIR = "/roms/synthbox/icon"
CFG_PATHS = ["/etc/emulationstation/es_systems.cfg", "/home/ark/.emulationstation/es_systems.cfg"]
THEME_ROOTS = ["/etc/emulationstation/themes", "/roms/themes", "/home/ark/.emulationstation/themes"]
SETTINGS = "/home/ark/.emulationstation/es_settings.cfg"
DEFAULT_COMMAND = 'sudo chmod 666 /dev/tty1; %ROM% 2&gt;&amp;1 &gt;/dev/tty1; printf "\\033c" &gt;&gt; /dev/tty1'


def tools_command(text):
    """copy the exact launch command ArkOS uses for its own Tools/Options entries"""
    for block in re.findall(r"<system>.*?</system>", text, re.S):
        name = re.search(r"<name>\s*([^<]*?)\s*</name>", block)
        cmd = re.search(r"<command>(.*?)</command>", block, re.S)
        if name and cmd and name.group(1).strip().lower() in ("tools", "options"):
            return cmd.group(1).strip()
    return DEFAULT_COMMAND


def strip_block(text):
    return re.sub(r"\s*" + re.escape(MARK_START) + r".*?" + re.escape(MARK_END), "", text, flags=re.S)


def add_block(text):
    text = strip_block(text)
    m = re.search(r"<systemList[^>]*>", text)
    if not m:
        raise ValueError("no <systemList> in the file")
    block = "\n".join([
        "",
        "  " + MARK_START,
        "  <system>",
        "    <name>synthbox</name>",
        "    <fullname>Synthbox</fullname>",
        "    <path>%s</path>" % LAUNCH_DIR,
        "    <extension>.sh .SH</extension>",
        "    <command>%s</command>" % tools_command(text),
        "    <platform>synthbox</platform>",
        "    <theme>synthbox</theme>",
        "  </system>",
        "  " + MARK_END,
    ])
    return text[:m.end()] + block + text[m.end():]


def parses(text):
    try:
        ET.fromstring(text.encode("utf-8"))
        return True
    except ET.ParseError:
        return False


def edit_file(path, enable):
    with open(path, encoding="utf-8", errors="surrogateescape") as f:
        old = f.read()
    new = add_block(old) if enable else strip_block(old)
    if new == old:
        print("unchanged: %s" % path)
        return True
    if parses(old) and not parses(new):
        print("NOT written, result would not parse: %s" % path)
        return False
    backup = path + ".synthbox.bak"
    if not os.path.exists(backup):
        shutil.copy2(path, backup)
    tmp = path + ".synthbox.tmp"
    with open(tmp, "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(new)
    os.replace(tmp, path)
    print("%s: %s" % ("added" if enable else "removed", path))
    return True


def active_theme():
    try:
        with open(SETTINGS, encoding="utf-8", errors="replace") as f:
            m = re.search(r'name="ThemeSet"\s+value="([^"]*)"', f.read())
            return m.group(1) if m else None
    except OSError:
        return None


def our_image(ext):
    """our logo in the same format as the file it stands in for, or None"""
    ext = ext.lower().lstrip(".")
    ext = "jpg" if ext == "jpeg" else ext
    p = os.path.join(ICON_DIR, "logo." + ext)
    return p if os.path.exists(p) else None


def place_logo(theme_dir):
    """Themes find a system's art by its theme name. Wherever the theme has art for "tools",
    make the same art for "synthbox": logos get our logo, other art is copied from tools."""
    done = 0
    for root, dirs, files in os.walk(theme_dir):
        if os.path.basename(root) == "synthbox" or "/synthbox/" in root + "/":
            continue
        for d in list(dirs):
            if d.lower() == "tools":
                src, dst = os.path.join(root, d), os.path.join(root, "synthbox")
                if not os.path.exists(dst):
                    shutil.copytree(src, dst)
                for r2, _, f2 in os.walk(dst):
                    for fn in f2:
                        base, ext = os.path.splitext(fn)
                        if "logo" in base.lower() and our_image(ext):
                            shutil.copyfile(our_image(ext), os.path.join(r2, fn))
                done += 1
        for fn in files:
            base, ext = os.path.splitext(fn)
            if not re.search(r"(^|[^a-z])tools($|[^a-z])", base.lower()):
                continue
            if ext.lower() not in (".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp", ".xml"):
                continue
            dst = os.path.join(root, re.sub("tools", "synthbox", fn, flags=re.I))
            is_logo = "logo" in base.lower() or "logo" in root.lower().replace(theme_dir.lower(), "")
            if is_logo and our_image(ext):
                shutil.copyfile(our_image(ext), dst)
            elif not os.path.exists(dst):
                shutil.copyfile(os.path.join(root, fn), dst)
            done += 1
    return done


def remove_logo(theme_dir):
    n = 0
    if os.path.basename(theme_dir.rstrip("/")) == "synthbox":
        return 0
    for root, dirs, files in os.walk(theme_dir, topdown=False):
        for d in dirs:
            if d == "synthbox" and os.path.basename(theme_dir) != "synthbox":
                shutil.rmtree(os.path.join(root, d), ignore_errors=True)
                n += 1
        for fn in files:
            if "synthbox" in fn.lower():
                try:
                    os.remove(os.path.join(root, fn))
                    n += 1
                except OSError:
                    pass
    return n


def theme_dirs():
    name = active_theme()
    print("active theme: %s" % name)
    out = []
    for r in THEME_ROOTS:
        if name and os.path.isdir(os.path.join(r, name)):
            out.append(os.path.join(r, name))
    return out


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "check":
        with open(sys.argv[2], encoding="utf-8") as f:
            new = add_block(f.read())
        print(new)
        print("parses: %s" % parses(new))
        return 0
    if len(sys.argv) < 2 or sys.argv[1] not in ("on", "off"):
        print(__doc__)
        return 1
    enable = sys.argv[1] == "on"
    found = [p for p in CFG_PATHS if os.path.isfile(p)]
    if not found:
        print("no es_systems.cfg found in %s" % ", ".join(CFG_PATHS))
        return 2
    ok = all(edit_file(p, enable) for p in found)
    for t in theme_dirs():
        if enable:
            print("theme %s: %d art files for synthbox" % (t, place_logo(t)))
        else:
            print("theme %s: removed %d synthbox files" % (t, remove_logo(t)))
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
