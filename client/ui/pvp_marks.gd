class_name PvpMarks
extends RefCounted
## Friend / foe marking of other players (name plate and HP bar colour). The server sends no
## friendly flag: it follows from the arena team, the party list and the `pvp` flag (docs/PROTOCOL.md 6.15).

const COLOR_HOSTILE := Color(1.0, 0.25, 0.15)
const COLOR_FRIENDLY := Color(0.3, 0.6, 1.0)
const NAME_NEUTRAL := Color(0.92, 0.92, 0.92)
const NAME_PARTY := Color(0.4, 0.9, 0.45)
const BAR_DEFAULT := Color(0.8, 0.15, 0.12)
const BAR_PARTY := Color(0.25, 0.7, 0.3)
const BAR_TEAM := Color(0.25, 0.5, 0.95)


## "foe", "team" (arena team-mate), "party" or "" (neutral). Teams are 0/1, -1 when unknown.
static func relation(my_team: int, their_team: int, pvp: bool, in_party: bool) -> String:
	if my_team >= 0 and their_team >= 0:
		return "team" if their_team == my_team else "foe"
	if in_party:
		return "party"
	return "foe" if pvp else ""


static func name_color(rel: String) -> Color:
	match rel:
		"foe":
			return COLOR_HOSTILE
		"team":
			return COLOR_FRIENDLY
		"party":
			return NAME_PARTY
	return NAME_NEUTRAL


static func bar_color(rel: String) -> Color:
	match rel:
		"foe":
			return COLOR_HOSTILE
		"team":
			return BAR_TEAM
		"party":
			return BAR_PARTY
	return BAR_DEFAULT
