shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Mushrooms and glow props (C-071a). Vertex colour rgb = albedo (its hue is the glow hue), a = part flag:
// 0 stem / plain glow plant, ~0.06 cap (dark matte, crisp glowing spots from the planar cap UV), ~0.5 gills (glowing lamellae), 1.0 rim (thin glowing band).
// Any other a (0..1) keeps the old blend (glow plants: albedo * a as emission).
uniform float emit : hint_range(0.0, 8.0) = 2.0;
uniform float pulse : hint_range(0.0, 1.0) = 0.0;
uniform float spot_cells = 6.0;
uniform float gills = 64.0;

instance uniform float fade_out : hint_range(0.0, 1.0) = 0.0;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void fragment() {
	float a = COLOR.a;
	float is_cap = step(0.02, a) * (1.0 - step(0.1, a));
	float is_gill = step(0.3, a) * (1.0 - step(0.75, a));
	float is_rim = step(0.75, a);
	float is_old = 1.0 - max(is_cap, max(is_gill, is_rim));
	vec3 hue = COLOR.rgb / max(max(COLOR.r, max(COLOR.g, COLOR.b)), 0.001);
	float fib = 0.82 + 0.18 * sin(UV.x * 90.0 + sin(UV.y * 18.0) * 2.0);
	float mott = 0.75 + 0.5 * vnoise(UV * vec2(40.0, 30.0));
	vec3 c = COLOR.rgb * fib * mott;
	float glow = 0.0;
	float spot = 0.0;
	if (is_cap > 0.5) {
		vec2 g = UV * spot_cells;
		vec2 id = floor(g);
		vec2 f = fract(g) - 0.5;
		vec2 off = (vec2(hash(id), hash(id + 7.3)) - 0.5) * 0.45;
		float rad = 0.13 + 0.1 * hash(id + 3.1);
		float has = step(0.55, hash(id + 11.7));
		float rr = length(UV - 0.5) * 2.0;
		spot = has * (1.0 - smoothstep(rad * 0.82, rad, length(f - off))) * (1.0 - smoothstep(0.78, 0.86, rr));
		c = COLOR.rgb * (0.8 + 0.4 * vnoise(UV * 22.0));
		glow = spot;
	}
	if (is_gill > 0.5) {
		float l = smoothstep(0.25, 0.7, abs(sin(UV.x * 3.14159 * gills)));
		glow = 0.3 + 0.7 * l;
		c = hue * 0.12 * (0.4 + 0.6 * l);
	}
	if (is_rim > 0.5) {
		glow = 1.0;
		c = hue * 0.2;
	}
	float p = 1.0 - pulse * 0.25 + pulse * 0.25 * sin(TIME * 1.3 + NODE_POSITION_WORLD.x * 3.0);
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	vec3 col_old = COLOR.rgb * fib * mott;
	ALBEDO = mix(c, col_old * mix(0.85, 1.0, a), is_old);
	ROUGHNESS = mix(0.9, mix(0.85, 0.4, a), is_old);
	NORMAL_MAP_DEPTH = 1.0;
	vec3 em_new = hue * glow * emit * mix(1.2, 1.0, is_gill);
	vec3 em_old = (col_old * a * emit + COLOR.rgb * fres * a * 1.2) * p;
	EMISSION = mix(em_new * p, em_old, is_old) * (1.0 - fade_out);
}
