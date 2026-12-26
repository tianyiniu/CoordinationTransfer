"""Hanabi rules in plain Python. Follows the rules and observation format of DeepMind's Hanabi Learning Environment."""

import random

COLORS = "RYGWB"
COPIES = (3, 2, 2, 2, 1)  # cards of each rank per color. Ranks count from 0
INFO_TOKENS, LIVES = 8, 3


class Card:
    """A card with what its holder knows about it from hints."""

    def __init__(self, color, rank):
        self.color, self.rank = color, rank
        self.hinted = {"color": None, "rank": None}
        self.possible = {"color": list(COLORS), "rank": list(range(len(COPIES)))}

    def hint(self, kind, value):
        if getattr(self, kind) == value:
            self.hinted[kind], self.possible[kind] = value, [value]
        else:
            self.possible[kind] = [v for v in self.possible[kind] if v != value]

    def face(self):
        return {"color": self.color, "rank": self.rank}

    def knowledge(self):
        return dict(
            self.hinted, possible_colors=list(self.possible["color"]), possible_ranks=list(self.possible["rank"])
        )


class HanabiEnv:
    def __init__(self, players, seed):
        if not 2 <= players <= 5:
            raise ValueError("Hanabi needs 2 to 5 players")
        self.players, self.seed = players, seed

    def reset(self):
        self.deck = [(c, r) for c in COLORS for r, n in enumerate(COPIES) for _ in range(n)]
        random.Random(self.seed).shuffle(self.deck)
        self.deck.reverse()  # cards are dealt from the end
        self.fireworks = dict.fromkeys(COLORS, 0)
        self.info, self.lives, self.discards = INFO_TOKENS, LIVES, []
        self.current = 0
        self.turns_left = self.players  # counts down once the deck is empty
        size = 5 if self.players < 4 else 4
        self.hands = [[Card(*self.deck.pop()) for _ in range(size)] for _ in range(self.players)]
        return self.observe()

    def step(self, move):
        if move not in self.legal_moves():
            raise ValueError(f"Illegal move {move}")
        before = self.score()
        if not self.deck:
            self.turns_left -= 1
        kind = move["action_type"]
        if kind in ("PLAY", "DISCARD"):
            hand = self.hands[self.current]
            card = hand.pop(move["card_index"])
            if kind == "DISCARD":
                self.discards.append(card)
                self.info += 1
            elif self.fireworks[card.color] == card.rank:
                self.fireworks[card.color] += 1
                if self.fireworks[card.color] == len(COPIES):  # a finished stack returns a token
                    self.info = min(self.info + 1, INFO_TOKENS)
            else:
                self.discards.append(card)
                self.lives -= 1
            if self.deck:
                hand.append(Card(*self.deck.pop()))
        else:
            self.info -= 1
            hinted = "color" if kind == "REVEAL_COLOR" else "rank"
            for card in self.hands[(self.current + move["target_offset"]) % self.players]:
                card.hint(hinted, move[hinted])
        self.current = (self.current + 1) % self.players
        done = self.lives == 0 or self.turns_left == 0 or sum(self.fireworks.values()) == len(COLORS) * len(COPIES)
        return self.observe(), self.score() - before, done, {}

    def score(self):
        return sum(self.fireworks.values()) if self.lives else 0

    def legal_moves(self):
        slots = range(len(self.hands[self.current]))
        moves = [{"action_type": "DISCARD", "card_index": i} for i in slots] if self.info < INFO_TOKENS else []
        moves += [{"action_type": "PLAY", "card_index": i} for i in slots]
        if self.info:
            for kind, name, values in (("REVEAL_COLOR", "color", COLORS), ("REVEAL_RANK", "rank", range(len(COPIES)))):
                for offset in range(1, self.players):
                    held = {getattr(c, name) for c in self.hands[(self.current + offset) % self.players]}
                    moves += [{"action_type": kind, name: v, "target_offset": offset} for v in values if v in held]
        return moves

    def observe(self):
        """What each player sees. Hands are ordered from the observer, whose own cards are hidden."""
        views = []
        for player in range(self.players):
            hands = [self.hands[(player + k) % self.players] for k in range(self.players)]
            views.append(
                {
                    "current_player": self.current,
                    "num_players": self.players,
                    "life_tokens": self.lives,
                    "information_tokens": self.info,
                    "deck_size": len(self.deck),
                    "fireworks": dict(self.fireworks),
                    "discard_pile": [c.face() for c in self.discards],
                    "legal_moves": self.legal_moves() if player == self.current else [],
                    "observed_hands": [[{"color": None, "rank": -1} for _ in hands[0]]]
                    + [[c.face() for c in hand] for hand in hands[1:]],
                    "card_knowledge": [[c.knowledge() for c in hand] for hand in hands],
                }
            )
        return {"current_player": self.current, "player_observations": views}
