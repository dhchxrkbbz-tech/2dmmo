"""npc_blacksmith: leather apron, bare forearms, heavy gloves, soot (ART-009)."""
from hae.npc import build_npc

build_npc("blacksmith", skin="#B27652", hair="#1E1712", beard="short", wear=("city", {"dirt": .55, "stain": .45, "rust": .2}))
