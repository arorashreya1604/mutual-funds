"""Your watchlist, holdings and diary. Saved on your own computer, and never on the public site."""
import json
import sys
from pathlib import Path

import streamlit as st

FILE = Path.home() / "mutual-fund-notes" / "my_space.json"
# The public site runs on Linux and is shared by everyone, so nothing is saved there.
ON_LAPTOP = sys.platform in ("win32", "darwin")
EMPTY = {"watch": [], "holdings": [], "diary": []}


def space():
    if "space" not in st.session_state:
        saved = {}
        if ON_LAPTOP and FILE.exists():
            try:
                saved = json.loads(FILE.read_text(encoding="utf-8"))
            except ValueError:
                FILE.replace(FILE.with_suffix(".damaged.json"))
        st.session_state["space"] = {name: saved.get(name, []) for name in EMPTY}
    return st.session_state["space"]


def save():
    if ON_LAPTOP:
        FILE.parent.mkdir(exist_ok=True)
        temporary = FILE.with_suffix(".tmp")
        temporary.write_text(json.dumps(space(), indent=1), encoding="utf-8")
        temporary.replace(FILE)


def toggle_watch(key):
    watch = space()["watch"]
    watch.remove(key) if key in watch else watch.append(key)
    save()


def remove(name, position):
    space()[name].pop(position)
    save()
