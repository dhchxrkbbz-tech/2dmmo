class_name PngRaw
extends RefCounted
## Non-interlaced grayscale PNG reader (8 or 16 bit). Godot's Image reduces 16-bit PNGs to 8 bit, which would not
## match the server's height / water values, so the rasters are decoded here (same format as server terrain.py).


## Returns {w, h, depth, samples: PackedInt32Array row-major}, or {} when the file is not a supported PNG.
static func decode_gray(data: PackedByteArray) -> Dictionary:
	if data.size() < 33 or data.slice(0, 8) != PackedByteArray([137, 80, 78, 71, 13, 10, 26, 10]):
		return {}
	var pos := 8
	var idat := PackedByteArray()
	var w := 0
	var h := 0
	var depth := 0
	var ctype := -1
	var interlace := 1
	while pos + 8 <= data.size():
		var n := _be32(data, pos)
		var kind := data.slice(pos + 4, pos + 8).get_string_from_ascii()
		if kind == "IHDR":
			w = _be32(data, pos + 8)
			h = _be32(data, pos + 12)
			depth = data[pos + 16]
			ctype = data[pos + 17]
			interlace = data[pos + 20]
		elif kind == "IDAT":
			idat.append_array(data.slice(pos + 8, pos + 8 + n))
		pos += 12 + n
	if ctype != 0 or not depth in [8, 16] or interlace != 0 or w <= 0 or h <= 0:
		return {}
	var bpp := depth / 8
	var stride := w * bpp
	var raw := idat.decompress(h * (stride + 1), FileAccess.COMPRESSION_DEFLATE)  # IDAT is a zlib stream
	if raw.size() != h * (stride + 1):
		return {}
	var out := PackedByteArray()
	out.resize(h * stride)
	for row in h:
		var ro := row * (stride + 1)
		var f := raw[ro]
		ro += 1
		var o := row * stride
		var up := o - stride
		match f:
			0:
				for i in stride:
					out[o + i] = raw[ro + i]
			1:
				for i in stride:
					out[o + i] = (raw[ro + i] + (out[o + i - bpp] if i >= bpp else 0)) & 255
			2:
				for i in stride:
					out[o + i] = (raw[ro + i] + (out[up + i] if row > 0 else 0)) & 255
			3:
				for i in stride:
					var left: int = out[o + i - bpp] if i >= bpp else 0
					var above: int = out[up + i] if row > 0 else 0
					out[o + i] = (raw[ro + i] + ((left + above) >> 1)) & 255
			4:
				for i in stride:
					var a: int = out[o + i - bpp] if i >= bpp else 0
					var b: int = out[up + i] if row > 0 else 0
					var c: int = out[up + i - bpp] if row > 0 and i >= bpp else 0
					var p := a + b - c
					var pa := absi(p - a)
					var pb := absi(p - b)
					var pc := absi(p - c)
					var pred := a if pa <= pb and pa <= pc else (b if pb <= pc else c)
					out[o + i] = (raw[ro + i] + pred) & 255
			_:
				return {}
	var samples := PackedInt32Array()
	samples.resize(w * h)
	if depth == 8:
		for i in w * h:
			samples[i] = out[i]
	else:
		for i in w * h:
			samples[i] = (out[2 * i] << 8) | out[2 * i + 1]
	return {"w": w, "h": h, "depth": depth, "samples": samples}


static func _be32(b: PackedByteArray, at: int) -> int:
	return (b[at] << 24) | (b[at + 1] << 16) | (b[at + 2] << 8) | b[at + 3]
