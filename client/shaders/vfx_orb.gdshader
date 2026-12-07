shader_type spatial;
render_mode unshaded, blend_mix, cull_back, depth_draw_never, shadows_disabled;
// Magic bolt core: hot centre, fresnel rim, slow swirling bands. Used for holy and dark projectiles.
uniform vec4 core_color : source_color = vec4(1.0, 0.95, 0.75, 1.0);
uniform vec4 rim_color : source_color = vec4(0.3, 0.55, 1.0, 1.0);
uniform float intensity = 1.6;
uniform float pulse_speed = 9.0;

void fragment() {
	float f = pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 2.0);
	float bands = 0.5 + 0.5 * sin(UV.y * 18.0 + TIME * pulse_speed + UV.x * 6.0);
	float pulse = 0.85 + 0.15 * sin(TIME * pulse_speed * 1.7);
	vec3 col = mix(core_color.rgb, rim_color.rgb, clamp(f + bands * 0.25, 0.0, 1.0));
	ALBEDO = col * intensity * pulse;
	ALPHA = clamp(0.75 + f * 0.25, 0.0, 1.0);
}
