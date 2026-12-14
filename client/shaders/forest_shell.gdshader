shader_type spatial;
render_mode vertex_lighting, specular_disabled, diffuse_lambert_wrap, shadows_disabled, cull_back;

// Opaque canopy mass (C-071a): the mass-atlas colour on a lumpy blob, no alpha, per-vertex lighting.
uniform sampler2D atlas : source_color, filter_linear_mipmap, repeat_disable;
uniform vec3 tint : source_color = vec3(0.7, 0.84, 0.72);
uniform vec3 tint2 : source_color = vec3(0.95, 0.85, 0.55);
uniform float backlight : hint_range(0.0, 1.0) = 0.3;
uniform float floor_light : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	vec3 t = texture(atlas, UV).rgb;
	vec3 c = t * mix(tint, tint2, COLOR.g) * mix(0.4, 1.1, COLOR.r);
	ALBEDO = c;
	ROUGHNESS = 1.0;
	BACKLIGHT = c * backlight;
	EMISSION = c * floor_light;
}
