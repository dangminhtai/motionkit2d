"""Build characters by composing the same validated Appearance used by the rig."""
from dataclasses import replace


class CharacterBuilder:
    def __init__(self, appearance=None, **appearance_fields):
        from ..rig import Appearance
        self.appearance=replace(appearance or Appearance(),**appearance_fields)

    def with_appearance(self, **fields):
        return CharacterBuilder(replace(self.appearance,**fields))

    def build(self, **character_options):
        from ..rig import Character
        return Character(self.appearance,**character_options)
