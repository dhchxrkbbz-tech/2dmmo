shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_lambert, specular_schlick_ggx;

// Waterfall sheet (prop_waterfall_water mesh, material mat_waterfall_water). UV.x = 0..1 across the sheet,
// UV.y = metres of fall from the lip. Faces whose model-space normal points up are the splash zone (foam).
// Streaks scroll down with TIME; foam at the lip edges, the base and along the sides.

uniform sampler2D streak_tex : filter_linear_mipmap, repeat_enable;
uniform sampler2D foam_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec3 water_color : source_color = vec3(0.30, 0.62, 0.74);
uniform vec3 foam_color : source_color = vec3(0.92, 0.97, 1.0);
uniform float fall_speed = 1.4;
uniform float opacity : hint_range(0.0, 1.0) = 0.78;

varying float v_flat;

void vertex() {
	v_flat = smoothstep(0.35, 0.8, NORMAL.y);
}

void fragment() {
	vec2 uv = UV;
	float scroll = TIME * fall_speed;
	float s1 = texture(streak_tex, vec2(uv.x * 3.0, uv.y * 0.22 - scroll * 0.35)).r;
	float s2 = texture(streak_tex, vec2(uv.x * 5.0 + 0.37, uv.y * 0.3 - scroll * 0.6)).r;
	float streak = clamp(s1 * 0.6 + s2 * 0.6, 0.0, 1.0);
	float side = min(uv.x, 1.0 - uv.x);
	float edge = 1.0 - smoothstep(0.0, 0.18, side);
	float lip = 1.0 - smoothstep(0.0, 0.5, uv.y);
	float churn = texture(foam_tex, vec2(uv.x * 2.0 + TIME * 0.05, uv.y * 0.5 + TIME * 0.12)).r;
	float foam = clamp(edge * 0.7 * churn + lip * 0.4 * churn + v_flat * (0.35 + 0.65 * smoothstep(0.35, 0.8, churn)), 0.0, 1.0);
	foam = max(foam, smoothstep(0.62, 0.9, streak) * (1.0 - v_flat) * 0.6);
	vec3 col = mix(water_color * (0.75 + 0.5 * streak), foam_color, foam);
	ALBEDO = col;
	EMISSION = col * 0.25;
	ROUGHNESS = mix(0.12, 0.7, foam);
	SPECULAR = 0.7;
	float fade_side = smoothstep(0.0, 0.07, side);
	ALPHA = clamp(opacity + foam * 0.2, 0.0, 1.0) * mix(fade_side, 1.0, v_flat);
	ALPHA *= mix(1.0, smoothstep(0.0, 0.12, uv.y), 1.0 - v_flat);
}
