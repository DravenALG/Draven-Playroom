"""All frame bounds are half open. Visuals, captions, previews and music use this score."""

from dataclasses import dataclass

FPS = 30
OPEN = 102
CLOSE = 1224
END = 1380
CUT = 42
LENGTH = 102
STAMP = 1308


@dataclass(frozen=True)
class Chapter:
    title: str
    object: str
    image: str
    medium: str


ITEMS = [
    Chapter("石花山", "granite", "park", "版画演绎"),
    Chapter("台城步行街", "shop", "street", "台山实景"),
    Chapter("台山一中", "oculus", "school", "版画演绎"),
    Chapter("梅家大院", "stucco", "mei", "台山实景"),
    Chapter("上川岛", "rope", "island", "台山实景"),
    Chapter("下川岛", "coconut", "isles", "版画演绎"),
    Chapter("台山黄鳝饭", "rice", "stove", "版画演绎"),
    Chapter("汶村五味鹅", "wen", "goosehouse", "版画演绎"),
    Chapter("台山生蚝", "shell", "fishery", "版画演绎"),
    Chapter("排球之乡", "ball", "sports", "版画演绎"),
    Chapter("华侨之乡", "mark", "rail", "历史照片"),
]
TRACK = [(OPEN + LENGTH * i, c) for i, c in enumerate(ITEMS)]
assert len(ITEMS) == 11 and TRACK[-1][0] + LENGTH == CLOSE
CUTS = [(0, "origin")]
for n, c in TRACK:
    CUTS.extend([(n, c.object), (n + CUT, c.image)])
CUTS.extend([(CLOSE, "letter"), (STAMP, "postmark"), (END, "end")])
INVITATION = "走进看看"
WORDS = "见字如面，还是想见你一面。"
