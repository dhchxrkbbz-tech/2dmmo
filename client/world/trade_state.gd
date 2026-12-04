class_name TradeState
extends RefCounted
## Active trade and pending incoming request (docs/PROTOCOL.md 6.14). The server is authoritative:
## every change is sent as a full `trade_offer` and the UI follows the `trade` pushes.

signal changed
signal request_received(from_id: int, from_name: String)
signal request_cleared
signal ended(reason: String)

const MAX_ITEMS := 8
const REQUEST_TTL_MS := 30000
const REASONS := {
	"completed": "Trade completed.",
	"cancelled": "Trade cancelled.",
	"distance": "Trade cancelled: you moved too far apart.",
	"death": "Trade cancelled: a player died.",
	"region": "Trade cancelled: a player left the area.",
	"disconnect": "Trade cancelled: the other player disconnected.",
	"bag_full": "Trade cancelled: a bag is full.",
	"invalid": "Trade cancelled: an offered item is no longer valid.",
	"error": "Trade failed because of a server error.",
}

var active := false
var id := -1
var with_id := -1
var with_name := ""
var mine := {}
var theirs := {}
var request := {}  ## {from_id, from, expires_ms} of the incoming request, or {}

var _net: Node


func attach(net: Node) -> void:
	_net = net
	net.on("trade", apply_trade)
	net.on("trade_request", on_request)


func detach() -> void:
	if _net != null:
		_net.off("trade", apply_trade)
		_net.off("trade_request", on_request)
		_net = null


func apply_trade(d: Dictionary) -> void:
	if d.get("id") == null:
		var was := active
		active = false
		mine = {}
		theirs = {}
		changed.emit()
		if was:
			ended.emit(str(d.get("reason", "cancelled")))
		return
	active = true
	id = int(d.id)
	with_id = int(d.get("with_id", -1))
	with_name = str(d.get("with", ""))
	mine = d.get("mine", {})
	theirs = d.get("theirs", {})
	clear_request()
	changed.emit()


func on_request(d: Dictionary) -> void:
	request = {"from_id": int(d.get("from_id", -1)), "from": str(d.get("from", "")), "expires_ms": Time.get_ticks_msec() + REQUEST_TTL_MS}
	request_received.emit(request.from_id, request.from)


func clear_request() -> void:
	if not request.is_empty():
		request = {}
		request_cleared.emit()


func request_expired() -> bool:
	return not request.is_empty() and Time.get_ticks_msec() >= int(request.expires_ms)


func mine_items() -> Array:
	return mine.get("items", [])


func mine_has(uid: Variant) -> bool:
	for it in mine_items():
		if int(it.get("uid", -1)) == int(uid):
			return true
	return false


func can_lock() -> bool:
	return active and not bool(mine.get("locked", false))


func can_confirm() -> bool:
	return active and bool(mine.get("locked", false)) and bool(theirs.get("locked", false)) and not bool(mine.get("confirmed", false))


## Items that may be offered: not bound, not a quest item.
static func tradeable(item: Dictionary, bases: Dictionary) -> bool:
	if item.is_empty() or bool(item.get("bound", false)):
		return false
	return not bool(bases.get(str(item.get("base", "")), {}).get("quest_item", false))


## `trade_offer` payload that adds `item` to the current offer; {} if it is already there or the offer is full.
func offer_with(item: Dictionary, gold: int) -> Dictionary:
	if mine_has(item.get("uid", -1)) or mine_items().size() >= MAX_ITEMS:
		return {}
	var list := _entries()
	list.append({"uid": int(item.uid)})
	return {"items": list, "gold": gold}


func offer_without(uid: Variant, gold: int) -> Dictionary:
	var list := []
	for e in _entries():
		if e.uid != int(uid):
			list.append(e)
	return {"items": list, "gold": gold}


func offer_gold(gold: int) -> Dictionary:
	return {"items": _entries(), "gold": gold}


func _entries() -> Array:
	var list := []
	for it in mine_items():
		list.append({"uid": int(it.uid), "qty": int(it.get("qty", 1))})
	return list
