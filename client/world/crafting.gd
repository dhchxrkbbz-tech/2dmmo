class_name Crafting
extends RefCounted
## Pure crafting helpers: material counts and recipe availability (docs/PROTOCOL.md `craft`, recipes.json).

const MAX_QTY := 99


static func count_of(bag: Array, base: String) -> int:
	var n := 0
	for it in bag:
		if it != null and str(it.get("base", "")) == base:
			n += int(it.get("qty", 1))
	return n


## Whether the recipe result is a stackable material (only those may be crafted in bulk).
static func is_bulk(recipe: Dictionary, items: Dictionary = {}) -> bool:
	return str(ItemInfo.base_of({"base": recipe.result.base}, items).get("kind", "")) == "material"


## Per-input {base, have, need} for `qty` crafts.
static func materials(recipe: Dictionary, bag: Array, qty: int = 1) -> Array:
	var out := []
	for inp in recipe.inputs:
		out.append({"base": str(inp.base), "have": count_of(bag, str(inp.base)), "need": int(inp.qty) * qty})
	return out


## {"ok": bool, "reason": String} for crafting `qty` of `recipe` with the given bag, gold and level.
static func availability(recipe: Dictionary, bag: Array, gold: int, level: int, qty: int = 1) -> Dictionary:
	if level < int(recipe.get("level", 1)):
		return {"ok": false, "reason": "Requires level %d" % int(recipe.level)}
	for m in materials(recipe, bag, qty):
		if m.have < m.need:
			return {"ok": false, "reason": "Missing materials"}
	if gold < int(recipe.get("gold", 0)) * qty:
		return {"ok": false, "reason": "Not enough gold"}
	return {"ok": true, "reason": ""}


## Recipes offered by an NPC, as ordered [{id, ...recipe}] (unknown ids skipped).
static func offered(ids: Array, all: Dictionary) -> Array:
	var out := []
	for id in ids:
		if all.get(id) is Dictionary:
			var r: Dictionary = all[id].duplicate()
			r["id"] = id
			out.append(r)
	return out


## Item-shaped dict of the recipe result for the tooltip (fixed rarity, else the best weighted one).
static func result_item(recipe: Dictionary) -> Dictionary:
	var res: Dictionary = recipe.result
	var rarity := str(res.get("rarity", ""))
	if rarity == "" and res.has("rarity_weights"):
		var best := -1.0
		for k in res.rarity_weights:
			if float(res.rarity_weights[k]) > best:
				best = float(res.rarity_weights[k])
				rarity = str(k)
	var req := int(GameData.items().get("bases", {}).get(str(res.base), {}).get("req_level", 1))
	return {"uid": -1, "base": str(res.base), "rarity": rarity if rarity != "" else "common", "ilvl": req, "affixes": [], "enhance": 0, "bound": false, "qty": int(res.get("qty", 1))}
