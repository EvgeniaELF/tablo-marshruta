#!/usr/bin/env python3
"""Generate a Pages artifact and verify the corresponding public version."""

import argparse
from itertools import combinations
import json
import os
import re
from shutil import copyfile
from string import Template
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from build import ASSETS, DAYS, ROOT, STORY_DIR, build, participant_number, story_filename, story_page_slug

PAGE_URL = "https://evgeniaelf.github.io/tablo-marshruta/"


def identifier():
    value = os.environ.get("PUBLICATION_ID", "")
    if not re.fullmatch(r"[a-f0-9]{32}", value):
        raise ValueError("Укажи идентификатор публикации из 32 шестнадцатеричных цифр.")
    return value


def marker(value):
    return f"<!-- marshrut-publication:{value} -->"


def story_pages(board, value):
    directory = ROOT / "tablo" / "storis"
    directory.mkdir(exist_ok=True)
    copyfile(ASSETS / "nunito-extrabold.ttf", directory / "nunito-extrabold.ttf")
    template = Template((ROOT / "story-page.html").read_text(encoding="utf-8"))
    for participant in board["participants"]:
        page = directory / story_page_slug(participant["number"])
        page.mkdir(exist_ok=True)
        video = f"../../stories/{story_filename(participant['completed'])}"
        html = template.substitute(badge=participant_number(participant), video=video)
        (page / "index.html").write_text(html + "\n" + marker(value) + "\n", encoding="utf-8")


def render(value):
    days = range(1, len(DAYS) + 1)
    for count in range(len(DAYS) + 1):
        for accepted in combinations(days, count):
            story = STORY_DIR / story_filename(accepted)
            if not story.is_file():
                raise FileNotFoundError(f"В комплекте нет stories/{story.name}")
    board = json.loads(os.environ["ROUTE_BOARD"])
    html = build(board)
    story_pages(board, value)
    (ROOT / "tablo" / "index.html").write_text(html + "\n" + marker(value) + "\n", encoding="utf-8")
    print(f"Табло собрано для {len(board['participants'])} участниц.")


def verify(value):
    expected = marker(value).encode()
    for attempt in range(24):
        request = Request(
            PAGE_URL + f"?publication={value}&check={attempt}",
            headers={"Cache-Control": "no-cache", "User-Agent": "marshrut-board-publication"},
        )
        try:
            with urlopen(request, timeout=8) as response:
                if expected in response.read():
                    print("Опубликованная страница проверена.")
                    return
        except (URLError, OSError):
            pass
        time.sleep(10)
    raise RuntimeError("На публичной странице пока не видна новая версия табло.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "verify"])
    args = parser.parse_args()
    (render if args.command == "build" else verify)(identifier())
