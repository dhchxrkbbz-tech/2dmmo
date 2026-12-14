shader_type spatial;
render_mode diffuse_lambert_wrap, specular_disabled, shadows_disabled;

// Cheap bark for LOD1/LOD2 trunks (C-071a): one albedo / normal / ORM fetch plus moss. The moss mask uses the same world-space
// noise as forest_bark.gdshader so the moss edge stays ragged at distance instead of following the coarse polygons.
uniform sampler2D bark_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D bark_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D bark_orm : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D moss_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D moss_orm : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float moss_uv = 1.1;
uniform float moss_world = 0.55;
uniform vec3 tint : source_color = vec3(1.15, 1.2, 1.2);

varying vec3 wpos;
varying vec3 wnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = (MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec3 ba = texture(bark_albedo, UV).rgb;
	vec3 o = texture(bark_orm, UV).rgb;
	vec3 ma = texture(moss_albedo, wpos.xz * moss_world + wpos.y * 0.3).rgb;
	float up = clamp(normalize(wnrm).y, 0.0, 1.0);
	float n_lo = texture(moss_orm, wpos.xz * 0.05 + wpos.y * 0.03).b;
	float n_hi = texture(moss_orm, wpos.xz * 0.31 + wpos.y * 0.17).b;
	float m = COLOR.g;
	float mt = m * 0.9 + up * 0.35 + (0.55 - o.b) * 0.9 + (n_lo - 0.5) * 0.9 + (n_hi - 0.5) * 0.5 - 0.62;
	mt *= smoothstep(0.0, 0.1, m);
	float mm = smoothstep(0.0, 0.16, mt) * 0.85;
	ALBEDO = mix(ba, ma * vec3(0.95, 0.9, 0.75), mm) * (0.82 + 0.36 * COLOR.b) * tint;
	NORMAL_MAP = texture(bark_normal, UV).rgb;
	ROUGHNESS = 0.95;
	AO = clamp(o.r * (0.25 + 0.75 * COLOR.r), 0.0, 1.0);
}
