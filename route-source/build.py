#!/usr/bin/env python3
"""Build a standalone HTML board from the route assets and accepted assignments."""
import argparse
import base64
import json
import re
from html import escape
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / 'assets'
STORY_DIR = ROOT / 'tablo' / 'stories'
NS = '{http://www.w3.org/2000/svg}'
DAYS = ('Исследование', 'Калибровка', 'Фокусировка')
BADGE_COLORS = ('green', 'orange')
STATES = (
    'У старта',
    'Исследование принято',
    'Карта отмечена',
    'Свой маршрут выбран',
)
FINISH_STATUS = 'Маршрут построен'
START = (78, 294)
FORK = (185, 207)
# The visible upper branch of the main rail, starting at fork height.
UPPER_BRANCH = 'M 180.3817 174 C 183.724 154.726 185.4564 138.2168 204 124 C 235 101 267 121 307 82'
UPPER_END = (307, 82)


def data_url(path, mime):
    blob = base64.b64encode(path.read_bytes()).decode('ascii')
    return f'data:{mime};base64,{blob}'


def story_filename(completed):
    days = '-'.join(str(day) for day in sorted(completed)) or 'start'
    return Path(f'marshrut-{days}.mp4')


def numbered_badge(number):
    series, digit = divmod(number - 1, 9)
    if 0 <= series < len(BADGE_COLORS):
        return BADGE_COLORS[series], digit + 1
    return None


def story_page_slug(number):
    if badge := numbered_badge(number):
        color, digit = badge
        return f'{color}-{digit}'
    return str(number)


def story_download(completed):
    video = story_filename(completed)
    if not (STORY_DIR / video).is_file():
        return ''
    return (
        f'<a class="story-download" href="./stories/{video}" '
        'download="marshrut-proyavlennosti-storis.mp4">Скачать сторис</a>'
    )


def read_board(path=ROOT / 'participants.json'):
    return validate_board(json.loads(path.read_text(encoding='utf-8')))


def validate_board(board):
    number = board['currentDay']
    if type(number) is not int or number not in (1, 2, 3):
        raise ValueError('currentDay должен быть числом 1, 2 или 3.')
    seen = set()
    for person in board['participants']:
        number = person['number']
        if type(number) is not int or number <= 0 or number in seen:
            raise ValueError(f'Некорректный или повторный номер участника: {number}')
        seen.add(number)
        submitted = person['completed']
        if any(type(day) is not int or not 1 <= day <= board['currentDay'] for day in submitted):
            raise ValueError(f'У участника № {number} указано ещё не открытое задание.')
        if len(set(submitted)) != len(submitted):
            raise ValueError(f'У участника № {number} повторяются номера заданий.')
        emoji = person.get('emoji')
        if emoji and not re.fullmatch(r'[a-z0-9-]+\.(svg|png)', emoji):
            raise ValueError(f'Некорректное имя файла эмодзи у участника № {number}.')
    return board


def paths(element):
    return [path.attrib['d'] for path in element.findall(f'./{NS}path')]


def geometry():
    logo = ElementTree.parse(ASSETS / 'marshrut-bezhevaya-tochka.svg').getroot().find(f'./{NS}g')
    return logo.attrib['transform'], paths(logo.find(f'./{NS}g')), paths(logo)[0]


def svg_path(shape, style):
    return f'<path class="{style}" d="{escape(shape, quote=True)}"/>'


def svg_track(completed, route):
    transform, rails, entry = route
    shapes = [svg_path(rail, 'rail') for rail in rails]
    if 1 in completed:
        shapes.append(svg_path(entry, 'painted'))
    if 3 in completed:
        shapes.append(svg_path(UPPER_BRANCH, 'painted'))
        x, y = UPPER_END
        shapes.append(f'<circle cx="{x}" cy="{y}" r="6" fill="#ffefcd"/>')
    drawing = f'<g transform="{escape(transform, quote=True)}">{"".join(shapes)}</g>'
    if 2 in completed:
        x, y = FORK
        drawing += (
            f'<g transform="translate({x} {y})">'
            '<circle r="16" stroke="#2d4f36" stroke-width="2.5" fill="#ffefcd"/>'
            '<path d="M-7 0l5 5 9-10" fill="none" stroke="#2d4f36" stroke-width="3.5" '
            'stroke-linecap="round" stroke-linejoin="round"/></g>'
        )
    else:
        x, y = FORK if 1 in completed else START
        drawing += f'<circle cx="{x}" cy="{y}" r="8.5" fill="#ffefcd"/>'
    return f'<svg class="mini-route" viewBox="32 36 365 288" aria-hidden="true">{drawing}</svg>'


