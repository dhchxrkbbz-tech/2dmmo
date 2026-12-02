class_name NpcDialog
extends RefCounted
## Pure NPC helpers: `npc_dialog` parsing, role -> service mapping, item eligibility, ground pick.

const SERVICES_FOR_ROLE := {
	"vendor": ["buy", "sell"],
	"crafter": ["salvage"],
	"enhancer": ["enhance"],
	"trainer": ["respec"],
}
const ITEM_SERVICES := ["sell", "salvage", "enhance"]
const HOVER_RADIUS := 1.2
const DEFAULT_RADIUS := 3.0


## {"id", "name", "roles", "dialog", "stock", "recipes", "quests"} from a `npc_dialog` payload.
static func parse(d: Dictionary) -> Dictionary:
	var stock := []
	for s in d.get("stock", []):
		stock.append({"base": str(s.get("base", "")), "rarity": str(s.get("rarity", "common")), "price": int(s.get("price", 0))})
	var roles := []
	for r in d.get("roles", []):
		roles.append(str(r))
	var recipes := []
	for r in d.get("recipes", []):
		recipes.append(str(r))
	var quests := {"available": [], "turn_in": [], "active": []}
	for k in quests:
		for q in d.get("quests", {}).get(k, []):
			quests[k].append(str(q))
	return {"id": int(d.get("id", -1)), "name": str(d.get("name", "")), "roles": roles, "dialog": str(d.get("dialog", "")), "stock": stock, "recipes": recipes, "quests": quests}


## Ordered tab ids of the dialog window: quests, buy, item (sell/salvage/enhance), respec, craft.
static func tabs(parsed: Dictionary, craft_ui: bool) -> Array:
	var offered := services(parsed.roles)
	var out := []
	var q: Dictionary = parsed.quests
	if not (q.available.is_empty() and q.turn_in.is_empty() and q.active.is_empty()):
		out.append("quests")
	if offered.has("buy") and not parsed.stock.is_empty():
		out.append("buy")
	if offered.any(func(s: String) -> bool: return s in ITEM_SERVICES):
		out.append("item")
	if offered.has("respec"):
		out.append("respec")
	if craft_ui and parsed.roles.has("crafter") and not parsed.recipes.is_empty():
		out.append("craft")
	return out


## Ordered, unique service ids offered by an NPC with `roles`.
static func services(roles: Array) -> Array:
	var out := []
	for r in roles:
		for s in SERVICES_FOR_ROLE.get(str(r), []):
			if not out.has(s):
				out.append(s)
	return out


## Whether `item` (sitting in "bag" or "equip") can be offered to `service`.
static func accepts(service: String, item: Dictionary, where: String) -> bool:
	if item.is_empty():
		return false
	match service:
		"sell":
			return where == "bag" and not bool(item.get("bound", false))
		"salvage":
			return where == "bag"
		"enhance":
			return true
	return false


## Item-shaped dict for a vendor stock entry (name, rarity colour and tooltip use).
static func stock_item(entry: Dictionary) -> Dictionary:
	var base := str(entry.get("base", ""))
	var req := int(GameData.items().get("bases", {}).get(base, {}).get("req_level", 1))
	return {"uid": -1, "base": base, "rarity": str(entry.get("rarity", "common")), "ilvl": req, "affixes": [], "enhance": 0, "bound": false}


static func radius_of(proto: String) -> float:
	return float(GameData.npcs().get(proto, {}).get("radius", DEFAULT_RADIUS))


static func display_name(proto: String) -> String:
	return str(GameData.npcs().get(proto, {}).get("name", proto))


## NPC entity id under the ground point `at`, or -1. `npcs`: id -> Vector2.
static func hover_id(npcs: Dictionary, at: Vector2) -> int:
	return LootPick.hover_id(npcs, at, HOVER_RADIUS)
