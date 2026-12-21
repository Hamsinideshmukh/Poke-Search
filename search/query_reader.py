"""Reads a search query into the same 22 questions that System One answered for every image.

Valen labels the images offline, but reading a query with it took about 42 s on a laptop CPU and it
added traits the query never mentioned. This reader is instant and only uses words that are really
in the query. Anything it does not recognise is still covered by SigLIP.
"""
import re
from pathlib import Path
import yaml

NEGATIONS = {"no", "not", "without", "non", "never", "lacking"}

# Extra words for each answer, beyond what questions.yaml already says.
EXTRA = {
    "main_colour": {"yellow": ["golden", "gold"], "gray": ["grey", "silver"], "purple": ["violet", "lilac"],
                    "white": ["cream"], "black": ["dark coloured"], "brown": ["tan", "beige"], "pink": ["rosy"]},
    "looks_like": {"mouse": ["rat", "rodent", "squirrel", "hamster"], "cat": ["kitten", "lion", "tiger"],
                   "dog": ["puppy", "wolf", "hound"], "bird": ["duck", "owl", "penguin", "chick"],
                   "fish": ["shark", "whale", "seal"], "insect": ["bug", "beetle", "spider", "butterfly", "caterpillar", "bee"],
                   "plant": ["flower", "tree", "fruit", "mushroom", "seed"], "human": ["person", "humanoid", "girl", "boy", "man", "woman"],
                   "dinosaur": ["dino"], "horse": ["deer", "cow", "goat", "sheep", "pony", "bull"],
                   "elephant": ["rhino", "hippo", "pig"], "sea_creature": ["jellyfish", "octopus", "crab", "starfish", "shellfish"],
                   "snake": ["worm", "eel", "serpent"], "lizard": ["crocodile", "salamander", "gecko"], "frog": ["toad"],
                   "turtle": ["tortoise"], "rock": ["stone", "boulder", "crystal"], "robot": ["machine", "mech"],
                   "object": ["ball", "sword", "lamp", "bell", "toy"], "ghost": ["spirit", "phantom"]},
    "element": {"fire": ["flame", "flaming", "burning", "hot"], "water": ["aquatic", "sea", "ocean", "swimming"],
                "electric": ["lightning", "thunder", "electricity", "spark", "sparks"], "grass": ["leafy", "nature"],
                "ice": ["icy", "snow", "frozen", "frost"], "psychic": ["mystic", "mind"], "poison": ["toxic", "venom"],
                "ghost": ["spooky", "haunted"], "steel": ["metal", "metallic", "iron"], "dark": ["evil", "shadow", "sinister"],
                "fairy": ["magical", "sparkly"], "fighting": ["fighter", "muscular", "boxer"], "flying": ["flies", "flyer"],
                "ground": ["sand", "mud", "earth"]},
}
TRAITS = {
    "round_body": ["round", "chubby", "ball shaped", "ball-shaped", "spherical", "fat", "plump", "chunky", "circular", "roundish"],
    "long_body": ["long", "slender", "thin", "skinny", "snake-like"],
    "four_legs": ["four legs", "four-legged", "quadruped", "on all fours"],
    "two_legs": ["two legs", "two-legged", "upright", "bipedal", "standing"],
    "wings": ["wing", "wings", "winged"],
    "tail": ["tail", "tails"],
    "horns": ["horn", "horns", "horned", "antler", "antlers"],
    "big_ears": ["big ears", "large ears", "huge ears", "long ears"],
    "pointy_ears": ["pointy ears", "pointed ears", "pointy-eared"],
    "fur": ["fur", "furry", "fluffy", "fuzzy", "hairy"],
    "flames": ["flames", "on fire", "burning", "fiery"],
    "shell": ["shell", "shelled"],
    "spikes": ["spike", "spikes", "spiky", "spiny", "thorns", "thorny"],
    "claws_or_fangs": ["claws", "fangs", "sharp teeth", "clawed"],
    "tentacles": ["tentacle", "tentacles"],
    "leaf_or_flower": ["leaf", "leaves", "leafy", "flower", "flowers", "petal", "petals"],
    "cute": ["cute", "adorable", "sweet", "kawaii"],
    "fierce": ["fierce", "scary", "angry", "menacing", "aggressive", "mean"],
}


def _phrases(definition: str) -> list[str]:
    """'blue, light blue or navy' -> ['blue', 'light blue', 'navy']; drops filler like 'a', 'an'."""
    parts = re.split(r",|\bor\b|\band\b|\bsuch as\b", definition.lower())
    words = [re.sub(r"^(an?|the)\s+", "", p.strip()) for p in parts]
    return [w for w in words if w and len(w) > 2 and "pokemon" not in w and len(w.split()) <= 2]


class QueryReader:
    def __init__(self, questions_file: Path):
        config = yaml.safe_load(Path(questions_file).read_text(encoding="utf-8"))
        self.options = {name: list(q["options"]) for name, q in config["choice"].items()}
        self.vocab = {}                                    # question -> {phrase: option}
        for q in ("main_colour", "looks_like", "element"):
            table = {}
            for option, definition in config["choice"][q]["options"].items():
                if option in ("other", "unclear", "none"):
                    continue
                for phrase in [option.replace("_", " "), *(_phrases(definition) if q != "element" else []),
                               *EXTRA.get(q, {}).get(option, [])]:
                    table.setdefault(phrase, option)
            self.vocab[q] = table

    @staticmethod
    def _find(text: str, phrase: str) -> list[int]:
        return [m.start() for m in re.finditer(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", text)]

    @staticmethod
    def _negated(text: str, start: int) -> bool:
        before = re.findall(r"[a-z]+", text[max(0, start - 25):start])[-3:]
        return any(w in NEGATIONS for w in before)

    def read(self, query: str) -> dict[str, dict[str, float]]:
        """Same shape as the image labels' query side: {question: {option: weight}} plus trait wants/avoids."""
        text = " " + query.lower().replace("pokémon", "pokemon") + " "
        found: dict[str, list] = {}
        for q, table in self.vocab.items():               # longest phrases first, so "light blue" beats "blue"
            taken = []
            for phrase in sorted(table, key=len, reverse=True):
                for start in self._find(text, phrase):
                    if any(s <= start < e for s, e in taken):
                        continue
                    taken.append((start, start + len(phrase)))
                    found.setdefault(q, []).append((start, table[phrase], self._negated(text, start)))
        answers = {}
        colours = sorted(found.pop("main_colour", []))
        if colours:                                       # first colour = main, second = second colour
            answers["main_colour"] = self._choice("main_colour", colours[0])
            if len(colours) > 1 and colours[1][1] != colours[0][1]:
                answers["second_colour"] = self._choice("second_colour", colours[1])
        for q, hits in found.items():
            answers[q] = self._choice(q, sorted(hits)[0])
        for trait, words in TRAITS.items():
            for phrase in sorted(words, key=len, reverse=True):
                starts = self._find(text, phrase)
                if starts:
                    answers[trait] = {"wants": 0.0 if self._negated(text, starts[0]) else 1.0}
                    break
        return answers

    def _choice(self, q: str, hit) -> dict[str, float]:
        _, option, negated = hit
        options = [o for o in self.options[q] if o not in ("none", "other", "unclear")]
        if negated:                                       # "not yellow": any other answer is fine
            rest = [o for o in options if o != option]
            return {o: 1 / len(rest) for o in rest}
        return {option: 1.0}