def participant_number(person):
    number = person['number']
    emoji = person.get('emoji')
    if not emoji:
        return f'<span class="participant-number">№ {number}</span>'
    mime = 'image/svg+xml' if emoji.endswith('.svg') else 'image/png'
    alt = f'Участник {number}'
    if (badge := numbered_badge(number)) and badge[0] == 'orange' and emoji == f'orange-{badge[1]}.svg':
        alt = f'Участник {badge[1]}, оранжевый номер'
    return (
        '<span class="participant-number">'
        f'<img src="{data_url(ASSETS / emoji, mime)}" width="64" height="64" alt="{alt}"></span>'
    )


def day_pills(completed):
    pills = []
    for day in range(1, len(DAYS) + 1):
        accepted = day in completed
        modifier = ' is-accepted' if accepted else ''
        status = 'принято' if accepted else 'ожидается'
        pills.append(
            f'<li class="day-pill{modifier}">#день{day}<span class="sr-only">, {status}</span></li>'
        )
    return f'<ul class="day-pills" aria-label="Задания по дням">{"".join(pills)}</ul>'


def route_info(completed, route):
    return (
        '<div class="route-info"><div class="task-column">'
        '<p class="mobile-column-label">Задания</p>'
        f'{day_pills(completed)}</div><div class="route-column">'
        '<p class="mobile-column-label route-label">Маршрут <span aria-hidden="true">↓</span></p>'
        f'{svg_track(completed, route)}</div></div>'
    )


def track_rows(people, route):
    rows = []
    for person in people:
        completed = person['completed']
        status = (
            FINISH_STATUS if len(completed) == len(DAYS)
            else STATES[max(completed, default=0)]
        )
        rows.append(
            f'<li class="track-row"><div class="participant-info">{participant_number(person)}'
            '<div class="status-column"><p class="mobile-column-label">Статус</p>'
            f'<p class="participant-status">{status}</p>{story_download(completed)}</div></div>'
            f'{route_info(completed, route)}</li>'
        )
    rows.append(
        '<li class="track-row place-row"><p class="place-title">Твоё местечко</p>'
        f'{route_info([], route)}</li>'
    )
    return '\n          '.join(rows)


def build(board=None):
    board = read_board() if board is None else validate_board(board)
    font_files = (
        (400, 'nunito-regular.ttf'),
        (800, 'nunito-extrabold.ttf'),
        (900, 'nunito-black.ttf'),
    )
    fonts = '\n'.join(
        '@font-face{font-family:Nunito;font-weight:' + str(weight) + ';font-style:normal;'
        f'src:url("{data_url(ASSETS / filename, "font/ttf")}") format("truetype");font-display:swap;}}'
        for weight, filename in font_files
    )
    variables = {
        'FONTS': fonts,
        'LOGO': data_url(ASSETS / 'marshrut-bezhevaya-tochka.svg', 'image/svg+xml'),
        'BRAND_LOGO': data_url(ASSETS / 'zhazhda-poryadka-mark.svg', 'image/svg+xml'),
        'ELF': data_url(ROOT / 'tablo' / 'elfiyka.png', 'image/png'),
        'CSS': (ROOT / 'board.css').read_text(encoding='utf-8'),
        'TRACK_ROWS': track_rows(board['participants'], geometry()),
        'EXPORT_JS': (ROOT / 'board-export.js').read_text(encoding='utf-8'),
    }
    template = (ROOT / 'board.html').read_text(encoding='utf-8')
    return re.sub(r'\{\{([A-Z_]+)\}\}', lambda token: variables[token.group(1)], template)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, nargs='?', default=ROOT / 'tablo' / 'index.html')
    dest = parser.parse_args().output
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(build(), encoding='utf-8')


if __name__ == '__main__':
    main()
