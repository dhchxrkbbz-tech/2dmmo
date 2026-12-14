shader_type spatial;
render_mode cull_disabled, vertex_lighting, specular_disabled, diffuse_lambert_wrap, shadows_disabled;

// Alpha-masked leaf / plant cards (C-071a). Cheap: per-vertex lighting, no normal map, no specular, no AO.
// Vertex colour: R = value, G = hue variation (olive <-> blue green), A = glow (plants atlas emission).
uniform sampler2D atlas : source_color, filter_linear_mipmap, repeat_disable;
uniform float cut : hint_range(0.0, 1.0) = 0.45;
uniform vec3 tint : source_color = vec3(0.78, 0.92, 0.8);
uniform vec3 tint2 : source_color = vec3(1.0, 0.9, 0.58);
uniform float backlight : hint_range(0.0, 1.0) = 0.35;
uniform float emit : hint_range(0.0, 8.0) = 0.0;
uniform float shade_lo : hint_range(0.0, 1.0) = 0.4;
uniform float floor_light : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	vec4 t = texture(atlas, UV);
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = cut;
	vec3 c = t.rgb * mix(tint, tint2, COLOR.g);
	c *= mix(shade_lo, 1.1, COLOR.r);
	ALBEDO = c;
	ROUGHNESS = 1.0;
	BACKLIGHT = c * backlight;
	EMISSION = t.rgb * COLOR.a * emit + c * floor_light;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
