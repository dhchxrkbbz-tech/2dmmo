shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
// Ground ring decal on a flat quad (UV 0..1): glowing band at the rim, faint inner disc, rotating rune ticks.
uniform vec4 color : source_color = vec4(0.5, 1.0, 0.5, 1.0);
uniform vec4 accent : source_color = vec4(1.0, 0.85, 0.35, 1.0);
uniform float alpha = 1.0;
uniform float ring_width = 0.06;
uniform float spin = 0.6;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.y, p.x) + TIME * spin;
	float ring = 1.0 - smoothstep(0.0, ring_width, abs(r - 0.94));
	float inner = 1.0 - smoothstep(0.0, ring_width * 1.5, abs(r - 0.8));
	float ticks = smoothstep(0.55, 0.9, 0.5 + 0.5 * sin(a * 12.0)) * inner * 0.8;
	float disc = (1.0 - smoothstep(0.9, 1.0, r)) * 0.14;
	vec3 col = color.rgb * (ring + disc) + accent.rgb * (ticks + ring * 0.35);
	ALBEDO = col;
	ALPHA = clamp((ring + ticks + disc) * alpha, 0.0, 1.0);
}
