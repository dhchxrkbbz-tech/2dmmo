shader_type spatial;
render_mode diffuse_lambert_wrap, specular_disabled, shadows_disabled;

// Cheap bark for LOD1/LOD2 trunks (C-071a): one albedo / normal / ORM fetch plus one moss fetch, moss from vertex colour only.
uniform sampler2D bark_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D bark_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D bark_orm : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D moss_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform float moss_uv = 1.1;
uniform vec3 tint : source_color = vec3(1.15, 1.2, 1.2);

void fragment() {
	vec3 ba = texture(bark_albedo, UV).rgb;
	vec3 o = texture(bark_orm, UV).rgb;
	vec3 ma = texture(moss_albedo, UV * moss_uv).rgb;
	float mt = COLOR.g * 1.1 + (0.5 - o.b) * 0.9 * COLOR.g - 0.45;
	float mm = smoothstep(0.0, 0.2, mt) * 0.85;
	ALBEDO = mix(ba, ma * vec3(0.95, 0.9, 0.75), mm) * (0.82 + 0.36 * COLOR.b) * tint;
	NORMAL_MAP = texture(bark_normal, UV).rgb;
	ROUGHNESS = 0.95;
	AO = clamp(o.r * (0.25 + 0.75 * COLOR.r), 0.0, 1.0);
}
