shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
// Mob attack warning on the mesh built by Telegraph._mesh (local x/z, forward +Z). The fill front sweeps outward with `progress`.
uniform vec4 color : source_color = vec4(1.0, 0.25, 0.15, 1.0);
uniform int shape = 0; // 0 circle, 1 cone, 2 line
uniform float radius = 3.0;
uniform float length_m = 4.0;
uniform float half_angle = 0.8;
uniform float width = 2.0;
uniform float progress = 0.0;

varying vec2 lp;

void vertex() {
	lp = VERTEX.xz;
}

void fragment() {
	float d;
	float border;
	if (shape == 0) {
		float r = length(lp);
		d = r / radius;
		border = radius - r;
	} else if (shape == 1) {
		float r = length(lp);
		d = r / length_m;
		float ang = abs(atan(lp.x, lp.y));
		border = min(length_m - r, (half_angle - ang) * max(r, 0.01));
	} else {
		d = lp.y / length_m;
		border = min(width * 0.5 - abs(lp.x), min(lp.y, length_m - lp.y));
	}
	float edge = 1.0 - smoothstep(0.0, 0.16, border);
	float inside = 1.0 - step(progress, d);
	float front = (1.0 - smoothstep(0.0, 0.1, abs(d - progress))) * step(progress, 0.999);
	float hatch = 0.5 + 0.5 * sin((lp.x + lp.y) * 9.0 - TIME * 2.0);
	float done = step(0.999, progress);
	float pulse = 0.75 + 0.25 * sin(TIME * (6.0 + 10.0 * progress));
	float a = 0.12 + hatch * 0.05 * (1.0 - inside);
	a += inside * (0.2 + 0.22 * progress) * pulse;
	a += edge * (0.45 + 0.3 * progress);
	a += front * 0.35;
	a += done * 0.25;
	vec3 col = mix(color.rgb, vec3(1.0, 0.9, 0.7), front * 0.6 + done * 0.4 + edge * 0.15);
	ALBEDO = col;
	ALPHA = clamp(a, 0.0, 0.92);
}
